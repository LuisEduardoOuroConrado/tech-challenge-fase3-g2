"""Retomada mista do notebook, sem Colab, GPU ou subprocessos reais."""

import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

QWEN = "Qwen/Qwen2.5-1.5B-Instruct"
LLAMA = "meta-llama/Llama-3.2-3B-Instruct"


def executar_celula(modos, tmp_path, monkeypatch, chamadas=None):
    if chamadas is None:
        chamadas = []

    def rodar(comando, *, env):
        chamadas.append(comando)
        return SimpleNamespace(returncode=0)

    google = ModuleType("google")
    colab = ModuleType("google.colab")
    colab.userdata = SimpleNamespace(get=lambda nome: "token-ficticio")
    google.colab = colab
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.colab", colab)
    notebook = Path(__file__).resolve().parents[2] / "notebooks/01_finetune_colab.ipynb"
    celula = json.loads(notebook.read_text(encoding="utf-8"))["cells"][7]
    namespace = {
        "os": SimpleNamespace(environ={}),
        "subprocess": SimpleNamespace(run=rodar),
        "MODOS": modos,
        "PY": "python-isolado",
        "BASE": tmp_path,
        "CAMINHOS": [Path("train.jsonl"), Path("val.jsonl")],
        "USAR_FIXTURES": True,
    }
    exec(compile("".join(celula["source"]), str(notebook), "exec"), namespace)
    return chamadas, namespace["RESULTADOS"]


@pytest.mark.parametrize(
    ("modo_qwen", "modo_llama", "esperados"),
    [
        ("pular", "novo", [(LLAMA, False)]),
        ("pular", "retomar", [(LLAMA, True)]),
        ("retomar", "novo", [(QWEN, True), (LLAMA, False)]),
        ("novo", "novo", [(QWEN, False), (LLAMA, False)]),
        ("pular", "pular", []),
    ],
)
def test_lote_respeita_estado_de_cada_modelo(
    tmp_path, monkeypatch, modo_qwen, modo_llama, esperados
):
    modos = {QWEN: modo_qwen, LLAMA: modo_llama}
    chamadas, resultados = executar_celula(modos, tmp_path, monkeypatch)
    assert len(chamadas) == len(esperados)
    for comando, (modelo, retoma) in zip(chamadas, esperados, strict=True):
        assert comando[comando.index("--model") + 1] == modelo
        assert ("--resume" in comando) is retoma
        assert comando.count("--data") == 2
        assert "--fixtures" in comando
        assert comando[comando.index("--out") + 1] == str(tmp_path / modelo.split("/")[-1])
    for resultado in resultados:
        if modos[resultado["modelo"]] == "pular":
            # Pular não certifica a conclusão nem a receita anterior.
            assert resultado["exit_code"] is None
        else:
            assert resultado["exit_code"] == 0


@pytest.mark.parametrize(
    "modos",
    [
        {QWEN: "novo"},
        {QWEN: "novo", LLAMA: "continuar"},
        {QWEN: "novo", LLAMA: "novo", "outro": "novo"},
    ],
)
def test_configuracao_invalida_nao_inicia_modelo_anterior(tmp_path, monkeypatch, modos):
    chamadas = []
    with pytest.raises(ValueError, match="configure MODOS"):
        executar_celula(modos, tmp_path, monkeypatch, chamadas=chamadas)
    assert chamadas == []
