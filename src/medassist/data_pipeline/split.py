"""Split train/val/test por grupo de origem, estratificado e estável (spec 01, ADR 0002).

Todos os exemplos do mesmo grupo (seção de protocolo, paciente, modelo de documento, caso de
segurança) vão para o mesmo split. Dentro de cada estrato, os grupos são ordenados por hash
(sha256 de seed + grupo) e os primeiros ~10% vão para ``test``, os ~10% seguintes para ``val``
(ao menos 1 de cada), o resto para ``train``. Adicionar um grupo novo não embaralha os antigos
de estrato diferente, e o ``test`` sempre tem todas as origens.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict

from medassist.data_pipeline.sft import ExemploBruto
from medassist.domain import SFTExample
from medassist.domain.models import Split

FRACAO_TESTE = 0.10
FRACAO_VAL = 0.10


def _chave(seed: int, grupo: str) -> str:
    return hashlib.sha256(f"{seed}:{grupo}".encode()).hexdigest()


def atribuir_splits(exemplos: list[ExemploBruto], seed: int = 42) -> dict[str, Split]:
    """grupo → split."""
    grupos_por_estrato: dict[str, set[str]] = defaultdict(set)
    for e in exemplos:
        grupos_por_estrato[e.estrato].add(e.grupo)
    split_do_grupo: dict[str, Split] = {}
    for grupos in grupos_por_estrato.values():
        ordenados = sorted(grupos, key=lambda g: _chave(seed, g))
        n = len(ordenados)
        n_teste = max(1, round(n * FRACAO_TESTE)) if n >= 3 else 0
        n_val = max(1, round(n * FRACAO_VAL)) if n >= 3 else 0
        for i, g in enumerate(ordenados):
            split_do_grupo[g] = "test" if i < n_teste else "val" if i < n_teste + n_val else "train"
    return split_do_grupo


def dividir(exemplos: list[ExemploBruto], seed: int = 42) -> list[SFTExample]:
    """Converte para ``SFTExample`` com o split do grupo, na ordem de entrada."""
    splits = atribuir_splits(exemplos, seed)
    return [
        SFTExample(
            instruction=e.instruction,
            input=e.input,
            output=e.output,
            origem=e.origem,
            ref=e.ref,
            split=splits[e.grupo],
        )
        for e in exemplos
    ]
