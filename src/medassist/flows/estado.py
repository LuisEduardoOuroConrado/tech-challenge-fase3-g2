"""Estado do grafo ``paciente_recebido`` (spec 04, seção 2).

Tipo interno do módulo, não é contrato congelado: é montado só com contratos de ``domain/``.
"""

from __future__ import annotations

from typing import Any, TypedDict

from pydantic import BaseModel

from medassist.domain import Alert, AssistantAnswer, Exam, HumanReview, Patient, Source


class EstadoPacienteRecebido(TypedDict, total=False):
    trace_id: str  # também é o thread_id do checkpointer
    patient_id: str
    paciente: Patient | None
    exames: list[Exam]
    protocolos: list[Source]
    sugestao: AssistantAnswer | None
    guardrail: str  # ResultadoGuardrail.decision, ex.: "guardrail:aprovado"
    revisao: HumanReview | None
    alertas: list[Alert]
    encerrado: str | None  # motivo de fim antecipado, ex.: "paciente_inexistente"


def _modelo(cls: type[BaseModel], valor: Any) -> Any:
    """Revalida um contrato lido do checkpoint.

    O serializador do LangGraph reconstrói o modelo sem validar, e os modelos aninhados
    (``sources``, ``sinais_vitais``) voltam como ``dict``. ``dict(modelo)`` pega só os campos.
    """
    if valor is None:
        return None
    return cls.model_validate(dict(valor) if isinstance(valor, BaseModel) else valor)


_CAMPOS: dict[str, type[BaseModel]] = {
    "paciente": Patient,
    "sugestao": AssistantAnswer,
    "revisao": HumanReview,
}
_LISTAS: dict[str, type[BaseModel]] = {
    "exames": Exam,
    "protocolos": Source,
    "alertas": Alert,
    "exames_pendentes": Exam,
    "alertas_previstos": Alert,
}


def normalizar(valores: dict[str, Any]) -> dict[str, Any]:
    """Estado (ou payload do interrupt) com todos os contratos validados de novo."""
    saida = dict(valores)
    for campo, cls in _CAMPOS.items():
        if campo in saida:
            saida[campo] = _modelo(cls, saida[campo])
    for campo, cls in _LISTAS.items():
        if campo in saida:
            saida[campo] = [_modelo(cls, v) for v in saida[campo]]
    return saida
