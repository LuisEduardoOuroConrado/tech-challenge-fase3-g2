"""Dublês das peças da parte D (spec 03), com as mesmas assinaturas, para testar o fluxo sozinho.

Saem quando ``assistant``/``safety`` existirem (critério S2 da spec 04): os testes do fluxo passam a
usar ``responder``, ``verificar_saida`` e ``AuditLogger`` reais com ``FakeLLM``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medassist.domain import AssistantAnswer, AuditEvent, Exam, Patient, Source, novo_trace_id

# Relógio fixo: 01/12/2026 14:00 (-03:00), algumas horas depois das fixtures.
AGORA = datetime(2026, 12, 1, 14, 0, tzinfo=timezone(timedelta(hours=-3)))

PROTOCOLO_SEPSE = Source(
    tipo="protocolo",
    ref="sepse#2.1",
    trecho="Suspeita de sepse: colher lactato e hemoculturas e iniciar antibiótico na 1ª hora.",
)


@dataclass
class RepositorioMemoria:
    pacientes: dict[str, Patient]
    lista_exames: list[Exam]

    def paciente(self, patient_id: str) -> Patient | None:
        return self.pacientes.get(patient_id)

    def exames(self, patient_id: str, status: str | None = None) -> list[Exam]:
        return [
            e
            for e in self.lista_exames
            if e.patient_id == patient_id and (status is None or e.status == status)
        ]


@dataclass
class BuscadorFixo:
    fontes: list[Source] = field(default_factory=lambda: [PROTOCOLO_SEPSE])
    consultas: list[str] = field(default_factory=list)

    def buscar(self, consulta: str, k: int = 4) -> list[Source]:
        self.consultas.append(consulta)
        return self.fontes[:k]


@dataclass
class ResponderFalso:
    """Devolve sempre o mesmo texto citando o protocolo; registra as chamadas."""

    texto: str = "Seguir o protocolo de sepse: colher lactato e hemoculturas [sepse#2.1]."
    bloqueado_por_guardrail: str | None = None
    chamadas: list[dict] = field(default_factory=list)

    def __call__(self, pergunta, patient_id=None, *, modo="pergunta", trace_id=None):
        self.chamadas.append({"pergunta": pergunta, "patient_id": patient_id, "modo": modo})
        return AssistantAnswer(
            texto=self.texto,
            sources=[] if self.bloqueado_por_guardrail else [PROTOCOLO_SEPSE],
            requer_validacao_humana=modo == "conduta",
            bloqueado_por_guardrail=self.bloqueado_por_guardrail,
            trace_id=trace_id or novo_trace_id(),
        )


@dataclass(frozen=True)
class Resultado:
    aprovado: bool
    regra: str | None = None

    @property
    def decision(self) -> str:
        return "guardrail:aprovado" if self.aprovado else f"guardrail:bloqueado:{self.regra}"


def verificar_saida_falso(texto: str) -> Resultado:
    """Bloqueia só o marcador ``PRESCREVO`` (a regra real é da parte D)."""
    return Resultado(False, "prescricao") if "PRESCREVO" in texto else Resultado(True)


@dataclass
class AuditJsonl:
    """Dublê do ``AuditLogger`` (spec 03): uma linha JSON por evento, UTF-8, append."""

    caminho: Path

    def registrar(self, evento: AuditEvent) -> None:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self.caminho.open("a", encoding="utf-8") as arquivo:
            arquivo.write(evento.model_dump_json() + "\n")

    def eventos(self, trace_id: str) -> list[AuditEvent]:
        if not self.caminho.exists():
            return []
        linhas = self.caminho.read_text(encoding="utf-8").splitlines()
        todos = (AuditEvent.model_validate_json(linha) for linha in linhas if linha.strip())
        return [e for e in todos if e.trace_id == trace_id]


@dataclass
class AuditMemoria:
    eventos: list[AuditEvent] = field(default_factory=list)

    def registrar(self, evento: AuditEvent) -> None:
        self.eventos.append(evento)

    def nos(self, trace_id: str) -> list[str]:
        return [e.node.split(".")[-1] for e in self.eventos if e.trace_id == trace_id]
