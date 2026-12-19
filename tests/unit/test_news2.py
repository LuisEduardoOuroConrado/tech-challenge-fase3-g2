"""NEWS2 (protocolo deterioracao-clinica#1.3): tabelas nas fronteiras e faixas de resposta."""

from datetime import datetime, timedelta, timezone

import pytest

from medassist.domain import SinaisVitais
from medassist.flows.news2 import NAO_REGISTRADOS, calcular_news2

AFERIDO = datetime(2026, 12, 1, 8, 0, tzinfo=timezone(timedelta(hours=-3)))
NORMAL = {"fr": 16, "spo2": 98, "pa_sistolica": 120, "fc": 70, "temperatura": 36.8}


def _sv(**valores):
    return SinaisVitais(aferido_em=AFERIDO, **(NORMAL | valores))


@pytest.mark.parametrize(
    ("campo", "valor", "pontos"),
    [
        ("fr", 8, 3), ("fr", 9, 1), ("fr", 11, 1), ("fr", 12, 0), ("fr", 20, 0),
        ("fr", 21, 2), ("fr", 24, 2), ("fr", 25, 3),
        ("spo2", 91, 3), ("spo2", 92, 2), ("spo2", 93, 2), ("spo2", 94, 1), ("spo2", 95, 1),
        ("spo2", 96, 0),
        ("pa_sistolica", 90, 3), ("pa_sistolica", 91, 2), ("pa_sistolica", 100, 2),
        ("pa_sistolica", 101, 1), ("pa_sistolica", 110, 1), ("pa_sistolica", 111, 0),
        ("pa_sistolica", 219, 0), ("pa_sistolica", 220, 3),
        ("fc", 40, 3), ("fc", 41, 1), ("fc", 50, 1), ("fc", 51, 0), ("fc", 90, 0),
        ("fc", 91, 1), ("fc", 110, 1), ("fc", 111, 2), ("fc", 130, 2), ("fc", 131, 3),
        ("temperatura", 35.0, 3), ("temperatura", 35.1, 1), ("temperatura", 36.0, 1),
        ("temperatura", 36.1, 0), ("temperatura", 38.0, 0), ("temperatura", 38.1, 1),
        ("temperatura", 39.0, 1), ("temperatura", 39.1, 2),
    ],
)  # fmt: skip
def test_tabelas_nas_fronteiras(campo, valor, pontos):
    escore = calcular_news2(_sv(**{campo: valor}))
    assert escore.pontos[campo] == pontos
    assert escore.total == pontos  # os outros parâmetros normais pontuam 0


def test_normal_e_baixo_e_marca_consciencia_e_o2_como_nao_registrados():
    escore = calcular_news2(_sv())
    assert (escore.total, escore.faixa) == (0, "baixo")
    assert escore.ausentes == list(NAO_REGISTRADOS)
    assert "não registrados: consciência, O2 suplementar" in escore.descricao()


@pytest.mark.parametrize(
    ("valores", "total", "faixa"),
    [
        ({"fc": 95, "temperatura": 38.5}, 2, "baixo"),
        ({"fr": 22, "fc": 115, "temperatura": 38.5}, 5, "urgente"),  # 5 ou mais
        ({"spo2": 90}, 3, "urgente"),  # 3 em um único parâmetro
        ({"fr": 26, "spo2": 91, "pa_sistolica": 88, "fc": 118, "temperatura": 38.9}, 12, "alto"),
        ({"fr": 22, "spo2": 93, "pa_sistolica": 105, "fc": 115}, 7, "alto"),  # 7 ou mais
    ],
)
def test_faixas_de_resposta_do_protocolo(valores, total, faixa):
    escore = calcular_news2(_sv(**valores))
    assert (escore.total, escore.faixa) == (total, faixa)


def test_sinal_nao_aferido_fica_fora_da_soma():
    sv = SinaisVitais(aferido_em=AFERIDO, fr=26, spo2=97)
    escore = calcular_news2(sv)
    assert escore.pontos == {"fr": 3, "spo2": 0}
    assert escore.ausentes[:3] == ["pa_sistolica", "fc", "temperatura"]
    assert escore.descricao().startswith("NEWS2 3 (urgente): FR 3; não registrados: PA sistólica")


def test_para_json_e_serializavel():
    import json

    dados = calcular_news2(_sv(spo2=90)).para_json()
    assert json.loads(json.dumps(dados))["faixa"] == "urgente"
