"""Prompts versionados em arquivo (``<nome>_v<N>.md``). Spec 03, ``assistant/prompts/``.

Mudar um prompt = criar ``<nome>_v<N+1>.md``; o antigo fica, para comparar resultados. A versão
usada (``sistema@v1``) vai para o ``AuditEvent.model_version``, então todo log diz com qual prompt
a resposta foi gerada.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib.resources import files

_ARQUIVO = re.compile(r"^(?P<nome>[a-z_]+)_v(?P<versao>\d+)\.md$")


@dataclass(frozen=True)
class Prompt:
    nome: str
    numero: int
    texto: str

    @property
    def versao(self) -> str:
        return f"{self.nome}@v{self.numero}"


def _disponiveis() -> dict[str, dict[int, str]]:
    achados: dict[str, dict[int, str]] = {}
    for arquivo in files(__package__).iterdir():
        if m := _ARQUIVO.match(arquivo.name):
            achados.setdefault(m["nome"], {})[int(m["versao"])] = arquivo.name
    return achados


def carregar_prompt(nome: str, versao: int | None = None) -> Prompt:
    """Carrega ``<nome>_v<versao>.md``; sem ``versao``, a mais recente."""
    versoes = _disponiveis().get(nome)
    if not versoes:
        raise ValueError(f"prompt inexistente: {nome!r}")
    numero = max(versoes) if versao is None else versao
    if numero not in versoes:
        raise ValueError(f"versão inexistente: {nome}@v{numero}")
    texto = files(__package__).joinpath(versoes[numero]).read_text(encoding="utf-8").strip()
    return Prompt(nome=nome, numero=numero, texto=texto)
