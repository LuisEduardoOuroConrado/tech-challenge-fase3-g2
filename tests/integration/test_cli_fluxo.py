"""``medassist fluxo`` de ponta a ponta na CLI, com ``FakeLLM`` (spec 04, critério S2)."""

import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from medassist.assistant.tools.prontuario import RepositorioMemoria
from medassist.cli import app
from medassist.data_pipeline.base import criar_base
from medassist.safety.audit import AuditLogger

RAIZ = Path(__file__).parents[2]
FIXTURES = RAIZ / "tests" / "fixtures"
PROTOCOLOS = RAIZ / "data" / "protocolos"
PROCESSADOS = RAIZ / "data" / "processed"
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
            "--protocolos",
            str(PROTOCOLOS),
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


@pytest.fixture
def base_parte_b(tmp_path, monkeypatch):
    """Pasta de trabalho com ``data/hospital.db`` criado dos dados da parte B (a base é gerada e
    fica fora do git) e ``data/protocolos`` do repositório; o fluxo roda sem opções de dados."""
    monkeypatch.setenv("MEDASSIST_LLM", "fake")
    memoria = RepositorioMemoria.de_json(
        PROCESSADOS / "pacientes.json", PROCESSADOS / "exames.json"
    )
    (tmp_path / "data").mkdir()
    criar_base(
        tmp_path / "data" / "hospital.db", list(memoria.pacientes.values()), memoria.lista_exames
    )
    shutil.copytree(PROTOCOLOS, tmp_path / "data" / "protocolos")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _rodar_padrao(*args):
    resultado = runner.invoke(app, ["fluxo", *args])
    trace = re.search(r"trace_id (\w{32})", resultado.output)
    eventos = AuditLogger(Path("logs/audit.jsonl")).eventos(trace.group(1)) if trace else []
    return resultado, eventos


def test_padrao_le_hospital_db_e_busca_bm25(base_parte_b):
    """Sem opções, o fluxo lê data/hospital.db (RepositorioSQLite) e indexa data/protocolos/."""
    resultado, eventos = _rodar_padrao(
        "PAC-0001", "--decisao", "rejeitado", "--revisor", "Dra. Demo"
    )

    assert resultado.exit_code == 0, resultado.output
    (carga,) = [e for e in eventos if e.node == "paciente_recebido.carregar_paciente"]
    assert [s.ref for s in carga.sources][0] == "PAC-0001"
    (busca,) = [e for e in eventos if e.node == "paciente_recebido.buscar_protocolos"]
    refs = [s.ref for s in busca.sources]
    assert refs and all(r.startswith("dor-toracica#") for r in refs)


def test_base_e_json_dao_o_mesmo_fluxo(base_parte_b):
    """Mesmo paciente pela base e pelos JSON da parte B: mesmas decisões e fontes por nó."""
    args = ["PAC-0001", "--decisao", "aprovado", "--revisor", "Dra. Demo", "--agora"]
    args.append("2026-12-01T15:00-03:00")
    _, pela_base = _rodar_padrao(*args)
    json_ = ["--pacientes", str(PROCESSADOS / "pacientes.json")]
    json_ += ["--exames", str(PROCESSADOS / "exames.json")]
    _, pelo_json = _rodar_padrao(*args, *json_)

    def resumo(eventos):
        return [(e.node, e.decision, [s.ref for s in e.sources]) for e in eventos]

    assert pela_base and resumo(pela_base) == resumo(pelo_json)


def test_base_inexistente_explica_como_criar(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDASSIST_LLM", "fake")
    resultado = runner.invoke(
        app,
        ["fluxo", "PAC-0001", "--base", str(tmp_path / "nada.db"), "--protocolos", str(PROTOCOLOS)],
    )
    assert resultado.exit_code == 2
    assert "medassist dados base" in resultado.output


def test_pacientes_sem_exames_e_recusado(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDASSIST_LLM", "fake")
    resultado = runner.invoke(
        app, ["fluxo", "PAC-0001", "--pacientes", str(FIXTURES / "pacientes.json")]
    )
    assert resultado.exit_code == 2
    assert "juntos" in resultado.output


def test_pasta_de_protocolos_inexistente(base_parte_b, tmp_path):
    resultado = runner.invoke(
        app, ["fluxo", "PAC-0001", "--decisao", "rejeitado", "--protocolos", str(tmp_path / "nada")]
    )
    assert resultado.exit_code == 2
    assert "pasta não encontrada" in resultado.output


def test_agora_fixa_o_relogio_dos_alertas(rodar):
    """Com --agora, o atraso dos pendentes é contado a partir dele, não do relógio da máquina."""
    resultado, _ = rodar(
        "PAC-0001",
        "--decisao",
        "rejeitado",
        "--revisor",
        "Dra. Demo",
        "--agora",
        "2026-12-01T15:00-03:00",
    )
    assert resultado.exit_code == 0, resultado.output
    atrasos = [float(h) for h in re.findall(r"pendente há ([\d.]+) h", resultado.output)]
    assert atrasos and max(atrasos) < 24


def test_agora_sem_fuso_e_recusado(rodar):
    resultado, _ = rodar("PAC-0001", "--decisao", "rejeitado", "--agora", "2026-12-01T15:00")
    assert resultado.exit_code == 2
    assert "fuso" in resultado.output


@pytest.mark.llm_real
def test_fluxo_com_modelo_real_no_ollama(rodar, monkeypatch):
    """Roda com ``pytest -m llm_real``: precisa do Ollama com o modelo ajustado (parte C)."""
    pytest.importorskip("langchain_ollama")
    monkeypatch.setenv("MEDASSIST_LLM", "ollama")
    resultado, eventos = rodar("PAC-0001", "--decisao", "rejeitado", "--revisor", "Dra. Demo")

    assert resultado.exit_code == 0, resultado.output
    (gerar,) = [e for e in eventos if e.node == "assistente.gerar"]
    assert gerar.model_version.startswith("ollama:")


def test_grafo_triagem_na_cli(rodar):
    resultado, eventos = rodar(
        "PAC-0001", "--grafo", "triagem", "--decisao", "aprovado", "--revisor", "Enf. Demo"
    )

    assert resultado.exit_code == 0, resultado.output
    assert "[news2] NEWS2 12 (alto)" in resultado.output
    assert "Passagem SBAR aprovado por Enf. Demo" in resultado.output
    nos = [e.node for e in eventos if e.node.startswith("triagem.")]
    assert nos[2] == "triagem.calcular_news2" and nos[-1] == "triagem.emitir_alertas"


def test_grafo_desconhecido_e_recusado(rodar):
    resultado, _ = rodar("PAC-0001", "--grafo", "alta")
    assert resultado.exit_code == 2
