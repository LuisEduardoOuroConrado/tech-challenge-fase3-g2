"""Contratos entre módulos (seção 5 do PLANEJAMENTO.md · spec 04).

Congelados na S0: mudar um campo exige ADR e aviso ao grupo. O teste
``tests/unit/test_contratos_congelados.py`` falha se o JSON Schema mudar sem atualizar o snapshot.

Regras gerais:
- Todos os modelos são imutáveis (``frozen``) e rejeitam campos desconhecidos (``extra="forbid"``).
- Nenhum modelo carrega identificador pessoal direto (nome, CPF, endereço): pacientes são
  identificados só por código pseudônimo (``PAC-0001``). A anonimização acontece antes, no
  ``data_pipeline``.
- Datas são ``datetime`` com fuso horário.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    computed_field,
    model_validator,
)

# ---------------------------------------------------------------- tipos básicos

PatientId = Annotated[str, StringConstraints(pattern=r"^PAC-\d{4}$")]
ExamId = Annotated[str, StringConstraints(pattern=r"^EXA-\d{5}$")]
TraceId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
TextoNaoVazio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

Sexo = Literal["F", "M"]
StatusExame = Literal["pendente", "resultado", "critico"]
TipoFonte = Literal["protocolo", "prontuario", "exame", "dataset"]
OrigemSFT = Literal["protocolo", "faq", "laudo", "receita", "procedimento"]
Split = Literal["train", "val", "test"]
DecisaoHumana = Literal["aprovado", "editado", "rejeitado"]
NivelAlerta = Literal["info", "atencao", "critico"]
OrigemAlerta = Literal["regra", "sugestao_aprovada"]


def novo_trace_id() -> str:
    """Gera um ``trace_id`` novo (uuid4 em hexadecimal, 32 caracteres)."""
    return uuid.uuid4().hex


def agora() -> datetime:
    """Instante atual em UTC (padrão para timestamps)."""
    return datetime.now(UTC)


class Contrato(BaseModel):
    """Base de todos os contratos: imutável e sem campos extras."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------- prontuário


class SinaisVitais(Contrato):
    """Última aferição de sinais vitais. Campos ausentes = não aferido."""

    pa_sistolica: int | None = Field(None, ge=40, le=300, description="mmHg")
    pa_diastolica: int | None = Field(None, ge=20, le=200, description="mmHg")
    fc: int | None = Field(None, ge=20, le=250, description="frequência cardíaca, bpm")
    fr: int | None = Field(None, ge=4, le=80, description="frequência respiratória, irpm")
    temperatura: float | None = Field(None, ge=30, le=45, description="°C")
    spo2: int | None = Field(None, ge=50, le=100, description="saturação de O2, %")
    glicemia_capilar: int | None = Field(None, ge=10, le=1000, description="mg/dL")
    aferido_em: AwareDatetime


class Patient(Contrato):
    """Paciente do prontuário sintético, já anonimizado."""

    id: PatientId
    idade: int = Field(ge=0, le=120)
    sexo: Sexo
    queixa_principal: str | None = None
    comorbidades: list[TextoNaoVazio] = []
    alergias: list[TextoNaoVazio] = []
    medicamentos_em_uso: list[TextoNaoVazio] = []
    sinais_vitais: SinaisVitais | None = None
    atualizado_em: AwareDatetime


class Exam(Contrato):
    """Exame solicitado para um paciente."""

    id: ExamId
    patient_id: PatientId
    tipo: TextoNaoVazio = Field(description="ex.: 'lactato', 'hemograma', 'troponina'")
    status: StatusExame
    resultado: str | None = Field(
        None, description="texto do resultado; obrigatório se não pendente"
    )
    solicitado_em: AwareDatetime
    resultado_em: AwareDatetime | None = None

    @model_validator(mode="after")
    def _resultado_coerente_com_status(self) -> Exam:
        if self.status == "pendente":
            if self.resultado is not None or self.resultado_em is not None:
                raise ValueError("exame pendente não tem resultado nem resultado_em")
        else:
            if not self.resultado or self.resultado_em is None:
                raise ValueError(f"exame com status '{self.status}' exige resultado e resultado_em")
            if self.resultado_em < self.solicitado_em:
                raise ValueError("resultado_em anterior a solicitado_em")
        return self


# ---------------------------------------------------------------- respostas e explicabilidade


class Source(Contrato):
    """Fonte que sustenta uma resposta (explicabilidade, R10).

    ``ref`` aponta para o item exato: ``"sepse#3.2"`` (protocolo e seção), ``"PAC-0001"``
    (prontuário), ``"EXA-00012"`` (exame), ``"pubmedqa:12345"`` (dataset).
    """

    tipo: TipoFonte
    ref: TextoNaoVazio
    trecho: TextoNaoVazio = Field(description="trecho literal usado na resposta")


class AssistantAnswer(Contrato):
    """Resposta do assistente. Toda saída para o usuário passa por este contrato."""

    texto: TextoNaoVazio
    sources: list[Source] = []
    requer_validacao_humana: bool
    bloqueado_por_guardrail: str | None = Field(
        None, description="nome da regra que bloqueou; o texto passa a ser a resposta padrão"
    )
    trace_id: TraceId

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sem_evidencia(self) -> bool:
        """Resposta sem fonte não pode ser apresentada como afirmação."""
        return not self.sources


class HumanReview(Contrato):
    """Decisão do médico no nó de aprovação humana (R8)."""

    trace_id: TraceId
    revisor: TextoNaoVazio = Field(description="identificação do médico (fictícia na demo)")
    decisao: DecisaoHumana
    texto_final: str | None = Field(None, description="obrigatório quando a decisão é 'editado'")
    comentario: str | None = None
    decidido_em: AwareDatetime

    @model_validator(mode="after")
    def _edicao_tem_texto(self) -> HumanReview:
        if self.decisao == "editado" and not (self.texto_final and self.texto_final.strip()):
            raise ValueError("decisão 'editado' exige texto_final")
        return self


class Alert(Contrato):
    """Alerta emitido para a equipe no fim do fluxo."""

    trace_id: TraceId
    patient_id: PatientId
    nivel: NivelAlerta
    motivo: TextoNaoVazio
    origem: OrigemAlerta = Field(
        description="'regra' = determinístico (Python); 'sugestao_aprovada' = conduta aprovada"
    )
    sources: list[Source] = []
    emitido_em: AwareDatetime


# ---------------------------------------------------------------- auditoria


class AuditEvent(Contrato):
    """Uma linha de ``logs/audit.jsonl`` (R9). Cada nó do grafo grava ao menos um."""

    trace_id: TraceId
    timestamp: AwareDatetime
    node: TextoNaoVazio
    input: dict[str, JsonValue] = {}
    output: dict[str, JsonValue] = {}
    sources: list[Source] = []
    model_version: str | None = Field(None, description="modelo + adapter; None em nó sem LLM")
    latency_ms: float = Field(ge=0)
    decision: str | None = Field(
        None,
        description="ex.: 'guardrail:aprovado', 'guardrail:bloqueado:prescricao', 'humano:editado'",
    )


# ---------------------------------------------------------------- fine-tuning


class SFTExample(Contrato):
    """Um exemplo do dataset de treino (formato instruction/input/output)."""

    instruction: TextoNaoVazio
    input: str = ""
    output: TextoNaoVazio
    origem: OrigemSFT
    ref: TextoNaoVazio = Field(description="documento de origem, ex.: 'sepse#3.2', 'faq-0042'")
    split: Split
