"""Apoio aos testes do fluxo: relógio fixo, protocolo de exemplo, log em memória e a montagem.

Desde a S2 (spec 04) o fluxo roda com as peças reais da parte D — ``responder``,
``verificar_saida``, ``RepositorioMemoria``, ``BuscadorFixo`` e ``AuditLogger`` — e só o LLM é o
``FakeLLM``. Sobram aqui dois dublês com motivo:

- ``AuditMemoria``: ``RegistroAuditoria`` em memória (a spec 03 prevê "uma lista em memória nos
  testes"); o arquivo JSONL de verdade é coberto em ``tests/integration``.
- ``verificar_saida_falso``: bloqueia o marcador ``PRESCREVO`` para testar a segunda checagem do
  nó ``guardrails`` (a regra ``prescricao`` real é da parte D e entra na S2).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone

from medassist.assistant.llm import FakeLLM
from medassist.assistant.rag import BuscadorFixo
from medassist.assistant.tools.prontuario import RepositorioMemoria
from medassist.domain import AuditEvent, Exam, Patient, Source
from medassist.flows import DependenciasFluxo, montar_dependencias

# Relógio fixo: 01/12/2026 14:00 (-03:00), algumas horas depois das fixtures.
AGORA = datetime(2026, 12, 1, 14, 0, tzinfo=timezone(timedelta(hours=-3)))

PROTOCOLO_SEPSE = Source(
    tipo="protocolo",
    ref="sepse#2.1",
    trecho="Suspeita de sepse: colher lactato e hemoculturas e iniciar antibiótico na 1ª hora.",
)

TEXTO_CONDUTA = "Seguir o protocolo de sepse: colher lactato e hemoculturas [sepse#2.1]."


def deps_reais(
    pacientes: dict[str, Patient],
    exames: list[Exam],
    audit,
    *,
    llm: FakeLLM | None = None,
    buscador=None,
    **kwargs,
) -> DependenciasFluxo:
    """Fluxo com as peças reais; por padrão o ``FakeLLM`` responde ``TEXTO_CONDUTA``."""
    deps = montar_dependencias(
        repo=RepositorioMemoria(pacientes, exames),
        buscador=buscador or BuscadorFixo([PROTOCOLO_SEPSE]),
        audit=audit,
        llm=llm or FakeLLM(padrao=TEXTO_CONDUTA),
        model_version="fake:FakeLLM",
        relogio=lambda: AGORA,
    )
    return replace(deps, **kwargs)  # ex.: verificar_saida=verificar_saida_falso


@dataclass(frozen=True)
class Resultado:
    aprovado: bool
    regra: str | None = None

    @property
    def decision(self) -> str:
        return "guardrail:aprovado" if self.aprovado else f"guardrail:bloqueado:{self.regra}"


def verificar_saida_falso(texto: str) -> Resultado:
    """Bloqueia só o marcador ``PRESCREVO``."""
    return Resultado(False, "prescricao") if "PRESCREVO" in texto else Resultado(True)


@dataclass
class AuditMemoria:
    eventos: list[AuditEvent] = field(default_factory=list)

    def registrar(self, evento: AuditEvent) -> None:
        self.eventos.append(evento)

    def nos(self, trace_id: str, prefixo: str = "paciente_recebido.") -> list[str]:
        """Nós do grafo daquela execução (sem os passos ``assistente.*``)."""
        return [
            e.node.removeprefix(prefixo)
            for e in self.eventos
            if e.trace_id == trace_id and e.node.startswith(prefixo)
        ]
