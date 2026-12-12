"""Leitura dos protocolos em Markdown (spec 01). Fonte do RAG (parte D) e do dataset SFT.

Formato: ``# Título``, seções ``## N. Título`` e ``### N.M Título``; o ``ref`` de uma seção é
``<arquivo>#<número>`` (``sepse#2.1``). Comentários ``<!-- faq: pergunta => resposta -->`` dentro
da seção viram exemplos SFT e ficam fora do ``trecho`` que o RAG indexa.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_TITULO = re.compile(r"^#\s+(?:Protocolo de\s+)?(.+?)\s*$")
_SECAO = re.compile(r"^(#{2,3})\s+(\d+(?:\.\d+)?)\.?\s+(.+?)\s*$")
_FAQ = re.compile(r"<!--\s*faq:\s*(.+?)\s*=>\s*(.+?)\s*-->", re.DOTALL)
_COMENTARIO = re.compile(r"<!--.*?-->", re.DOTALL)
_METADADOS = re.compile(r"^Código:\s")


@dataclass(frozen=True)
class SecaoProtocolo:
    """Uma seção de protocolo com texto próprio (o pedaço que o RAG indexa)."""

    protocolo: str
    nome: str
    numero: str
    titulo: str
    texto: str
    faq: tuple[tuple[str, str], ...] = field(default=())

    @property
    def ref(self) -> str:
        return f"{self.protocolo}#{self.numero}"

    def trecho(self) -> str:
        """Texto do ``Source``: título da seção e conteúdo, sem os comentários de FAQ."""
        return f"{self.titulo}: {self.texto}"


def _fechar(
    secoes: list[SecaoProtocolo],
    protocolo: str,
    nome: str,
    atual: tuple[str, str] | None,
    linhas: list[str],
) -> None:
    if atual is None:
        return
    bruto = "\n".join(linhas)
    faq = tuple((p.strip(), r.strip()) for p, r in _FAQ.findall(bruto))
    texto = " ".join(_COMENTARIO.sub(" ", bruto).split())
    if texto:
        secoes.append(SecaoProtocolo(protocolo, nome, atual[0], atual[1], texto, faq))
    elif faq:
        raise ValueError(f"{protocolo}#{atual[0]}: FAQ em seção sem texto")


def ler_protocolo(caminho: Path) -> list[SecaoProtocolo]:
    """Seções com texto de um protocolo, na ordem do arquivo."""
    protocolo = caminho.stem
    nome = protocolo
    secoes: list[SecaoProtocolo] = []
    atual: tuple[str, str] | None = None
    linhas: list[str] = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if m := _SECAO.match(linha):
            _fechar(secoes, protocolo, nome, atual, linhas)
            atual, linhas = (m.group(2), m.group(3)), []
        elif atual is None and (m := _TITULO.match(linha)):
            nome = m.group(1)
        elif atual is not None:
            linhas.append(linha)
        elif linha.strip() and not _METADADOS.match(linha):
            raise ValueError(f"{caminho.name}: texto antes da primeira seção: {linha[:40]!r}")
    _fechar(secoes, protocolo, nome, atual, linhas)
    if not secoes:
        raise ValueError(f"{caminho.name}: protocolo sem seções")
    return secoes


def ler_protocolos(pasta: Path) -> list[SecaoProtocolo]:
    """Todas as seções de ``pasta/*.md``, em ordem de arquivo; ``ref`` repetido é erro."""
    secoes = [s for arq in sorted(pasta.glob("*.md")) for s in ler_protocolo(arq)]
    vistos: set[str] = set()
    for s in secoes:
        if s.ref in vistos:
            raise ValueError(f"ref repetido: {s.ref}")
        vistos.add(s.ref)
    return secoes
