"""Contratos entre módulos (modelos Pydantic da seção 5 do planejamento). Parte A."""

from medassist.domain.models import (
    Alert,
    AssistantAnswer,
    AuditEvent,
    Contrato,
    Exam,
    HumanReview,
    Patient,
    SFTExample,
    SinaisVitais,
    Source,
    agora,
    novo_trace_id,
)

__all__ = [
    "Alert",
    "AssistantAnswer",
    "AuditEvent",
    "Contrato",
    "Exam",
    "HumanReview",
    "Patient",
    "SFTExample",
    "SinaisVitais",
    "Source",
    "agora",
    "novo_trace_id",
]

# Ordem estável usada no snapshot do JSON Schema (teste de contratos congelados).
CONTRATOS = [
    SinaisVitais,
    Patient,
    Exam,
    Source,
    AssistantAnswer,
    HumanReview,
    Alert,
    AuditEvent,
    SFTExample,
]
