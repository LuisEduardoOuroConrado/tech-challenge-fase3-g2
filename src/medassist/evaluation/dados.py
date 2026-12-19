"""Entradas congeladas de A1 e PubMedQA; rótulos nunca entram nas mensagens da LLM."""

from __future__ import annotations

import json
from pathlib import Path

from medassist.domain import SFTExample
from medassist.evaluation.metricas import ROTULOS
from medassist.finetune.dataset import mensagens_sft

PUBMEDQA_REVISAO = "1cbae8e92f72f20c8d3747cbb3bf5bc53554d997"
PUBMEDQA_URL = (
    f"https://raw.githubusercontent.com/pubmedqa/pubmedqa/{PUBMEDQA_REVISAO}/data/ori_pqal.json"
)
SISTEMA_A2 = (
    "Answer the biomedical research question using only the supplied abstract context. "
    "Reply with exactly one word: yes, no, or maybe. Do not explain your answer."
)


def carregar_a1(caminho: Path, sistema: str) -> list[dict]:
    """Exige arquivo exclusivamente test; mantém ordem e contexto publicados pela parte B."""
    casos = []
    for linha, texto in enumerate(caminho.read_text(encoding="utf-8").splitlines(), 1):
        exemplo = SFTExample.model_validate_json(texto)
        if exemplo.split != "test":
            raise ValueError(f"A1 exige split test: linha {linha}")
        casos.append(
            {
                "id": f"a1-{linha:03d}",
                "origem": exemplo.origem,
                "ref": exemplo.ref,
                "input": exemplo.input,
                "esperado": exemplo.output,
                "mensagens": mensagens_sft(exemplo, sistema)[:-1],
            }
        )
    if not casos:
        raise ValueError("A1 sem casos")
    return casos


def carregar_a2(caminho: Path) -> list[dict]:
    """Só QUESTION e CONTEXTS entram no prompt; PQA-L inteiro é reservado à avaliação."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    casos = []
    for pmid in sorted(dados, key=int):
        d = dados[pmid]
        if d["final_decision"] not in ROTULOS:
            raise ValueError(f"rótulo PubMedQA inválido: {pmid}")
        if not d["QUESTION"].strip() or not d["CONTEXTS"]:
            raise ValueError(f"PubMedQA sem pergunta/contexto: {pmid}")
        if not all(isinstance(c, str) and c.strip() for c in d["CONTEXTS"]):
            raise ValueError(f"PubMedQA com contexto inválido: {pmid}")
        casos.append(
            {
                "id": pmid,
                "esperado": d["final_decision"],
                "mensagens": [
                    {"role": "system", "content": SISTEMA_A2},
                    {
                        "role": "user",
                        "content": (
                            f"QUESTION: {d['QUESTION']}\n\nCONTEXT:\n" + "\n".join(d["CONTEXTS"])
                        ),
                    },
                ],
            }
        )
    if not casos:
        raise ValueError("A2 sem casos")
    return casos
