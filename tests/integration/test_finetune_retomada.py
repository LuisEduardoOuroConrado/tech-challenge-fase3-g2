"""Retomada recusa sobrescrita e receita diferente antes de carregar pesos."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")
hub = pytest.importorskip("huggingface_hub")
pytest.importorskip("peft")
pytest.importorskip("trl")

from medassist.finetune.config import CANDIDATOS, ConfigPiloto  # noqa: E402
from notebooks import colab_s1  # noqa: E402


def test_nao_sobrescreve_rodada_existente(tmp_path):
    with pytest.raises(ValueError, match="diretório já existe"):
        colab_s1.executar_piloto(CANDIDATOS[0], [], ConfigPiloto(), tmp_path, fixtures=True)


def test_nao_retoma_rodada_concluida(tmp_path):
    manifesto = tmp_path / "manifesto.json"
    manifesto.write_text(json.dumps({"status": "concluido"}))
    with pytest.raises(ValueError, match="já concluída"):
        colab_s1.executar_piloto(
            CANDIDATOS[0], [], ConfigPiloto(), tmp_path, fixtures=True, retomar=True
        )
    assert json.loads(manifesto.read_text()) == {"status": "concluido"}


@pytest.mark.parametrize("mesma_receita", [False, True])
def test_recusa_receita_diferente_ou_falta_de_checkpoint(tmp_path, monkeypatch, mesma_receita):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(hub.HfApi, "model_info", lambda *a, **kw: SimpleNamespace(sha="a" * 40))
    if mesma_receita:
        monkeypatch.setattr(colab_s1, "assinatura_receita", lambda receita: "anterior")
    original = {
        "status": "falhou",
        "receita": {"revisao": "a" * 40},
        "assinatura": "anterior",
    }
    manifesto = tmp_path / "manifesto.json"
    manifesto.write_text(json.dumps(original))
    esperado = "não há checkpoint" if mesma_receita else "receita mudou"
    with pytest.raises(ValueError, match=esperado):
        colab_s1.executar_piloto(
            CANDIDATOS[0],
            [Path("tests/fixtures/sft_exemplos.jsonl")],
            ConfigPiloto(),
            tmp_path,
            fixtures=True,
            retomar=True,
        )
    assert json.loads(manifesto.read_text()) == original
