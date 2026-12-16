"""Busca nos protocolos do hospital com fonte (R6, R10). Spec 03, ``assistant/rag.py``; ADR 0004.

BM25 próprio, léxico e em memória: sem modelo de embeddings, sem dependência nova, mesmo resultado
em qualquer máquina. Cada seção de protocolo (``sepse#2.1``) é um documento; quem lê os arquivos é
``data_pipeline.protocolos.ler_protocolos`` (parte B), então o formato é interpretado num lugar só.

Como o BM25 pontua uma seção ``d`` para uma consulta ``q``::

    score(q, d) = Σ  idf(t) · tf(t,d)·(k1+1) / (tf(t,d) + k1·(1 − b + b·|d|/média|d|))
                 t∈q

- ``idf`` alto = termo raro no conjunto (``troponina``) pesa mais que termo comum (``paciente``);
- ``tf`` com saturação (``k1``): repetir o termo ajuda, mas cada repetição vale menos;
- ``b`` normaliza pelo tamanho: seção longa não ganha só por ter mais palavras.

Uma seção só é devolvida se for **relevante**: casa 2+ termos da pergunta, ou 1 termo que é o nome
do protocolo ("sepse", "asma"), e tem score acima de um piso. Medido nas 192 perguntas de FAQ dos
protocolos: a seção certa casa 2+ termos em 191; a exceção é "Quando suspeitar de anafilaxia?". Já
perguntas fora do domínio casam no máximo 1 palavra genérica ("tempo", "time") e com score igual ao
de perguntas clínicas, por isso o score sozinho não separa os dois casos.

Sem seção relevante, nada é devolvido: a resposta sai "sem evidência" e, sem paciente e sem termo
clínico, a pergunta é recusada como fora do escopo (``safety.guardrails.verificar_escopo``).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from medassist.data_pipeline.protocolos import SecaoProtocolo, ler_protocolos
from medassist.domain import Source
from medassist.safety.guardrails import normalizar

PASTA_PADRAO = Path("data/protocolos")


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


# ---------------------------------------------------------------- texto → termos

# Palavras que aparecem em quase toda pergunta e não ajudam a escolher a seção.
_STOPWORDS = frozenset(
    """a o as os um uma uns umas de do da dos das no na nos nas em ao aos a as por para pelo pela
    pelos pelas com sem e ou que se nao sim mais menos muito pouco ja ainda como qual quais quando
    onde quanto quem porque sobre entre ate apos antes depois deve devem devo pode podem posso ser
    sao esta estao estar tem ter ha foi isso este esta esse essa ele ela eles elas seu sua seus suas
    meu minha me lhe voce o que dele dela todo toda todos todas cada outro outra
    paciente pacientes protocolo protocolos hospital""".split()
)

# Plural e flexões comuns do português, aplicados antes do corte (infecções → infeccao).
_SUFIXOS = (("oes", "ao"), ("aes", "ao"), ("ais", "al"), ("eis", "el"), ("res", "r"), ("ns", "m"))
_TAMANHO_RADICAL = 6


def radical(palavra: str) -> str:
    """Radical simples: tira o plural e corta em 6 letras (critérios/critério → criter).

    O corte é um "stemmer" grosseiro, mas bom o bastante para o português clínico: junta
    singular/plural e flexões verbais (suspeitar/suspeita → suspei) sem dependência externa.
    """
    for sufixo, troca in _SUFIXOS:
        if palavra.endswith(sufixo) and len(palavra) > len(sufixo) + 2:
            palavra = palavra[: -len(sufixo)] + troca
            break
    else:
        if palavra.endswith("s") and len(palavra) > 3:
            palavra = palavra[:-1]
    return palavra[:_TAMANHO_RADICAL]


def termos(texto: str) -> list[str]:
    """Texto → lista de radicais (minúsculas, sem acento, sem stopwords)."""
    palavras = re.findall(r"[a-z0-9]+", normalizar(texto))
    return [radical(p) for p in palavras if p not in _STOPWORDS and len(p) > 1 and not p.isdigit()]


# ---------------------------------------------------------------- BM25


@dataclass(frozen=True)
class Resultado:
    """Uma seção pontuada, com os termos que casaram (para explicar a escolha no relatório)."""

    secao: SecaoProtocolo
    score: float
    termos: tuple[str, ...]
    nomeia: bool  # algum termo casado é o nome do protocolo ("sepse", "asma")

    @property
    def relevante(self) -> bool:
        """2+ termos em comum, ou 1 termo que nomeia o protocolo (o piso de score é do buscador)."""
        return len(self.termos) >= 2 or self.nomeia

    def fonte(self) -> Source:
        return Source(tipo="protocolo", ref=self.secao.ref, trecho=self.secao.trecho())


class BuscadorBM25:
    """Índice BM25 em memória sobre as seções dos protocolos."""

    def __init__(
        self,
        secoes: list[SecaoProtocolo],
        *,
        limiar: float = 2.0,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if not secoes:
            raise ValueError("nenhuma seção para indexar")
        self.secoes = secoes
        self.limiar, self.k1, self.b = limiar, k1, b
        # O nome do protocolo e o título entram no documento: "sepse" casa com toda seção de sepse.
        docs = [termos(f"{s.nome} {s.titulo} {s.texto}") for s in secoes]
        self._nome = [set(termos(f"{s.nome} {s.protocolo.replace('-', ' ')}")) for s in secoes]
        self._tf = [Counter(d) for d in docs]
        self._tamanho = [len(d) for d in docs]
        self._media = sum(self._tamanho) / len(docs)
        df = Counter(t for d in self._tf for t in d)
        n = len(docs)
        # idf do Lucene: sempre positivo, mesmo para termo presente em mais da metade das seções.
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def pontuar(self, consulta: str) -> list[Resultado]:
        """Todas as seções com score > 0, da maior para a menor (empate: ordem dos arquivos)."""
        # Ordenado: a soma dos scores sai na mesma ordem em qualquer execução (o hash de str muda a
        # cada processo, e a soma de floats depende da ordem) → ranking 100% reprodutível.
        q = sorted(set(termos(consulta)))
        resultados = []
        for i, tf in enumerate(self._tf):
            comuns = [t for t in q if t in tf]
            if not comuns:
                continue
            norm = self.k1 * (1 - self.b + self.b * self._tamanho[i] / self._media)
            score = sum(self._idf[t] * tf[t] * (self.k1 + 1) / (tf[t] + norm) for t in comuns)
            nomeia = any(t in self._nome[i] for t in comuns)
            resultados.append((-score, i, Resultado(self.secoes[i], score, tuple(comuns), nomeia)))
        return [r for _, _, r in sorted(resultados, key=lambda x: (x[0], x[1]))]

    def buscar(self, consulta: str, k: int = 4) -> list[Source]:
        """As ``k`` seções mais bem pontuadas entre as relevantes, como ``Source``."""
        achados = self.pontuar(consulta)
        return [r.fonte() for r in achados if r.relevante and r.score >= self.limiar][:k]


def indexar_protocolos(pasta: Path | str = PASTA_PADRAO, **parametros: float) -> BuscadorBM25:
    """Lê ``pasta/*.md`` (formato da spec 01) e devolve o buscador pronto."""
    return BuscadorBM25(ler_protocolos(Path(pasta)), **parametros)
