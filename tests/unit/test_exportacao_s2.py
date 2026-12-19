"""Integridade do transporte do adapter, sem importar torch ou carregar pesos."""

import hashlib
import json

import pytest

from notebooks.exportar_s2 import MODELO, REVISAO, validar_backup


@pytest.fixture
def backup(tmp_path):
    dataset = {
        "versao": "v1.1",
        "splits": {
            s: {"sha256": s, "n": n} for s, n in (("train", 549), ("val", 70), ("test", 71))
        },
    }
    m = {
        "status": "concluido",
        "test_usado": False,
        "contagens": {s: d["n"] for s, d in dataset["splits"].items()},
        "receita": {
            "fixtures": False,
            "modelo": MODELO,
            "revisao": REVISAO,
            "dados": [{"sha256": s} for s in dataset["splits"]],
        },
    }
    (tmp_path / "adapter").mkdir()
    arquivos = {
        "manifesto.json": json.dumps(m).encode(),
        "adapter/adapter_model.safetensors": "pesos sintéticos do teste".encode(),
        "adapter/adapter_config.json": b"{}",
    }
    for nome, dados in arquivos.items():
        (tmp_path / nome).write_bytes(dados)
    info = {
        "dataset": dataset,
        "arquivos": {
            nome: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
            for nome, b in arquivos.items()
        },
    }
    (tmp_path / "backup.json").write_text(json.dumps(info))
    return tmp_path, dataset, info


def test_backup_valido_tem_identidade_v1_1(backup):
    p, dataset, _ = backup
    assert validar_backup(p, dataset)["contagens"] == {"train": 549, "val": 70, "test": 71}


def test_transporte_corrompido_e_recusado(backup):
    p, dataset, _ = backup
    (p / "adapter/adapter_model.safetensors").write_bytes(b"peso corrompido")
    with pytest.raises(ValueError, match="backup divergente"):
        validar_backup(p, dataset)


def test_nao_aceita_pesos_fora_do_inventario(backup):
    p, dataset, info = backup
    del info["arquivos"]["adapter/adapter_model.safetensors"]
    (p / "backup.json").write_text(json.dumps(info))
    with pytest.raises(ValueError, match="backup sem"):
        validar_backup(p, dataset)


def test_nao_rotula_fixture_como_treino_v1_1(backup):
    p, dataset, info = backup
    f = p / "manifesto.json"
    m = json.loads(f.read_text())
    m["receita"]["fixtures"] = True
    f.write_text(json.dumps(m))
    info["arquivos"]["manifesto.json"] = {
        "bytes": f.stat().st_size,
        "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
    }
    (p / "backup.json").write_text(json.dumps(info))
    with pytest.raises(ValueError, match="não concluído ou não é"):
        validar_backup(p, dataset)
