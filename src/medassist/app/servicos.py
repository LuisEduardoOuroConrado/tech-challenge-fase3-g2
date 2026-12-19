"""Serviços do app Streamlit, sem Streamlit (spec 04, seção 3).

A tela (``streamlit_app.py``) só desenha: quem monta o grafo, o assistente e a leitura do audit
log é este módulo, testável com ``pytest`` puro. As peças são as mesmas da CLI (``medassist
fluxo``): ``RepositorioSQLite``, BM25 (ADR 0004), ``montar_dependencias``, ``iniciar``/``retomar``
e ``AuditLogger``.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph
from pydantic import JsonValue

from medassist.assistant.llm import criar_llm
from medassist.assistant.rag import indexar_protocolos
from medassist.assistant.tools.prontuario import RepositorioSQLite
from medassist.data_pipeline.base import ler_base
from medassist.domain import AssistantAnswer, Exam, Patient, agora
from medassist.flows import (
    DependenciasFluxo,
    construir_grafo,
    construir_grafo_triagem,
    montar_dependencias,
)
from medassist.safety.audit import AuditLogger

# Fluxos LangGraph que o app oferece: nome → (rótulo na tela, rótulo do texto da LLM).
FLUXOS = {
    "paciente_recebido": ("Paciente recebido (conduta inicial)", "Sugestão de conduta"),
    "triagem": ("Triagem NEWS2 (passagem de caso SBAR)", "Passagem de caso SBAR"),
}


def ler_instante(texto: str) -> datetime:
    """Instante ISO com fuso (ex.: ``2026-12-01T15:00-03:00``); sem fuso → ``ValueError``."""
    instante = datetime.fromisoformat(texto.strip())
    if instante.tzinfo is None:
        raise ValueError("informe o fuso, ex.: 2026-12-01T15:00-03:00")
    return instante


@dataclass(frozen=True)
class ConfigApp:
    """Caminhos e relógio do app; ``do_ambiente`` lê as variáveis ``MEDASSIST_*``."""

    base: Path = Path("data/hospital.db")
    protocolos: Path = Path("data/protocolos")
    audit: Path = Path("logs/audit.jsonl")
    agora: datetime | None = None  # None = relógio real; os dados sintéticos são de dez/2026

    @classmethod
    def do_ambiente(cls, ambiente: Mapping[str, str] | None = None) -> ConfigApp:
        amb = os.environ if ambiente is None else ambiente
        padrao = cls()
        instante = amb.get("MEDASSIST_AGORA", "").strip()
        return cls(
            base=Path(amb.get("MEDASSIST_BASE", padrao.base)),
            protocolos=Path(amb.get("MEDASSIST_PROTOCOLOS", padrao.protocolos)),
            audit=Path(amb.get("MEDASSIST_AUDIT", padrao.audit)),
            agora=ler_instante(instante) if instante else None,
        )


@dataclass
class Servicos:
    """O que a tela usa numa sessão; o grafo guarda as execuções paradas (``InMemorySaver``)."""

    config: ConfigApp
    model_version: str
    pacientes: list[Patient]
    exames: dict[str, list[Exam]]
    deps: DependenciasFluxo
    grafos: dict[str, CompiledStateGraph]  # um por fluxo de FLUXOS, mesmas dependências
    audit: AuditLogger

    @property
    def grafo(self) -> CompiledStateGraph:
        """O fluxo principal, ``paciente_recebido``."""
        return self.grafos["paciente_recebido"]


def criar_servicos(config: ConfigApp, *, llm: BaseChatModel | None = None) -> Servicos:
    """Monta repositório, buscador, log, assistente e grafo; sem base → ``FileNotFoundError``.

    Sem ``llm``, usa ``criar_llm()`` (``MEDASSIST_LLM``: ``fake`` por padrão, ou ``ollama``).
    """
    if not config.protocolos.is_dir():
        raise FileNotFoundError(f"pasta de protocolos não encontrada: {config.protocolos}")
    repo = RepositorioSQLite(config.base)  # explica `medassist dados base` se faltar a base
    pacientes, exames = ler_base(config.base)
    model_version = type(llm).__name__ if llm is not None else None
    if llm is None:
        llm, model_version = criar_llm()
    instante = config.agora
    audit = AuditLogger(config.audit)
    deps = montar_dependencias(
        repo=repo,
        buscador=indexar_protocolos(config.protocolos),
        audit=audit,
        llm=llm,
        model_version=model_version,
        relogio=(lambda: instante) if instante is not None else agora,
    )
    por_paciente: dict[str, list[Exam]] = {}
    for e in exames:
        por_paciente.setdefault(e.patient_id, []).append(e)
    return Servicos(
        config=config,
        model_version=model_version or type(llm).__name__,
        pacientes=pacientes,
        exames=por_paciente,
        deps=deps,
        grafos={
            "paciente_recebido": construir_grafo(deps),
            "triagem": construir_grafo_triagem(deps),
        },
        audit=audit,
    )


def perguntar(servicos: Servicos, pergunta: str, patient_id: str | None = None) -> AssistantAnswer:
    """Pergunta livre ao assistente, com o mesmo ``responder`` do fluxo (guardrails e fontes).

    Resposta sobre conduta volta com ``requer_validacao_humana=True``: é rascunho; quem aprova
    conduta é o fluxo ``paciente_recebido``.
    """
    return servicos.deps.responder(pergunta, patient_id, modo="pergunta")


# ---------------------------------------------------------------- leitura do audit log


@dataclass(frozen=True)
class ResumoExecucao:
    """Uma execução no ``audit.jsonl``, para a lista da aba de log."""

    trace_id: str
    inicio: datetime
    fim: datetime
    fluxo: str  # prefixo do primeiro nó: "paciente_recebido" ou "assistente"
    patient_id: str | None
    eventos: int
    ultima_decisao: str | None


@dataclass(frozen=True)
class LinhaAudit:
    """Um nó da execução, na ordem em que foi gravado."""

    timestamp: datetime
    node: str
    decision: str | None
    latency_ms: float
    refs: list[str]
    model_version: str | None
    input: dict[str, JsonValue]
    output: dict[str, JsonValue]


def execucoes(audit: AuditLogger) -> list[ResumoExecucao]:
    """Execuções gravadas, da mais recente para a mais antiga.

    A ordem é a do arquivo (posição do último evento), não o ``timestamp``: com o relógio fixo da
    demonstração, os nós do grafo saem todos com o mesmo instante.
    """
    grupos: dict[str, list] = {}
    ultima: dict[str, int] = {}
    for posicao, evento in enumerate(audit.eventos()):
        grupos.setdefault(evento.trace_id, []).append(evento)
        ultima[evento.trace_id] = posicao
    resumos = []
    for trace_id in sorted(grupos, key=ultima.__getitem__, reverse=True):
        eventos = grupos[trace_id]
        patient_id = next(
            (e.input["patient_id"] for e in eventos if isinstance(e.input.get("patient_id"), str)),
            None,
        )
        decisoes = [e.decision for e in eventos if e.decision]
        resumos.append(
            ResumoExecucao(
                trace_id=trace_id,
                inicio=eventos[0].timestamp,
                fim=eventos[-1].timestamp,
                fluxo=eventos[0].node.split(".")[0],
                patient_id=patient_id,
                eventos=len(eventos),
                ultima_decisao=decisoes[-1] if decisoes else None,
            )
        )
    return resumos


def linha_do_tempo(audit: AuditLogger, trace_id: str) -> list[LinhaAudit]:
    """Os eventos de uma execução (grafo e assistente juntos), como a aba de log mostra."""
    return [
        LinhaAudit(
            timestamp=e.timestamp,
            node=e.node,
            decision=e.decision,
            latency_ms=e.latency_ms,
            refs=[s.ref for s in e.sources],
            model_version=e.model_version,
            input=e.input,
            output=e.output,
        )
        for e in audit.eventos(trace_id)
    ]
