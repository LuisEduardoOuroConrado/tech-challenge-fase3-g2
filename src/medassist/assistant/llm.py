"""Criação do chat model (R4). Spec 03, ``assistant/llm.py``.

- ``MEDASSIST_LLM=fake`` (padrão): ``FakeLLM`` determinístico — testes, CI e uso sem modelo.
- ``MEDASSIST_LLM=ollama``: ``ChatOllama`` com o modelo ajustado (``MEDASSIST_MODEL``) no Ollama.

Os dois são ``BaseChatModel`` do LangChain: o resto do código não sabe qual está usando.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

PROVEDORES = ("fake", "ollama")


@dataclass(frozen=True)
class ConfigLLM:
    provedor: str = "fake"
    modelo: str = "medassist-ft"
    base_url: str = "http://localhost:11434"
    temperatura: float = 0.0  # 0 = respostas o mais reprodutíveis possível

    @classmethod
    def do_ambiente(cls) -> ConfigLLM:
        """Lê ``MEDASSIST_LLM``, ``MEDASSIST_MODEL`` e ``OLLAMA_BASE_URL`` (``.env.example``)."""
        padrao = cls()
        return cls(
            provedor=os.getenv("MEDASSIST_LLM", padrao.provedor).strip().lower(),
            modelo=os.getenv("MEDASSIST_MODEL", padrao.modelo),
            base_url=os.getenv("OLLAMA_BASE_URL", padrao.base_url),
        )


def criar_llm(config: ConfigLLM | None = None) -> tuple[BaseChatModel, str]:
    """Devolve o chat model e a ``model_version`` que vai para o audit log."""
    config = config or ConfigLLM.do_ambiente()
    if config.provedor == "fake":
        return FakeLLM(), "fake:FakeLLM"
    if config.provedor == "ollama":
        # Import aqui dentro: o langchain-ollama é opcional (extra .[ollama]) e o CI não o precisa.
        from langchain_ollama import ChatOllama

        llm = ChatOllama(
            model=config.modelo, base_url=config.base_url, temperature=config.temperatura
        )
        return llm, f"ollama:{config.modelo}"
    raise ValueError(f"MEDASSIST_LLM inválido: {config.provedor!r} (use um de {PROVEDORES})")


# Linhas do contexto no formato "[ref] trecho", montadas por assistant.chain.
_LINHA_CONTEXTO = re.compile(r"^\[([^\]]+)\]", re.MULTILINE)


class FakeLLM(BaseChatModel):
    """Chat model determinístico, sem rede, para testes.

    - ``respostas``: se a chave (trecho de texto) aparece na última mensagem, devolve o valor.
    - ``padrao``: resposta fixa quando nenhuma chave casa.
    - Sem ``padrao``: cita as duas primeiras fontes do contexto, como um modelo obediente faria.

    ``chamadas`` guarda a última mensagem de cada chamada, para o teste conferir se a LLM foi usada.
    """

    respostas: dict[str, str] = Field(default_factory=dict)
    padrao: str | None = None
    chamadas: list[str] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "medassist-fake"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        ultima = messages[-1].text if messages else ""
        self.chamadas.append(ultima)
        texto = self._responder(ultima)
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=texto))])

    def _responder(self, mensagem: str) -> str:
        for chave, resposta in self.respostas.items():
            if chave in mensagem:
                return resposta
        if self.padrao is not None:
            return self.padrao
        refs = _LINHA_CONTEXTO.findall(mensagem)[:2]
        if not refs:
            return "Não encontrei informação suficiente no contexto para responder."
        citacoes = " ".join(f"[{ref}]" for ref in refs)
        return f"Resposta simulada pelo FakeLLM com base em {citacoes}."
