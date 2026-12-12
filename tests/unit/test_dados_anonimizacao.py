"""Spec 01 · prontuários falsos, anonimização e base SQLite."""

import re
from collections import Counter
from dataclasses import replace
from datetime import date

import pytest

from medassist.data_pipeline.anonymize import anonimizar, anonimizar_texto, verificar_residuos
from medassist.data_pipeline.base import criar_base, ler_base
from medassist.data_pipeline.prontuarios import CENARIOS, cpf_valido, gerar_prontuarios_brutos


@pytest.fixture(scope="module")
def brutos():
    return gerar_prontuarios_brutos(50, seed=42)


@pytest.fixture(scope="module")
def anonimizados(brutos):
    return anonimizar(brutos)


def test_geracao_e_deterministica(brutos):
    assert gerar_prontuarios_brutos(50, seed=42) == brutos
    assert gerar_prontuarios_brutos(50, seed=7) != brutos


def test_dados_pessoais_sao_falsos_de_proposito(brutos):
    for b in brutos:
        assert not cpf_valido(b.cpf), b.cpf
        assert b.telefone.startswith("(00) ")
        assert b.email.endswith("@exemplo.invalid")
        assert b.endereco.endswith("Cidade Fictícia")


def test_cpf_valido_reconhece_cpf_correto():
    assert cpf_valido("529.982.247-25")  # exemplo clássico de documentação
    assert not cpf_valido("111.111.111-11")


def test_todos_os_cenarios_aparecem(brutos):
    assert {b.cenario for b in brutos} == {c.protocolo for c in CENARIOS}


def test_saida_no_contrato_e_sem_dado_pessoal(brutos, anonimizados):
    pacientes, exames, rel = anonimizados
    assert [p.id for p in pacientes] == [f"PAC-{i:04d}" for i in range(1, 51)]
    assert len({e.id for e in exames}) == len(exames)
    assert {e.patient_id for e in exames} <= {p.id for p in pacientes}
    texto = "\n".join(p.model_dump_json() for p in pacientes)
    for b in brutos:
        assert b.nome not in texto and b.cpf not in texto and b.telefone not in texto
    assert rel.substituicoes["<CPF>"] == 50 and rel.substituicoes["<TELEFONE>"] == 50
    assert all("<NOME>" in a["anotacao"] for a in rel.anotacoes)


def test_idade_vem_da_data_de_nascimento(brutos, anonimizados):
    pacientes, _, rel = anonimizados
    por_id = {p.id: p for p in pacientes}
    for b in brutos:
        p = por_id[rel.pseudonimos[b.atendimento]]
        nasc, adm = date.fromisoformat(b.data_nascimento), date.fromisoformat(b.admissao[:10])
        esperado = adm.year - nasc.year - ((adm.month, adm.day) < (nasc.month, nasc.day))
        assert p.idade == esperado
        cenario = next(c for c in CENARIOS if c.protocolo == b.cenario)
        assert cenario.idade[0] <= p.idade <= cenario.idade[1]


def test_texto_livre_perde_nome_cpf_e_telefone(brutos):
    b = brutos[0]
    texto = f"Paciente {b.nome}, CPF {b.cpf}, ligar para {b.telefone} ou 11 98765-4321."
    saida = anonimizar_texto(texto, b, Counter())
    assert saida == "Paciente <NOME>, CPF <CPF>, ligar para <TELEFONE> ou <TELEFONE>."


def test_residuo_de_dado_pessoal_e_erro(brutos, anonimizados):
    pacientes, exames, rel = anonimizados
    vazado = replace(brutos[0])
    primeiro = pacientes[0].model_copy(update={"queixa_principal": f"chamar {vazado.contato_nome}"})
    with pytest.raises(ValueError, match="dado pessoal"):
        verificar_residuos(brutos, [primeiro, *pacientes[1:]], exames, rel.anotacoes)


def test_texto_clinico_nao_vira_marcador(anonimizados):
    pacientes, _, _ = anonimizados
    for p in pacientes:
        assert not re.search(r"<[A-Z]+>", p.queixa_principal or ""), p.queixa_principal


def test_base_sqlite_ida_e_volta(tmp_path, anonimizados):
    pacientes, exames, _ = anonimizados
    caminho = tmp_path / "hospital.db"
    criar_base(caminho, pacientes, exames)
    lidos_p, lidos_e = ler_base(caminho)
    assert lidos_p == pacientes
    assert lidos_e == exames
    criar_base(caminho, pacientes[:2], [])  # recria do zero
    assert len(ler_base(caminho)[0]) == 2


def test_base_inexistente_explica_como_criar(tmp_path):
    with pytest.raises(FileNotFoundError, match="medassist dados base"):
        ler_base(tmp_path / "nao-existe.db")
