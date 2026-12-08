"""Regras de alerta determinísticas (spec 04, seção 2)."""

from datetime import timedelta

import pytest
from dubles import AGORA

from medassist.domain import SinaisVitais, novo_trace_id
from medassist.flows.alertas import LimitesAlerta, alertas_de_regra, regra_do_alerta

TRACE = novo_trace_id()


def _regras(paciente, exames, agora=AGORA, limites=None) -> set[str]:
    alertas = alertas_de_regra(paciente, exames, trace_id=TRACE, agora=agora, limites=limites)
    assert all(a.origem == "regra" and a.sources and a.trace_id == TRACE for a in alertas)
    return {regra_do_alerta(a) for a in alertas}


def test_exemplo_da_spec_pac_0001(pacientes, exames):
    assert _regras(pacientes["PAC-0001"], exames) == {
        "exame_critico",
        "exame_pendente_atrasado",
        "pa_baixa",
        "spo2_baixa",
        "fr_alta",
        "temperatura_alterada",
    }


def test_exemplo_da_spec_pac_0003_sem_alertas(pacientes, exames):
    assert _regras(pacientes["PAC-0003"], exames) == set()


def test_alertas_so_do_proprio_paciente(pacientes, exames):
    alertas = alertas_de_regra(pacientes["PAC-0001"], exames, trace_id=TRACE, agora=AGORA)
    assert {a.patient_id for a in alertas} == {"PAC-0001"}


def test_exame_critico_cita_o_exame(pacientes, exames):
    alertas = alertas_de_regra(pacientes["PAC-0001"], exames, trace_id=TRACE, agora=AGORA)
    critico = next(a for a in alertas if regra_do_alerta(a) == "exame_critico")
    assert critico.nivel == "critico"
    assert critico.sources[0].ref == "EXA-00003"


def test_exame_pendente_dentro_do_prazo_nao_dispara(pacientes, exames):
    pendente = next(e for e in exames if e.id == "EXA-00001")
    logo_depois = pendente.solicitado_em + timedelta(hours=3)
    assert "exame_pendente_atrasado" not in _regras(pacientes["PAC-0001"], exames, logo_depois)


def _com_sinais(paciente, **sinais):
    base = paciente.sinais_vitais.model_dump()
    return paciente.model_copy(update={"sinais_vitais": SinaisVitais(**{**base, **sinais})})


NORMAIS = dict(
    pa_sistolica=120,
    pa_diastolica=80,
    fc=80,
    fr=16,
    temperatura=36.8,
    spo2=98,
    glicemia_capilar=100,
)


@pytest.mark.parametrize(
    ("regra", "dispara", "nao_dispara"),
    [
        ("pa_baixa", {"pa_sistolica": 89}, {"pa_sistolica": 90}),
        ("spo2_baixa", {"spo2": 91}, {"spo2": 92}),
        ("fc_alterada", {"fc": 121}, {"fc": 120}),
        ("fc_alterada", {"fc": 49}, {"fc": 50}),
        ("fr_alta", {"fr": 22}, {"fr": 21}),
        ("temperatura_alterada", {"temperatura": 38.0}, {"temperatura": 37.9}),
        ("temperatura_alterada", {"temperatura": 35.9}, {"temperatura": 36.0}),
        ("glicemia_alterada", {"glicemia_capilar": 69}, {"glicemia_capilar": 70}),
        ("glicemia_alterada", {"glicemia_capilar": 251}, {"glicemia_capilar": 250}),
    ],
)
def test_cada_regra_de_sinal_vital_dispara_e_nao_dispara(pacientes, regra, dispara, nao_dispara):
    paciente = pacientes["PAC-0001"]
    assert regra in _regras(_com_sinais(paciente, **{**NORMAIS, **dispara}), [])
    assert regra not in _regras(_com_sinais(paciente, **{**NORMAIS, **nao_dispara}), [])


def test_glicemia_baixa_e_critica_e_alta_e_atencao(pacientes):
    paciente = pacientes["PAC-0001"]
    for valor, nivel in [(60, "critico"), (300, "atencao")]:
        p = _com_sinais(paciente, **{**NORMAIS, "glicemia_capilar": valor})
        (alerta,) = alertas_de_regra(p, [], trace_id=TRACE, agora=AGORA)
        assert alerta.nivel == nivel


def test_sinal_vital_ausente_nao_dispara(pacientes):
    paciente = pacientes["PAC-0001"]
    vazio = paciente.model_copy(
        update={"sinais_vitais": SinaisVitais(aferido_em=paciente.atualizado_em)}
    )
    assert _regras(vazio, []) == set()


def test_limites_configuraveis(pacientes, exames):
    paciente = pacientes["PAC-0001"]
    assert "exame_pendente_atrasado" not in _regras(
        paciente, exames, limites=LimitesAlerta(horas_pendente=24)
    )


def test_exame_com_resultado_nao_dispara(pacientes, exames):
    ecg = next(e for e in exames if e.id == "EXA-00005")
    paciente = pacientes["PAC-0002"].model_copy(update={"sinais_vitais": None})
    assert _regras(paciente, [ecg]) == set()
