"""Hashes e saídas leves de experimento; não escreve pesos de modelos."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any


def sha256_arquivo(caminho: Path) -> str:
    """Hash dos bytes originais, não da representação reserializada."""
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def assinatura_receita(receita: dict[str, Any]) -> str:
    """Identifica a receita de retomada sem depender da ordem das chaves JSON."""
    dados = json.dumps(receita, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(dados.encode("utf-8")).hexdigest()


def salvar_json(caminho: Path, dados: Any) -> None:
    """Substitui um artefato completo; NaN/Infinity não entram como métricas JSON."""
    texto = json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(caminho.suffix + ".tmp")
    temporario.write_text(texto, encoding="utf-8")
    temporario.replace(caminho)


def salvar_loss(caminho: Path, historico: list[dict]) -> None:
    """CSV com as observações efetivas do trainer, sem interpolar pontos ausentes."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    campos = ["step", "epoch", "loss", "eval_loss", "learning_rate"]
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=campos, extrasaction="ignore")
        writer.writeheader()
        for registro in historico:
            if "loss" in registro or "eval_loss" in registro:
                writer.writerow({campo: registro.get(campo, "") for campo in campos})


def validar_historico(historico: list[dict]) -> None:
    """Uma rodada só conclui com loss de treino e validação finitas."""
    for campo in ("loss", "eval_loss"):
        valores = [r[campo] for r in historico if campo in r]
        if not valores or not all(math.isfinite(v) for v in valores):
            raise ValueError(f"{campo} ausente ou não finita; piloto não pode ser concluído")
