"""Regras dos contratos de medassist.domain (spec 04)."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from medassist.domain import (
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

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
FONTE = Source(tipo="protocolo", ref="sepse#2.1", trecho="dois critérios de SIRS")


# ------------------------------------------------------------ fixtures carregam


def test_fixtures_validam(pacientes, exames, sft_exemplos):
    assert set(pacientes) == {"PAC-0001", "PAC-0002", "PAC-0003"}
    assert {e.status for e in exames} == {"pendente", "resultado", "critico"}
    assert {e.split for e in sft_exemplos} == {"train", "val", "test"}
    assert all(e.patient_id in pacientes for e in exames)


# ------------------------------------------------------------ regras gerais


def test_contratos_sao_imutaveis(pacientes):
    with pytest.raises(ValidationError):
        pacientes["PAC-0001"].idade = 70


def test_campo_desconhecido_e_rejeitado():
    with pytest.raises(ValidationError, match="Extra inputs"):
        Source(tipo="protocolo", ref="x", trecho="y", nome_paciente="Fulano")


def test_paciente_nao_tem_campo_de_identificacao_direta():
    proibidos = {"nome", "cpf", "rg", "endereco", "telefone", "email", "data_nascimento"}
    assert proibidos.isdisjoint(Patient.model_fields)


def test_datas_sem_fuso_sao_rejeitadas():
    with pytest.raises(ValidationError):
        Patient(id="PAC-0009", idade=40, sexo="M", atualizado_em=datetime(2026, 12, 1, 10, 0))


@pytest.mark.parametrize("pid", ["PAC-1", "pac-0001", "PAC-00001", "0001"])
def test_id_de_paciente_segue_padrao(pid):
    with pytest.raises(ValidationError):
        Patient(id=pid, idade=40, sexo="M", atualizado_em=T0)


def test_sinais_vitais_fora_da_faixa_sao_rejeitados(pacientes):
    dados = pacientes["PAC-0001"].model_dump()
    dados["sinais_vitais"]["spo2"] = 140
    with pytest.raises(ValidationError):
        Patient.model_validate(dados)


def test_trace_id_gerado_e_valido():
    tid = novo_trace_id()
    assert len(tid) == 32 and tid != novo_trace_id()
    AssistantAnswer(texto="ok", requer_validacao_humana=False, trace_id=tid)


def test_agora_tem_fuso():
    assert agora().tzinfo is not None


# ------------------------------------------------------------ Exam


def _exame(**kw):
    base = dict(id="EXA-00099", patient_id="PAC-0001", tipo="lactato", solicitado_em=T0)
    return Exam(**(base | kw))


def test_exame_pendente_sem_resultado():
    assert _exame(status="pendente").resultado is None


def test_exame_pendente_com_resultado_e_rejeitado():
    with pytest.raises(ValidationError, match="pendente"):
        _exame(status="pendente", resultado="2,1 mmol/L", resultado_em=T0)


@pytest.mark.parametrize("status", ["resultado", "critico"])
def test_exame_com_status_final_exige_resultado(status):
    with pytest.raises(ValidationError, match="exige resultado"):
        _exame(status=status)
    assert _exame(status=status, resultado="4,0 mmol/L", resultado_em=T0).status == status


def test_resultado_antes_da_solicitacao_e_rejeitado():
    with pytest.raises(ValidationError, match="anterior"):
        _exame(status="resultado", resultado="x", resultado_em=T0 - timedelta(hours=1))


# ------------------------------------------------------------ respostas


def test_resposta_sem_fonte_fica_marcada_sem_evidencia():
    r = AssistantAnswer(texto="talvez", requer_validacao_humana=False, trace_id=novo_trace_id())
    assert r.sem_evidencia is True
    assert r.model_dump()["sem_evidencia"] is True


def test_resposta_com_fonte_tem_evidencia():
    r = AssistantAnswer(
        texto="abrir pacote",
        sources=[FONTE],
        requer_validacao_humana=True,
        trace_id=novo_trace_id(),
    )
    assert r.sem_evidencia is False


def test_resposta_vazia_e_rejeitada():
    with pytest.raises(ValidationError):
        AssistantAnswer(texto="   ", requer_validacao_humana=False, trace_id=novo_trace_id())


# ------------------------------------------------------------ aprovação humana e alertas


def test_edicao_humana_exige_texto_final():
    base = dict(trace_id=novo_trace_id(), revisor="Dra. Teste", decidido_em=T0)
    with pytest.raises(ValidationError, match="texto_final"):
        HumanReview(decisao="editado", **base)
    assert HumanReview(decisao="editado", texto_final="conduta ajustada", **base).texto_final
    assert HumanReview(decisao="aprovado", **base).texto_final is None


def test_alerta_valido():
    a = Alert(
        trace_id=novo_trace_id(),
        patient_id="PAC-0001",
        nivel="critico",
        motivo="creatinina crítica",
        origem="regra",
        emitido_em=T0,
    )
    assert a.sources == []


# ------------------------------------------------------------ auditoria


def test_evento_de_auditoria_serializa_em_json():
    ev = AuditEvent(
        trace_id=novo_trace_id(),
        timestamp=T0,
        node="guardrails",
        input={"texto": "prescreva amoxicilina 500 mg"},
        output={"bloqueado": True},
        sources=[FONTE],
        latency_ms=3.2,
        decision="guardrail:bloqueado:prescricao",
    )
    assert AuditEvent.model_validate_json(ev.model_dump_json()) == ev


def test_latencia_negativa_e_rejeitada():
    with pytest.raises(ValidationError):
        AuditEvent(trace_id=novo_trace_id(), timestamp=T0, node="x", latency_ms=-1)
