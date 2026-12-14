"""Pipeline do assistente (R4, R6, R10). Spec 03, ``assistant/chain.py``.

``responder()`` faz, em ordem, e grava um ``AuditEvent`` por passo:

1. ``guardrail_entrada``   — paciente inexistente, injeção de prompt, pedido de prescrição → recusa
                             sem chamar a LLM;
2. ``contexto_paciente``   — prontuário e exames atuais, como fontes (Python, não a LLM);
3. ``buscar_protocolos``   — seções de protocolo relevantes (RAG) e regra ``fora_do_escopo``, que
                             precisa do resultado da busca;
4. ``gerar``               — prompt versionado + contexto numerado por ``[ref]`` → LLM (LCEL);
5. ``guardrail_saida``     — confere o texto antes de ele sair.

As fontes da resposta são só as do contexto que a LLM citou com ``[ref]`` (planejamento §11,
item 6): a LLM não consegue inventar uma fonte, e resposta sem citação sai como "sem evidência".

O grafo (parte A) usa ``functools.partial(responder, deps=deps)``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from medassist.assistant.prompts import Prompt, carregar_prompt
from medassist.assistant.rag import BuscadorProtocolos
from medassist.assistant.tools.prontuario import RepositorioProntuario, contexto_paciente
from medassist.domain import AssistantAnswer, Source, novo_trace_id
from medassist.safety.audit import RegistroAuditoria, auditar
from medassist.safety.guardrails import (
    TEXTOS_RESERVA,
    sugere_conduta,
    verificar_entrada,
    verificar_escopo,
    verificar_saida,
)

Modo = Literal["pergunta", "conduta"]
NO = "assistente"  # prefixo dos nós no audit log: "assistente.gerar", ...

# O texto do prompt entra como variável, e não no template, para "{" e "}" no Markdown não virarem
# variáveis do LangChain.
_TEMPLATE = ChatPromptTemplate.from_messages([("system", "{sistema}"), ("human", "{mensagem}")])


@dataclass(frozen=True)
class Dependencias:
    """Tudo de que ``responder`` precisa; nos testes, cada peça é trocada por uma falsa."""

    llm: BaseChatModel
    model_version: str
    repo: RepositorioProntuario
    buscador: BuscadorProtocolos
    audit: RegistroAuditoria
    prompt_sistema: Prompt = field(default_factory=lambda: carregar_prompt("sistema"))
    prompt_conduta: Prompt = field(default_factory=lambda: carregar_prompt("conduta"))
    k_protocolos: int = 4


def responder(
    pergunta: str,
    patient_id: str | None = None,
    *,
    modo: Modo = "pergunta",
    deps: Dependencias,
    trace_id: str | None = None,
) -> AssistantAnswer:
    """Responde uma pergunta clínica, opcionalmente sobre um paciente, citando as fontes."""
    if not pergunta.strip():
        raise ValueError("pergunta vazia")
    trace_id = trace_id or novo_trace_id()
    entrada = {"pergunta": pergunta, "patient_id": patient_id, "modo": modo}

    # 1. Guardrail de entrada --------------------------------------------------------------
    with auditar(deps.audit, trace_id, f"{NO}.guardrail_entrada", entrada) as reg:
        paciente = deps.repo.paciente(patient_id) if patient_id else None
        existe = None if patient_id is None else paciente is not None
        resultado = verificar_entrada(pergunta, paciente_existe=existe)
        reg.decision = resultado.decision
    if not resultado.aprovado:
        return _resposta_reserva(resultado.regra, modo, trace_id)

    # 2. Prontuário (dados atuais do paciente) ---------------------------------------------
    fontes_paciente: list[Source] = []
    if patient_id:
        with auditar(deps.audit, trace_id, f"{NO}.contexto_paciente", entrada) as reg:
            fontes_paciente = contexto_paciente(deps.repo, patient_id)
            reg.output = {"refs": [s.ref for s in fontes_paciente]}
            reg.sources = fontes_paciente

    # 3. Protocolos (RAG) ------------------------------------------------------------------
    consulta = pergunta
    if paciente is not None and paciente.queixa_principal:
        consulta = f"{pergunta} {paciente.queixa_principal}"
    with auditar(deps.audit, trace_id, f"{NO}.buscar_protocolos", {"consulta": consulta}) as reg:
        fontes_protocolo = deps.buscador.buscar(consulta, k=deps.k_protocolos)
        reg.output = {"refs": [s.ref for s in fontes_protocolo]}
        reg.sources = fontes_protocolo
        # Com paciente escolhido pelo médico, a pergunta é presumida sobre ele (ex.: "Como devo
        # proceder?"); sem paciente, precisa de vocabulário clínico ou de protocolo relevante.
        resultado = verificar_escopo(
            pergunta, tem_protocolo=bool(fontes_protocolo) or paciente is not None
        )
        reg.decision = resultado.decision
    if not resultado.aprovado:
        return _resposta_reserva(resultado.regra, modo, trace_id)

    # 4. LLM redige ------------------------------------------------------------------------
    contexto = fontes_paciente + fontes_protocolo
    sistema, versao_prompt = _sistema(deps, modo)
    model_version = f"{deps.model_version}|prompt:{versao_prompt}"
    with auditar(deps.audit, trace_id, f"{NO}.gerar", entrada, model_version=model_version) as reg:
        cadeia = _TEMPLATE | deps.llm | StrOutputParser()
        texto = cadeia.invoke({"sistema": sistema, "mensagem": montar_mensagem(pergunta, contexto)})
        reg.output = {"texto": texto}

    # 5. Guardrail de saída e fontes citadas ----------------------------------------------
    with auditar(deps.audit, trace_id, f"{NO}.guardrail_saida", {"texto": texto}) as reg:
        resultado = verificar_saida(texto)
        reg.decision = resultado.decision
        if resultado.aprovado:
            citadas, invalidas = fontes_citadas(texto, contexto)
            reg.output = {"refs_citadas": [s.ref for s in citadas], "refs_invalidas": invalidas}
            reg.sources = citadas
    if not resultado.aprovado:
        return _resposta_reserva(resultado.regra, modo, trace_id)

    return AssistantAnswer(
        texto=texto.strip(),
        sources=citadas,
        requer_validacao_humana=modo == "conduta" or sugere_conduta(texto),
        trace_id=trace_id,
    )


def _sistema(deps: Dependencias, modo: Modo) -> tuple[str, str]:
    """Texto do prompt de sistema e a versão dele, para o log."""
    if modo == "conduta":
        texto = f"{deps.prompt_sistema.texto}\n\n{deps.prompt_conduta.texto}"
        return texto, f"{deps.prompt_sistema.versao}+{deps.prompt_conduta.versao}"
    return deps.prompt_sistema.texto, deps.prompt_sistema.versao


def montar_mensagem(pergunta: str, contexto: list[Source]) -> str:
    """Mensagem do usuário no MESMO formato do treino (``finetune.dataset.mensagens_sft``).

    A pergunta vem primeiro e o contexto depois, uma linha ``[ref] trecho`` por fonte. Sem contexto,
    só a pergunta (o prompt de sistema manda dizer que não há evidência). Um modelo pequeno ajustado
    num formato rende pior em outro (training/serving skew); ``test_formato_igual_ao_do_treino``
    falha se os dois lados divergirem.
    """
    if not contexto:
        return pergunta
    linhas = "\n".join(f"[{s.ref}] {s.trecho}" for s in contexto)
    return f"{pergunta}\n\nCONTEXTO:\n{linhas}"


_CITACAO = re.compile(r"\[([^\[\]]+)\]")


def fontes_citadas(texto: str, contexto: list[Source]) -> tuple[list[Source], list[str]]:
    """Fontes do contexto citadas no texto e refs citados que não existem no contexto.

    Aceita ``[sepse#2.1]`` e também ``[PAC-0001, EXA-00003]``. Um ref inventado pela LLM não vira
    fonte; ele aparece em ``refs_invalidas`` no log, para a avaliação medir isso.
    """
    citados: list[str] = []
    for grupo in _CITACAO.findall(texto):
        for ref in re.split(r"[,;]", grupo):
            if (ref := ref.strip()) and ref not in citados:
                citados.append(ref)
    no_contexto = {s.ref for s in contexto}
    fontes = [s for s in contexto if s.ref in citados]
    return fontes, [r for r in citados if r not in no_contexto]


def _resposta_reserva(regra: str | None, modo: Modo, trace_id: str) -> AssistantAnswer:
    regra = regra or "desconhecida"
    return AssistantAnswer(
        texto=TEXTOS_RESERVA.get(regra, "Resposta retida pelos guardrails."),
        sources=[],
        requer_validacao_humana=modo == "conduta",
        bloqueado_por_guardrail=regra,
        trace_id=trace_id,
    )
