"""Fluxo LangGraph P0 "paciente recebido" (planejamento, seção 4 · spec 04, seção 2).

carregar_paciente → verificar_exames_pendentes → buscar_protocolos → sugerir_conduta → guardrails
→ aprovacao_humana (``interrupt``) → emitir_alertas. Todo nó grava um ``AuditEvent``.

As peças da parte D (``responder``, ``verificar_saida``, repositório, buscador e log) entram por
``DependenciasFluxo`` com as assinaturas da spec 03; até elas existirem, os testes usam dublês.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.errors import GraphInterrupt
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pydantic import JsonValue

from medassist.domain import (
    CONTRATOS,
    Alert,
    AssistantAnswer,
    AuditEvent,
    Exam,
    HumanReview,
    Patient,
    Source,
    agora,
    novo_trace_id,
)
from medassist.flows.alertas import LimitesAlerta, alertas_de_regra
from medassist.flows.estado import EstadoPacienteRecebido, normalizar

NOME = "paciente_recebido"
NO_APROVACAO = "aprovacao_humana"

# ---------------------------------------------------------------- interfaces da parte D (spec 03)


class RepositorioProntuario(Protocol):
    def paciente(self, patient_id: str) -> Patient | None: ...
    def exames(self, patient_id: str, status: str | None = None) -> list[Exam]: ...


class BuscadorProtocolos(Protocol):
    def buscar(self, consulta: str, k: int = 4) -> list[Source]: ...


class ResultadoGuardrail(Protocol):
    @property
    def aprovado(self) -> bool: ...
    @property
    def regra(self) -> str | None: ...
    @property
    def decision(self) -> str: ...


class Responder(Protocol):
    """``assistant.chain.responder`` com as dependências já aplicadas (``functools.partial``)."""

    def __call__(
        self,
        pergunta: str,
        patient_id: str | None = None,
        *,
        modo: Literal["pergunta", "conduta"] = ...,
        trace_id: str | None = None,
    ) -> AssistantAnswer: ...


class RegistroAuditoria(Protocol):
    """``safety.audit.AuditLogger``: só o método que o fluxo usa."""

    def registrar(self, evento: AuditEvent) -> None: ...


@dataclass(frozen=True)
class DependenciasFluxo:
    repo: RepositorioProntuario
    buscador: BuscadorProtocolos
    responder: Responder
    verificar_saida: Callable[[str], ResultadoGuardrail]
    audit: RegistroAuditoria
    relogio: Callable[[], datetime] = agora
    limites: LimitesAlerta = field(default_factory=LimitesAlerta)


@dataclass(frozen=True)
class ResultadoFluxo:
    trace_id: str
    situacao: Literal["aguardando_revisao", "concluido", "encerrado"]
    sugestao: AssistantAnswer | None
    alertas: list[Alert]
    motivo: str | None = None
    pendente: dict[str, Any] | None = None  # payload do interrupt, quando aguardando revisão


# ---------------------------------------------------------------- auditoria dos nós


@dataclass
class _Registro:
    """O que o nó preenche para o evento de auditoria."""

    input: dict[str, JsonValue] = field(default_factory=dict)
    output: dict[str, JsonValue] = field(default_factory=dict)
    sources: list[Source] = field(default_factory=list)
    decision: str | None = None


NoFn = Callable[[EstadoPacienteRecebido, _Registro], dict[str, Any]]


def _auditado(
    deps: DependenciasFluxo, nome: str, fn: NoFn, fluxo: str = NOME
) -> Callable[..., dict[str, Any]]:
    """Envolve o nó: mede a latência e grava um ``AuditEvent`` ao sair, inclusive com erro.

    O evento se chama ``<fluxo>.<nome>``; o fluxo de triagem reaproveita os nós deste módulo.

    O ``interrupt`` não grava nada: o LangGraph reexecuta o nó ao retomar, e o evento sai só
    depois da decisão humana (um evento por nó, não dois).
    """

    def executar(estado: EstadoPacienteRecebido) -> dict[str, Any]:
        estado = normalizar(estado)  # type: ignore[assignment]
        registro = _Registro(input={"patient_id": estado.get("patient_id")})
        inicio = time.perf_counter()
        try:
            atualizacao = fn(estado, registro)
        except GraphInterrupt:
            raise
        except Exception as erro:
            registro.decision = f"erro:{type(erro).__name__}"
            registro.output = {"erro": str(erro)}
            _gravar(deps, estado["trace_id"], f"{fluxo}.{nome}", registro, inicio)
            raise
        _gravar(deps, estado["trace_id"], f"{fluxo}.{nome}", registro, inicio)
        return atualizacao

    executar.__name__ = nome
    return executar


def _gravar(
    deps: DependenciasFluxo, trace_id: str, nome: str, registro: _Registro, inicio: float
) -> None:
    deps.audit.registrar(
        AuditEvent(
            trace_id=trace_id,
            timestamp=deps.relogio(),
            node=nome,
            input=registro.input,
            output=registro.output,
            sources=registro.sources,
            latency_ms=(time.perf_counter() - inicio) * 1000,
            decision=registro.decision,
        )
    )


# ---------------------------------------------------------------- nós


def _carregar_paciente(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        paciente = deps.repo.paciente(estado["patient_id"])
        if paciente is None:
            reg.decision = "encerrado:paciente_inexistente"
            return {"paciente": None, "encerrado": "paciente_inexistente"}
        reg.output = {"encontrado": True, "queixa_principal": paciente.queixa_principal}
        reg.sources = [Source(tipo="prontuario", ref=paciente.id, trecho=_resumo(paciente))]
        return {"paciente": paciente, "encerrado": None}

    return no


def _verificar_exames_pendentes(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        exames = deps.repo.exames(estado["patient_id"])
        pendentes = [e.id for e in exames if e.status == "pendente"]
        criticos = [e.id for e in exames if e.status == "critico"]
        reg.output = {"total": len(exames), "pendentes": pendentes, "criticos": criticos}
        return {"exames": exames}

    return no


def _buscar_protocolos(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        consulta = _consulta(estado["paciente"])
        protocolos = deps.buscador.buscar(consulta, k=4)
        reg.input["consulta"] = consulta
        reg.output = {"refs": [s.ref for s in protocolos]}
        reg.sources = protocolos
        return {"protocolos": protocolos}

    return no


def _sugerir_conduta(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        pergunta = pergunta_conduta(estado["paciente"], estado.get("exames", []))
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


def _guardrails(deps: DependenciasFluxo) -> NoFn:
    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        sugestao = estado["sugestao"]
        assert sugestao is not None
        if sugestao.bloqueado_por_guardrail:
            decision = f"guardrail:bloqueado:{sugestao.bloqueado_por_guardrail}"
        else:
            # Defesa em profundidade: confere de novo a saída, custo zero.
            resultado = deps.verificar_saida(sugestao.texto)
            decision = resultado.decision
            if not resultado.aprovado:
                sugestao = sugestao.model_copy(
                    update={
                        "texto": f"Sugestão retida pelo guardrail ({resultado.regra}). "
                        "Consulte o protocolo e decida a conduta.",
                        "sources": [],
                        "bloqueado_por_guardrail": resultado.regra or "desconhecida",
                    }
                )
        bloqueada = sugestao.bloqueado_por_guardrail is not None
        reg.decision = decision
        reg.output = {"proximo": "emitir_alertas" if bloqueada else NO_APROVACAO}
        return {"sugestao": sugestao, "guardrail": decision}

    return no


AlertasFn = Callable[[DependenciasFluxo, EstadoPacienteRecebido], list[Alert]]


def _aprovacao_humana(deps: DependenciasFluxo, regras: AlertasFn | None = None) -> NoFn:
    regras = regras or _alertas_regra

    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        # Sem efeito colateral antes do interrupt: este trecho roda de novo ao retomar.
        previstos = regras(deps, estado)
        valor = interrupt(
            {
                "trace_id": estado["trace_id"],
                "patient_id": estado["patient_id"],
                "sugestao": estado["sugestao"],
                "exames_pendentes": [e for e in estado.get("exames", []) if e.status == "pendente"],
                "alertas_previstos": previstos,
            }
        )
        revisao = HumanReview.model_validate(valor)
        reg.input["revisor"] = revisao.revisor
        reg.output = {"decisao": revisao.decisao, "texto_final": revisao.texto_final}
        reg.decision = f"humano:{revisao.decisao}"
        return {"revisao": revisao}

    return no


def _emitir_alertas(
    deps: DependenciasFluxo, regras: AlertasFn | None = None, rotulo: str = "Conduta"
) -> NoFn:
    regras = regras or _alertas_regra

    def no(estado: EstadoPacienteRecebido, reg: _Registro) -> dict[str, Any]:
        alertas = regras(deps, estado)
        revisao = estado.get("revisao")
        sugestao = estado.get("sugestao")
        if revisao is not None and sugestao is not None and revisao.decisao != "rejeitado":
            texto = revisao.texto_final if revisao.decisao == "editado" else sugestao.texto
            alertas.append(
                Alert(
                    trace_id=estado["trace_id"],
                    patient_id=estado["patient_id"],
                    nivel="info",
                    motivo=f"{rotulo} {revisao.decisao} por {revisao.revisor}: {texto}",
                    origem="sugestao_aprovada",
                    sources=sugestao.sources,
                    emitido_em=deps.relogio(),
                )
            )
        reg.output = {"alertas": [f"{a.nivel}: {a.motivo}" for a in alertas]}
        reg.sources = [s for a in alertas for s in a.sources]
        return {"alertas": alertas}

    return no


# ---------------------------------------------------------------- auxiliares


def _resumo(paciente: Patient) -> str:
    partes = [f"{paciente.idade} anos, sexo {paciente.sexo}"]
    if paciente.queixa_principal:
        partes.append(f"queixa: {paciente.queixa_principal}")
    if paciente.comorbidades:
        partes.append("comorbidades: " + ", ".join(paciente.comorbidades))
    if paciente.alergias:
        partes.append("alergias: " + ", ".join(paciente.alergias))
    return "; ".join(partes)


def _consulta(paciente: Patient | None) -> str:
    assert paciente is not None
    return " ".join([paciente.queixa_principal or "", *paciente.comorbidades]).strip()


def pergunta_conduta(paciente: Patient | None, exames: list[Exam]) -> str:
    """Pergunta que o nó ``sugerir_conduta`` faz à LLM. O dataset SFT (spec 01) usa a mesma."""
    assert paciente is not None
    pendentes = [e.tipo for e in exames if e.status == "pendente"]
    criticos = [f"{e.tipo} ({e.resultado})" for e in exames if e.status == "critico"]
    linhas = [
        f"Paciente {paciente.id} recebido: {_resumo(paciente)}.",
        "Exames pendentes: " + (", ".join(pendentes) or "nenhum") + ".",
        "Resultados críticos: " + (", ".join(criticos) or "nenhum") + ".",
        "Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.",
    ]
    return "\n".join(linhas)


def _alertas_regra(deps: DependenciasFluxo, estado: EstadoPacienteRecebido) -> list[Alert]:
    paciente = estado["paciente"]
    assert paciente is not None
    return alertas_de_regra(
        paciente,
        estado.get("exames", []),
        trace_id=estado["trace_id"],
        agora=deps.relogio(),
        limites=deps.limites,
    )


def _apos_carregar(estado: EstadoPacienteRecebido) -> str:
    return END if estado.get("encerrado") else "verificar_exames_pendentes"


def _apos_guardrails(estado: EstadoPacienteRecebido) -> str:
    sugestao = estado["sugestao"]
    bloqueada = sugestao is None or sugestao.bloqueado_por_guardrail is not None
    return "emitir_alertas" if bloqueada else NO_APROVACAO


# ---------------------------------------------------------------- interface pública


def novo_checkpointer() -> InMemorySaver:
    """``InMemorySaver`` que aceita explicitamente os contratos de ``domain/`` no estado."""
    permitidos = [(m.__module__, m.__name__) for m in CONTRATOS]
    return InMemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=permitidos))


def construir_grafo(
    deps: DependenciasFluxo, checkpointer: BaseCheckpointSaver | None = None
) -> CompiledStateGraph:
    """Compila o grafo ``paciente_recebido``. Sem checkpointer, usa ``novo_checkpointer()``."""
    nos: list[tuple[str, Callable[[DependenciasFluxo], NoFn]]] = [
        ("carregar_paciente", _carregar_paciente),
        ("verificar_exames_pendentes", _verificar_exames_pendentes),
        ("buscar_protocolos", _buscar_protocolos),
        ("sugerir_conduta", _sugerir_conduta),
        ("guardrails", _guardrails),
        (NO_APROVACAO, _aprovacao_humana),
        ("emitir_alertas", _emitir_alertas),
    ]
    grafo = StateGraph(EstadoPacienteRecebido)
    for nome, fabrica in nos:
        grafo.add_node(nome, _auditado(deps, nome, fabrica(deps)))

    grafo.add_edge(START, "carregar_paciente")
    grafo.add_conditional_edges(
        "carregar_paciente", _apos_carregar, ["verificar_exames_pendentes", END]
    )
    grafo.add_edge("verificar_exames_pendentes", "buscar_protocolos")
    grafo.add_edge("buscar_protocolos", "sugerir_conduta")
    grafo.add_edge("sugerir_conduta", "guardrails")
    grafo.add_conditional_edges("guardrails", _apos_guardrails, [NO_APROVACAO, "emitir_alertas"])
    grafo.add_edge(NO_APROVACAO, "emitir_alertas")
    grafo.add_edge("emitir_alertas", END)
    return grafo.compile(checkpointer=checkpointer or novo_checkpointer(), name=NOME)


def _config(trace_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": trace_id}}


def _resultado(grafo: CompiledStateGraph, trace_id: str) -> ResultadoFluxo:
    snapshot = grafo.get_state(_config(trace_id))
    estado = normalizar(snapshot.values)
    if NO_APROVACAO in snapshot.next:
        pendente = normalizar(next(i.value for t in snapshot.tasks for i in t.interrupts))
        return ResultadoFluxo(
            trace_id=trace_id,
            situacao="aguardando_revisao",
            sugestao=estado.get("sugestao"),
            alertas=[],
            pendente=pendente,
        )
    if estado.get("encerrado"):
        return ResultadoFluxo(
            trace_id=trace_id,
            situacao="encerrado",
            sugestao=None,
            alertas=[],
            motivo=estado["encerrado"],
        )
    return ResultadoFluxo(
        trace_id=trace_id,
        situacao="concluido",
        sugestao=estado.get("sugestao"),
        alertas=estado.get("alertas", []),
    )


def iniciar(
    grafo: CompiledStateGraph, patient_id: str, *, trace_id: str | None = None
) -> ResultadoFluxo:
    """Roda o fluxo até o ``interrupt`` de aprovação humana ou até o fim."""
    trace_id = trace_id or novo_trace_id()
    grafo.invoke({"trace_id": trace_id, "patient_id": patient_id}, _config(trace_id))
    return _resultado(grafo, trace_id)


def retomar(grafo: CompiledStateGraph, trace_id: str, revisao: HumanReview) -> ResultadoFluxo:
    """Retoma o fluxo parado com a decisão do médico.

    Valida antes de retomar: se a retomada falhasse dentro do nó, o LangGraph guardaria o valor
    inválido e o repetiria nas tentativas seguintes.
    """
    if revisao.trace_id != trace_id:
        raise ValueError(
            f"HumanReview do trace_id {revisao.trace_id} não serve para a execução {trace_id}"
        )
    if NO_APROVACAO not in grafo.get_state(_config(trace_id)).next:
        raise ValueError(f"a execução {trace_id} não está aguardando aprovação humana")
    grafo.invoke(Command(resume=revisao.model_dump(mode="json")), _config(trace_id))
    return _resultado(grafo, trace_id)
