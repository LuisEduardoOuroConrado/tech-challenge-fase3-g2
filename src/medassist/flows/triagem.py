"""2º fluxo LangGraph: triagem por NEWS2 com passagem de caso SBAR (spec 04, seção 2.1 · P1).

carregar_paciente → verificar_exames_pendentes → calcular_news2 → buscar_protocolos → redigir_sbar
→ guardrails → aprovacao_humana (``interrupt``) → emitir_alertas.

O escore e o alerta saem do Python (``flows/news2.py``, protocolo ``deterioracao-clinica#1.3``); a
LLM só redige a passagem de caso no formato SBAR (``deterioracao-clinica#3.1``), que vira alerta
apenas depois da validação humana. Os nós comuns, a auditoria, ``iniciar`` e ``retomar`` são os do
``paciente_recebido``: o nó de aprovação tem o mesmo nome, e a CLI e o app tratam os dois iguais.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from medassist.domain import Alert, Exam, Patient, Source
from medassist.flows.estado import EstadoPacienteRecebido
from medassist.flows.news2 import REF_PROTOCOLO, RESPOSTA, EscoreNEWS2, calcular_news2
from medassist.flows.paciente_recebido import (
    NO_APROVACAO,
    DependenciasFluxo,
    NoFn,
    _aprovacao_humana,
    _auditado,
    _carregar_paciente,
    _emitir_alertas,
    _guardrails,
    _Registro,
    _resumo,
    _verificar_exames_pendentes,
    novo_checkpointer,
)

NOME = "triagem"
CONSULTA_PROTOCOLO = (
    "escore NEWS2 de alerta precoce e passagem de caso SBAR na deterioração clínica"
)


class EstadoTriagem(EstadoPacienteRecebido, total=False):
    news2: dict[str, Any]  # EscoreNEWS2.para_json(): JSON puro, sem tipo novo no checkpoint


def _escore(estado: EstadoTriagem) -> EscoreNEWS2:
    dados = estado["news2"]
    return EscoreNEWS2(total=dados["total"], pontos=dados["pontos"], ausentes=dados["ausentes"])


# ---------------------------------------------------------------- nós próprios


def _carregar(deps: DependenciasFluxo) -> NoFn:
    """``carregar_paciente`` comum + encerra sem sinais vitais (não há NEWS2 a calcular)."""
    comum = _carregar_paciente(deps)

    def no(estado: EstadoTriagem, reg: _Registro) -> dict[str, Any]:
        atualizacao = comum(estado, reg)
        paciente = atualizacao["paciente"]
        if paciente is not None and paciente.sinais_vitais is None:
            reg.decision = "encerrado:sem_sinais_vitais"
            return {**atualizacao, "encerrado": "sem_sinais_vitais"}
        return atualizacao

    return no


def _calcular_news2(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoTriagem, reg: _Registro) -> dict[str, Any]:
        paciente = estado["paciente"]
        assert paciente is not None and paciente.sinais_vitais is not None
        escore = calcular_news2(paciente.sinais_vitais)
        reg.output = escore.para_json()
        reg.decision = f"news2:{escore.faixa}"
        return {"news2": escore.para_json()}

    return no


def _buscar_protocolos(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoTriagem, reg: _Registro) -> dict[str, Any]:
        protocolos = deps.buscador.buscar(CONSULTA_PROTOCOLO, k=4)
        reg.input["consulta"] = CONSULTA_PROTOCOLO
        reg.output = {"refs": [s.ref for s in protocolos]}
        reg.sources = protocolos
        return {"protocolos": protocolos}

    return no


def pergunta_sbar(paciente: Patient | None, exames: list[Exam], escore: EscoreNEWS2) -> str:
    """Pedido de passagem de caso à LLM, com o escore já calculado (a LLM não calcula nada)."""
    assert paciente is not None
    pendentes = [e.tipo for e in exames if e.status == "pendente"]
    criticos = [f"{e.tipo} ({e.resultado})" for e in exames if e.status == "critico"]
    acao = RESPOSTA[escore.faixa][1]
    return "\n".join(
        [
            f"Paciente {paciente.id} em reavaliação: {_resumo(paciente)}.",
            f"{escore.descricao()}. Resposta do protocolo: {acao}.",
            "Exames pendentes: " + (", ".join(pendentes) or "nenhum") + ".",
            "Resultados críticos: " + (", ".join(criticos) or "nenhum") + ".",
            "Redija a passagem de caso no formato SBAR (situação, breve histórico, avaliação e "
            "recomendação) segundo o protocolo de deterioração clínica, citando as fontes.",
        ]
    )


def _redigir_sbar(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoTriagem, reg: _Registro) -> dict[str, Any]:
        pergunta = pergunta_sbar(estado["paciente"], estado.get("exames", []), _escore(estado))
        sugestao = deps.responder(
            pergunta, estado["patient_id"], modo="conduta", trace_id=estado["trace_id"]
        )
        reg.input["pergunta"] = pergunta
        reg.output = {
            "texto": sugestao.texto,
            "sem_evidencia": sugestao.sem_evidencia,
            "bloqueado_por_guardrail": sugestao.bloqueado_por_guardrail,
        }
        reg.sources = sugestao.sources
        return {"sugestao": sugestao}

    return no


def alertas_triagem(deps: DependenciasFluxo, estado: EstadoTriagem) -> list[Alert]:
    """Um alerta de regra com o NEWS2, a ação do protocolo e as fontes (prontuário e protocolo)."""
    paciente = estado["paciente"]
    assert paciente is not None
    escore = _escore(estado)
    nivel, acao = RESPOSTA[escore.faixa]
    fontes = [Source(tipo="prontuario", ref=paciente.id, trecho=escore.descricao())]
    fontes += [s for s in estado.get("protocolos", []) if s.ref == REF_PROTOCOLO]
    return [
        Alert(
            trace_id=estado["trace_id"],
            patient_id=paciente.id,
            nivel=nivel,
            motivo=f"[news2] {escore.descricao()} → {acao}",
            origem="regra",
            sources=fontes,
            emitido_em=deps.relogio(),
        )
    ]


# ---------------------------------------------------------------- grafo


def _apos_carregar(estado: EstadoTriagem) -> str:
    return END if estado.get("encerrado") else "verificar_exames_pendentes"


def _apos_guardrails(estado: EstadoTriagem) -> str:
    sugestao = estado["sugestao"]
    bloqueada = sugestao is None or sugestao.bloqueado_por_guardrail is not None
    return "emitir_alertas" if bloqueada else NO_APROVACAO


def construir_grafo_triagem(
    deps: DependenciasFluxo, checkpointer: BaseCheckpointSaver | None = None
) -> CompiledStateGraph:
    """Compila o grafo ``triagem``; ``iniciar`` e ``retomar`` do ``paciente_recebido`` servem."""
    nos = [
        ("carregar_paciente", _carregar(deps)),
        ("verificar_exames_pendentes", _verificar_exames_pendentes(deps)),
        ("calcular_news2", _calcular_news2(deps)),
        ("buscar_protocolos", _buscar_protocolos(deps)),
        ("redigir_sbar", _redigir_sbar(deps)),
        ("guardrails", _guardrails(deps)),
        (NO_APROVACAO, _aprovacao_humana(deps, alertas_triagem)),
        ("emitir_alertas", _emitir_alertas(deps, alertas_triagem, rotulo="Passagem SBAR")),
    ]
    grafo = StateGraph(EstadoTriagem)
    for nome, no in nos:
        # input_schema explícito: o LangGraph deduziria o esquema da anotação do nó envolvido
        # (EstadoPacienteRecebido) e descartaria a chave news2.
        grafo.add_node(nome, _auditado(deps, nome, no, fluxo=NOME), input_schema=EstadoTriagem)

    grafo.add_edge(START, "carregar_paciente")
    grafo.add_conditional_edges(
        "carregar_paciente", _apos_carregar, ["verificar_exames_pendentes", END]
    )
    grafo.add_edge("verificar_exames_pendentes", "calcular_news2")
    grafo.add_edge("calcular_news2", "buscar_protocolos")
    grafo.add_edge("buscar_protocolos", "redigir_sbar")
    grafo.add_edge("redigir_sbar", "guardrails")
    grafo.add_conditional_edges("guardrails", _apos_guardrails, [NO_APROVACAO, "emitir_alertas"])
    grafo.add_edge(NO_APROVACAO, "emitir_alertas")
    grafo.add_edge("emitir_alertas", END)
    return grafo.compile(checkpointer=checkpointer or novo_checkpointer(), name=NOME)
