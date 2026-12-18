"""Consultas ao prontuário como fontes e tools LangChain (spec 03).

A fixture ``repo`` é parametrizada: cada teste de comportamento roda no ``RepositorioMemoria``
e no ``RepositorioSQLite`` (base criada com ``criar_base`` da parte B), garantindo que os dois
devolvem a mesma coisa.
"""

import sqlite3
from pathlib import Path

import pytest

from medassist.assistant.tools.prontuario import (
    RepositorioMemoria,
    RepositorioSQLite,
    contexto_paciente,
    ferramentas_langchain,
)
from medassist.data_pipeline.base import criar_base, ler_base
from medassist.domain import Exam, Patient

DADOS_REAIS = Path(__file__).parents[2] / "data" / "processed"


@pytest.fixture
def base(tmp_path, pacientes, exames) -> Path:
    caminho = tmp_path / "hospital.db"
    criar_base(caminho, list(pacientes.values()), exames)
    return caminho


@pytest.fixture(params=["memoria", "sqlite"])
def repo(request, pacientes, exames):
    if request.param == "memoria":
        return RepositorioMemoria.de_objetos(pacientes.values(), exames)
    return RepositorioSQLite(request.getfixturevalue("base"))


def test_repositorio_filtra_por_paciente_e_status(repo):
    assert [e.id for e in repo.exames("PAC-0001")] == ["EXA-00001", "EXA-00002", "EXA-00003"]
    assert [e.id for e in repo.exames("PAC-0001", "critico")] == ["EXA-00003"]
    assert repo.paciente("PAC-9999") is None


def test_contexto_do_paciente_vira_fontes_com_ref_exato(repo):
    fontes = contexto_paciente(repo, "PAC-0001")

    assert [(s.tipo, s.ref) for s in fontes] == [
        ("prontuario", "PAC-0001"),
        ("exame", "EXA-00001"),
        ("exame", "EXA-00002"),
        ("exame", "EXA-00003"),
    ]
    prontuario = fontes[0].trecho
    assert "alergias: dipirona" in prontuario
    assert "PA 88/52 mmHg" in prontuario and "T 38,9 °C" in prontuario
    assert fontes[1].trecho.startswith("lactato: PENDENTE")
    assert "CRÍTICO 3,4 mg/dL" in fontes[3].trecho


def test_paciente_sem_sinais_vitais(repo):
    (fonte,) = contexto_paciente(repo, "PAC-0003")
    assert "sinais vitais: não aferidos" in fonte.trecho


def test_paciente_inexistente_nao_tem_contexto(repo):
    assert contexto_paciente(repo, "PAC-9999") == []


def test_tools_langchain(repo):
    tools = {t.name: t for t in ferramentas_langchain(repo)}
    assert set(tools) == {"consultar_prontuario", "listar_exames"}

    assert tools["consultar_prontuario"].invoke({"patient_id": "PAC-0002"}).startswith("[PAC-0002]")
    pendentes = tools["listar_exames"].invoke({"patient_id": "PAC-0001", "status": "pendente"})
    assert pendentes.splitlines()[0].startswith("[EXA-00001] lactato")
    assert "não encontrado" in tools["consultar_prontuario"].invoke({"patient_id": "PAC-9999"})


def test_repositorios_devolvem_os_mesmos_objetos(pacientes, exames, base):
    memoria = RepositorioMemoria.de_objetos(pacientes.values(), exames)
    sqlite = RepositorioSQLite(base)
    for pid in pacientes:
        assert sqlite.paciente(pid) == memoria.paciente(pid)
        assert sqlite.exames(pid) == memoria.exames(pid)


# ---------------------------------------------------------------- específicos do SQLite


def test_sqlite_base_inexistente_explica_como_criar(tmp_path):
    with pytest.raises(FileNotFoundError, match="medassist dados base"):
        RepositorioSQLite(tmp_path / "nao-existe.db")


@pytest.mark.parametrize(
    "malicioso",
    ["PAC-0001' OR '1'='1", "PAC-0001'; DROP TABLE exames; --", "%", "' OR 1=1 --"],
)
def test_sqlite_parametrizado_nao_sofre_injecao(base, malicioso):
    repo = RepositorioSQLite(base)
    assert repo.paciente(malicioso) is None
    assert repo.exames(malicioso) == []
    assert repo.exames(malicioso, "critico") == []
    assert [e.id for e in repo.exames("PAC-0001")] == ["EXA-00001", "EXA-00002", "EXA-00003"]


def test_sqlite_abre_so_para_leitura(base):
    repo = RepositorioSQLite(base)
    with repo._conexao() as con, pytest.raises(sqlite3.OperationalError, match="readonly"):
        con.execute("DELETE FROM exames")


def test_sqlite_igual_a_ler_base_nos_dados_da_parte_b(tmp_path):
    """Nos 50 pacientes sintéticos: cada consulta devolve o mesmo que o leitor da parte B."""
    if not (DADOS_REAIS / "pacientes.json").exists():
        pytest.skip("data/processed/ não gerado")
    memoria = RepositorioMemoria.de_json(
        DADOS_REAIS / "pacientes.json", DADOS_REAIS / "exames.json"
    )
    caminho = tmp_path / "hospital.db"
    criar_base(caminho, list(memoria.pacientes.values()), memoria.lista_exames)
    pacientes, exames = ler_base(caminho)
    repo = RepositorioSQLite(caminho)

    assert len(pacientes) >= 50
    for p in pacientes:
        assert repo.paciente(p.id) == p
        assert repo.exames(p.id) == [e for e in exames if e.patient_id == p.id]
        for status in ("pendente", "resultado", "critico"):
            esperado = [e for e in exames if e.patient_id == p.id and e.status == status]
            assert repo.exames(p.id, status) == esperado
    assert isinstance(pacientes[0], Patient) and isinstance(exames[0], Exam)
