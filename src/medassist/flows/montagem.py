"""Montagem do fluxo com as peças reais da parte D (spec 04, critério S2).

Liga ``responder`` (com o LLM de ``criar_llm``), ``verificar_saida`` e o registro de auditoria às
``DependenciasFluxo`` do grafo. A CLI, o app e os testes usam esta função; os testes trocam só o
LLM (``FakeLLM``) e o destino do log.

O assistente e o grafo gravam no mesmo log e com o mesmo ``trace_id``: os passos
``assistente.*`` aparecem logo antes do evento ``paciente_recebido.sugerir_conduta``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from functools import partial

from langchain_core.language_models import BaseChatModel

from medassist.assistant.chain import Dependencias, responder
from medassist.assistant.llm import criar_llm
from medassist.assistant.rag import BuscadorProtocolos
from medassist.assistant.tools.prontuario import RepositorioProntuario
from medassist.domain import agora
from medassist.flows.alertas import LimitesAlerta
from medassist.flows.paciente_recebido import DependenciasFluxo
from medassist.safety.audit import RegistroAuditoria
from medassist.safety.guardrails import verificar_saida


def montar_dependencias(
    *,
    repo: RepositorioProntuario,
    buscador: BuscadorProtocolos,
    audit: RegistroAuditoria,
    llm: BaseChatModel | None = None,
    model_version: str | None = None,
    relogio: Callable[[], datetime] = agora,
    limites: LimitesAlerta | None = None,
) -> DependenciasFluxo:
    """Dependências do grafo com ``responder`` e ``verificar_saida`` reais.

    Sem ``llm``, usa ``criar_llm()`` (``MEDASSIST_LLM``: ``fake`` por padrão, ou ``ollama``).
    """
    if llm is None:
        llm, model_version = criar_llm()
    assistente = Dependencias(
        llm=llm,
        model_version=model_version or type(llm).__name__,
        repo=repo,
        buscador=buscador,
        audit=audit,
    )
    return DependenciasFluxo(
        repo=repo,
        buscador=buscador,
        responder=partial(responder, deps=assistente),
        verificar_saida=verificar_saida,
        audit=audit,
        relogio=relogio,
        limites=limites or LimitesAlerta(),
    )
