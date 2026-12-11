"""Consultas ao prontuário como fontes e tools LangChain (spec 03)."""

import pytest

from medassist.assistant.tools.prontuario import (
    RepositorioMemoria,
    contexto_paciente,
    ferramentas_langchain,
)


@pytest.fixture
def repo(pacientes, exames):
    return RepositorioMemoria.de_objetos(pacientes.values(), exames)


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
