"""Entrada SFT e máscaras de loss, sem dependência de modelo/GPU (spec 02)."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from medassist.domain import SFTExample


class TokenizerChat(Protocol):
    """Superfície mínima usada dos tokenizers Hugging Face."""

    def apply_chat_template(
        self, conversation: list[dict[str, str]], *, tokenize: bool, add_generation_prompt: bool
    ) -> list[int]: ...


def _normalizar(texto: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", texto).casefold().split())


def carregar_splits(caminhos: list[Path]) -> dict[str, list[SFTExample]]:
    """Valida JSONL e preserva splits; rejeita perguntas repetidas, inclusive no mesmo split."""
    if not caminhos:
        raise ValueError("informe ao menos um arquivo JSONL")
    splits: dict[str, list[SFTExample]] = {"train": [], "val": [], "test": []}
    vistos: dict[tuple[str, str], tuple[str, Path, int]] = {}
    for caminho in caminhos:
        quantidade = 0
        for numero, linha in enumerate(caminho.read_text(encoding="utf-8").splitlines(), 1):
            if not linha.strip():
                continue
            try:
                exemplo = SFTExample.model_validate_json(linha)
            except ValidationError:
                raise ValueError(f"{caminho}:{numero}: SFTExample inválido") from None
            chave = (_normalizar(exemplo.instruction), _normalizar(exemplo.input))
            if chave in vistos:
                split, anterior, n = vistos[chave]
                raise ValueError(
                    f"{caminho}:{numero}: pergunta repetida ({exemplo.split}); "
                    f"já presente em {anterior}:{n} ({split})"
                )
            vistos[chave] = (exemplo.split, caminho, numero)
            splits[exemplo.split].append(exemplo)
            quantidade += 1
        if quantidade == 0:
            raise ValueError(f"{caminho}: arquivo sem exemplos SFT")
    return splits


def mensagens_sft(exemplo: SFTExample, sistema: str) -> list[dict[str, str]]:
    """Monta chat nativo sem corrigir gabarito nem colocar a resposta no contexto."""
    if not sistema.strip():
        raise ValueError("prompt de sistema vazio")
    pergunta = exemplo.instruction
    if exemplo.input:
        pergunta += "\n\nCONTEXTO:\n" + exemplo.input
    return [
        {"role": "system", "content": sistema},
        {"role": "user", "content": pergunta},
        {"role": "assistant", "content": exemplo.output},
    ]


def tokenizar_sft(
    exemplo: SFTExample,
    sistema: str,
    tokenizer: TokenizerChat,
    *,
    max_length: int,
) -> dict[str, list[int]]:
    """Mascara prompt e mantém resposta/fim de turno; recusa truncamento silencioso.

    O collator do notebook mascara também o padding com -100. A checagem do
    prefixo impede treinar com uma fronteira de resposta errada em outro template.
    """
    if max_length <= 0:
        raise ValueError("max_length precisa ser positivo")
    mensagens = mensagens_sft(exemplo, sistema)
    prefixo = tokenizer.apply_chat_template(
        mensagens[:-1], tokenize=True, add_generation_prompt=True
    )
    tokens = tokenizer.apply_chat_template(mensagens, tokenize=True, add_generation_prompt=False)
    if not prefixo or tokens[: len(prefixo)] != prefixo:
        raise ValueError(f"{exemplo.ref}: template de chat com prefixo incompatível")
    if len(tokens) <= len(prefixo):
        raise ValueError(f"{exemplo.ref}: resposta sem tokens supervisionados")
    if len(tokens) > max_length:
        raise ValueError(
            f"{exemplo.ref}: {len(tokens)} tokens excedem max_length={max_length}; "
            "revise o exemplo ou aumente o limite, sem truncar a resposta"
        )
    return {
        "input_ids": tokens,
        "attention_mask": [1] * len(tokens),
        "labels": [-100] * len(prefixo) + tokens[len(prefixo) :],
    }
