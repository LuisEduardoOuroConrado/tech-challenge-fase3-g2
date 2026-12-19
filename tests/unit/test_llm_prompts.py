"""Criação do LLM, FakeLLM e prompts versionados (spec 03, critérios S1)."""

import pytest
from langchain_core.messages import HumanMessage

from medassist.assistant.llm import ConfigLLM, FakeLLM, criar_llm
from medassist.assistant.prompts import carregar_prompt


def test_padrao_e_o_fake(monkeypatch):
    monkeypatch.delenv("MEDASSIST_LLM", raising=False)
    llm, versao = criar_llm()
    assert isinstance(llm, FakeLLM)
    assert versao == "fake:FakeLLM"


def test_ollama_pelo_ambiente_sem_conectar(monkeypatch):
    pytest.importorskip("langchain_ollama")
    monkeypatch.setenv("MEDASSIST_LLM", "Ollama")
    monkeypatch.setenv("MEDASSIST_MODEL", "medassist-ft")
    llm, versao = criar_llm()  # criar não abre conexão; só invocar abriria
    assert type(llm).__name__ == "ChatOllama"
    assert versao == "ollama:medassist-ft"


def test_provedor_invalido():
    with pytest.raises(ValueError, match="MEDASSIST_LLM"):
        criar_llm(ConfigLLM(provedor="gpt"))


def test_fake_responde_por_chave_e_registra_chamadas():
    llm = FakeLLM(respostas={"sepse": "Siga o protocolo [sepse#2.1]."}, padrao="outra")
    assert (
        llm.invoke([HumanMessage("critérios de sepse?")]).content == "Siga o protocolo [sepse#2.1]."
    )
    assert llm.invoke([HumanMessage("asma?")]).content == "outra"
    assert llm.chamadas == ["critérios de sepse?", "asma?"]


def test_fake_sem_padrao_cita_o_contexto():
    mensagem = "Pergunta?\n\nCONTEXTO:\n[PAC-0001] 67 anos\n[EXA-00003] creatinina\n[sepse#2.1] x"
    texto = FakeLLM().invoke([HumanMessage(mensagem)]).content
    assert "[PAC-0001]" in texto and "[EXA-00003]" in texto
    assert "[sepse#2.1]" not in texto  # só as duas primeiras


def test_prompt_mais_recente_e_versao():
    prompt = carregar_prompt("sistema")
    assert prompt.versao == "sistema@v1"
    assert "nunca prescreve" in prompt.texto
    assert carregar_prompt("conduta", 1).versao == "conduta@v1"


@pytest.mark.parametrize(("nome", "versao"), [("inexistente", None), ("sistema", 99)])
def test_prompt_inexistente(nome, versao):
    with pytest.raises(ValueError):
        carregar_prompt(nome, versao)


@pytest.mark.llm_real
def test_ollama_de_verdade_responde():
    """Só com ``pytest -m llm_real`` e o Ollama rodando com MEDASSIST_MODEL."""
    config = ConfigLLM.do_ambiente()
    assert config.provedor == "ollama", "Defina MEDASSIST_LLM=ollama para testar o modelo real"
    llm, versao = criar_llm(config)
    assert versao.startswith("ollama:")
    assert llm.invoke([HumanMessage("Responda apenas: ok")]).content.strip()
