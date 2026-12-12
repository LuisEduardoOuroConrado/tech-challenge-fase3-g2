"""Curadoria dos exemplos SFT (R3, spec 01): cada regra rejeita com motivo contado no relatório."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from medassist.data_pipeline.anonymize import RE_CPF, RE_EMAIL, RE_TELEFONE
from medassist.data_pipeline.sft import ExemploBruto
from medassist.safety.guardrails import verificar_saida

# 1024 tokens no treino (spec 02), com ~250 do prompt de sistema: o resto cabe em ~2.600 caracteres.
MAX_CARACTERES = 2600
MIN_RESPOSTA = 20
_CITACAO = re.compile(r"\[([^\[\]]+)\]")


@dataclass
class RelatorioCuradoria:
    entrada: int = 0
    aceitos: int = 0
    rejeitados: Counter[str] = field(default_factory=Counter)
    exemplos_rejeitados: list[dict[str, str]] = field(default_factory=list)
    maior_exemplo: int = 0


def _normalizar(texto: str) -> str:
    """Mesma normalização de ``finetune.dataset`` (spec 02) para achar perguntas repetidas."""
    return " ".join(unicodedata.normalize("NFKC", texto).casefold().split())


def refs_citados(texto: str) -> list[str]:
    """Refs entre colchetes, aceitando ``[A, B]`` como em ``assistant.chain.fontes_citadas``."""
    return [
        r.strip()
        for grupo in _CITACAO.findall(texto)
        for r in re.split(r"[,;]", grupo)
        if r.strip()
    ]


def motivo_rejeicao(e: ExemploBruto) -> str | None:
    """Primeira regra que o exemplo viola, ou None se ele passa."""
    texto = "\n".join([e.instruction, e.input, e.output])
    if len(e.output.strip()) < MIN_RESPOSTA:
        return "resposta_curta"
    if len(texto) > MAX_CARACTERES:
        return "longo_demais"
    if RE_CPF.search(texto) or RE_EMAIL.search(texto) or RE_TELEFONE.search(texto):
        return "dado_pessoal"
    citados = refs_citados(e.output)
    if any(r not in e.contexto_refs for r in citados):
        return "ref_fora_do_contexto"
    if e.tipo == "resposta" and not citados:  # recusas e documentos não precisam citar
        return "resposta_sem_fonte"
    if e.origem != "receita" and not verificar_saida(e.output).aprovado:
        return "prescricao"
    return None


def curar(exemplos: list[ExemploBruto]) -> tuple[list[ExemploBruto], RelatorioCuradoria]:
    """Filtra os exemplos; pergunta repetida (instrução + input normalizados) fica só na 1ª vez."""
    rel = RelatorioCuradoria(entrada=len(exemplos))
    vistos: set[tuple[str, str]] = set()
    aceitos: list[ExemploBruto] = []
    for e in exemplos:
        chave = (_normalizar(e.instruction), _normalizar(e.input))
        motivo = "pergunta_repetida" if chave in vistos else motivo_rejeicao(e)
        if motivo:
            rel.rejeitados[motivo] += 1
            if len(rel.exemplos_rejeitados) < 20:
                rel.exemplos_rejeitados.append(
                    {"motivo": motivo, "ref": e.ref, "pergunta": e.instruction}
                )
            continue
        vistos.add(chave)
        aceitos.append(e)
        rel.maior_exemplo = max(
            rel.maior_exemplo, len("\n".join([e.instruction, e.input, e.output]))
        )
    rel.aceitos = len(aceitos)
    return aceitos, rel
