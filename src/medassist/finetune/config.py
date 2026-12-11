"""Parâmetros do piloto S1; os candidatos ainda não representam uma decisão de modelo."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CANDIDATOS = (
    "Qwen/Qwen2.5-1.5B-Instruct",
    "meta-llama/Llama-3.2-3B-Instruct",
)
Revisao = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]


class ConfigPiloto(BaseModel):
    """Config independente de torch, compartilhada por ambos os candidatos."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    seed: int = Field(42, ge=0)
    max_steps: int = Field(10, ge=1)
    max_length: int = Field(1024, ge=32)
    batch_size: int = Field(1, ge=1)
    gradient_accumulation_steps: int = Field(4, ge=1)
    learning_rate: float = Field(2e-4, gt=0, allow_inf_nan=False)
    lora_r: int = Field(8, ge=1)
    lora_alpha: int = Field(16, ge=1)
    lora_dropout: float = Field(0.05, ge=0, lt=1, allow_inf_nan=False)
    max_new_tokens: int = Field(192, ge=1)
    # Em uma repetição, copie as revisões registradas nos manifestos anteriores.
    revisoes: dict[str, Revisao] = {}
