"""``medassist fluxo`` de ponta a ponta na CLI, com ``FakeLLM`` (spec 04, critério S2)."""

import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from medassist.cli import app
from medassist.safety.audit import AuditLogger

FIXTURES = Path(__file__).parents[1] / "fixtures"
runner = CliRunner()


@pytest.fixture
def rodar(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDASSIST_LLM", "fake")
    audit = tmp_path / "audit.jsonl"

    def _rodar(*args, entrada=None):
        base = [
            "fluxo",
            *args,
            "--pacientes",
            str(FIXTURES / "pacientes.json"),
            "--exames",
            str(FIXTURES / "exames.json"),
            "--audit",
            str(audit),
        ]
        resultado = runner.invoke(app, base, input=entrada)
        trace = re.search(r"trace_id (\w{32})", resultado.output)
        eventos = AuditLogger(audit).eventos(trace.group(1)) if trace else []
        return resultado, eventos

    return _rodar


def _nos(eventos):
    return [e.node for e in eventos if e.node.startswith("paciente_recebido.")]


def test_aprovado_por_opcao_conclui_e_emite_alertas(rodar):
    resultado, eventos = rodar("PAC-0001", "--decisao", "aprovado", "--revisor", "Dra. Demo")

    assert resultado.exit_code == 0, resultado.output
    assert "aguardando aprovação" in resultado.output
    assert "[exame_critico] creatinina" in resultado.output  # markup do Rich escapado
    assert "Conduta aprovado por Dra. Demo" in resultado.output
    assert _nos(eventos)[-2:] == [
        "paciente_recebido.aprovacao_humana",
        "paciente_recebido.emitir_alertas",
    ]
    assert any(e.node == "assistente.gerar" for e in eventos)


def test_decisao_perguntada_no_terminal(rodar):
    entrada = "talvez\neditado\nDr. Teste\nColher lactato e hemoculturas agora.\n"
    resultado, eventos = rodar("PAC-0001", entrada=entrada)

    assert resultado.exit_code == 0, resultado.output
    (aprovacao,) = [e for e in eventos if e.node.endswith("aprovacao_humana")]
    assert aprovacao.decision == "humano:editado"
    assert aprovacao.output["texto_final"] == "Colher lactato e hemoculturas agora."


def test_paciente_inexistente_sai_com_erro(rodar):
    resultado, eventos = rodar("PAC-9999")

    assert resultado.exit_code == 1
    assert "paciente_inexistente" in resultado.output
    (evento,) = eventos
    assert evento.decision == "encerrado:paciente_inexistente"


def test_decisao_invalida_na_opcao(rodar):
    resultado, _ = rodar("PAC-0001", "--decisao", "talvez")
    assert resultado.exit_code != 0


@pytest.mark.llm_real
def test_fluxo_com_modelo_real_no_ollama(rodar, monkeypatch):
    """Roda com ``pytest -m llm_real``: precisa do Ollama com o modelo ajustado (parte C)."""
    pytest.importorskip("langchain_ollama")
    monkeypatch.setenv("MEDASSIST_LLM", "ollama")
    resultado, eventos = rodar("PAC-0001", "--decisao", "rejeitado", "--revisor", "Dra. Demo")

    assert resultado.exit_code == 0, resultado.output
    (gerar,) = [e for e in eventos if e.node == "assistente.gerar"]
    assert gerar.model_version.startswith("ollama:")
