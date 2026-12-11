"""Proveniência e configuração do piloto, sem métricas fabricadas."""

import csv
import hashlib
import json

import pytest
from pydantic import ValidationError

from medassist.finetune.artefatos import (
    assinatura_receita,
    salvar_json,
    salvar_loss,
    sha256_arquivo,
)
from medassist.finetune.config import ConfigPiloto


def test_hash_verifica_bytes_e_receita_sem_depender_da_ordem(tmp_path):
    caminho = tmp_path / "dados"
    caminho.write_bytes(b"a\r\nb\n")
    assert sha256_arquivo(caminho) == hashlib.sha256(b"a\r\nb\n").hexdigest()
    assert assinatura_receita({"a": 1, "b": 2}) == assinatura_receita({"b": 2, "a": 1})
    assert assinatura_receita({"seed": 42}) != assinatura_receita({"seed": 43})


def test_json_persiste_utf8_e_nao_destroi_anterior_com_nan(tmp_path):
    caminho = tmp_path / "rodada" / "manifesto.json"
    salvar_json(caminho, {"status": "não executado"})
    with pytest.raises(ValueError):
        salvar_json(caminho, {"loss": float("nan")})
    assert json.loads(caminho.read_text()) == {"status": "não executado"}
    assert not caminho.with_suffix(".json.tmp").exists()


def test_loss_so_registra_pontos_reais(tmp_path):
    caminho = tmp_path / "rodada" / "loss.csv"
    salvar_loss(
        caminho,
        [{"step": 1, "loss": 2.0}, {"step": 2, "eval_loss": 1.8}, {"train_runtime": 5}],
    )
    with caminho.open() as arquivo:
        linhas = list(csv.DictReader(arquivo))
    assert len(linhas) == 2
    assert linhas[0]["loss"] == "2.0" and linhas[0]["eval_loss"] == ""
    assert linhas[1]["eval_loss"] == "1.8" and linhas[1]["loss"] == ""


@pytest.mark.parametrize(
    "alteracao",
    [
        {"max_steps": 0},
        {"max_length": 0},
        {"learning_rate": -1},
        {"learning_rate": float("inf")},
        {"lora_dropout": 1},
        {"revisoes": {"modelo": "main"}},
        {"ignorado": True},
    ],
)
def test_config_recusa_parametros_invalidos(alteracao):
    with pytest.raises(ValidationError):
        ConfigPiloto(**alteracao)
