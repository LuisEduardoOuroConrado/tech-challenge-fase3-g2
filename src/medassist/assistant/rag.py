"""Busca nos protocolos do hospital com fonte (R6, R10). Spec 03, ``assistant/rag.py``.

Situação (S1): só a interface ``BuscadorProtocolos`` e um buscador de lista fixa. O BM25 próprio
(ADR 0004) entra na S2, quando os protocolos em Markdown da parte B existirem.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from medassist.domain import Source


class BuscadorProtocolos(Protocol):
    def buscar(self, consulta: str, k: int = 4) -> list[Source]:
        """Seções de protocolo mais relevantes (``tipo="protocolo"``, ``ref="sepse#3.2"``).

        Nada relevante → lista vazia (a resposta sai como "sem evidência").
        """
        ...


@dataclass
class BuscadorFixo:
    """Devolve sempre as mesmas fontes. Para testes e para rodar sem protocolos indexados."""

    fontes: list[Source] = field(default_factory=list)

    def buscar(self, consulta: str, k: int = 4) -> list[Source]:
        return self.fontes[:k]
