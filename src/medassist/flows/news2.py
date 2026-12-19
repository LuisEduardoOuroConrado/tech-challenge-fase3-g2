"""Escore NEWS2 (protocolo ``deterioracao-clinica#1.3``), calculado em Python, nunca pela LLM.

Tabelas do National Early Warning Score 2 (Royal College of Physicians, 2017), escala 1 de SpO2.
O prontuário sintético não registra o nível de consciência nem o uso de O2 suplementar: os dois
entram como ausentes (0 ponto) e aparecem em ``ausentes``, para a tela e o log dizerem que o escore
é parcial. Sinal vital não aferido também vai para ``ausentes``.

Resposta do protocolo: 7 ou mais aciona o time de resposta rápida; 5 ou mais, ou 3 em um único
parâmetro, exige avaliação médica urgente.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

from medassist.domain import SinaisVitais

Faixa = Literal["baixo", "urgente", "alto"]
REF_PROTOCOLO = "deterioracao-clinica#1.3"
NAO_REGISTRADOS = ("consciencia", "o2_suplementar")  # fora do prontuário sintético


def _fr(v: int) -> int:
    if v <= 8:
        return 3
    if v <= 11:
        return 1
    if v <= 20:
        return 0
    if v <= 24:
        return 2
    return 3


def _spo2(v: int) -> int:
    if v <= 91:
        return 3
    if v <= 93:
        return 2
    if v <= 95:
        return 1
    return 0


def _pa_sistolica(v: int) -> int:
    if v <= 90:
        return 3
    if v <= 100:
        return 2
    if v <= 110:
        return 1
    if v <= 219:
        return 0
    return 3


def _fc(v: int) -> int:
    if v <= 40:
        return 3
    if v <= 50:
        return 1
    if v <= 90:
        return 0
    if v <= 110:
        return 1
    if v <= 130:
        return 2
    return 3


def _temperatura(v: float) -> int:
    v = round(v, 1)
    if v <= 35.0:
        return 3
    if v <= 36.0:
        return 1
    if v <= 38.0:
        return 0
    if v <= 39.0:
        return 1
    return 2


_TABELAS = {
    "fr": _fr,
    "spo2": _spo2,
    "pa_sistolica": _pa_sistolica,
    "fc": _fc,
    "temperatura": _temperatura,
}


@dataclass(frozen=True)
class EscoreNEWS2:
    total: int
    pontos: dict[str, int]  # parâmetro aferido → pontos
    ausentes: list[str] = field(default_factory=list)

    @property
    def algum_tres(self) -> bool:
        return any(p == 3 for p in self.pontos.values())

    @property
    def faixa(self) -> Faixa:
        if self.total >= 7:
            return "alto"
        if self.total >= 5 or self.algum_tres:
            return "urgente"
        return "baixo"

    def descricao(self) -> str:
        """Ex.: ``NEWS2 8 (alto): FR 3, SpO2 3, PA sistólica 2; ausentes: consciência...``."""
        nomes = {
            "fr": "FR",
            "spo2": "SpO2",
            "pa_sistolica": "PA sistólica",
            "fc": "FC",
            "temperatura": "temperatura",
            "consciencia": "consciência",
            "o2_suplementar": "O2 suplementar",
        }
        partes = ", ".join(f"{nomes[k]} {v}" for k, v in self.pontos.items() if v) or "nenhum ponto"
        texto = f"NEWS2 {self.total} ({self.faixa}): {partes}"
        if self.ausentes:
            texto += "; não registrados: " + ", ".join(nomes[k] for k in self.ausentes)
        return texto

    def para_json(self) -> dict:
        return asdict(self) | {"faixa": self.faixa, "algum_tres": self.algum_tres}


def calcular_news2(sv: SinaisVitais) -> EscoreNEWS2:
    """NEWS2 da aferição: soma dos parâmetros aferidos (consciência e O2 nunca estão no dado)."""
    pontos: dict[str, int] = {}
    ausentes: list[str] = []
    for campo, tabela in _TABELAS.items():
        valor = getattr(sv, campo)
        if valor is None:
            ausentes.append(campo)
        else:
            pontos[campo] = tabela(valor)
    return EscoreNEWS2(
        total=sum(pontos.values()), pontos=pontos, ausentes=[*ausentes, *NAO_REGISTRADOS]
    )


RESPOSTA: dict[Faixa, tuple[str, str]] = {
    # faixa → (nível do Alert, ação do protocolo)
    "alto": ("critico", "acionar o time de resposta rápida"),
    "urgente": ("atencao", "avaliação médica urgente"),
    "baixo": ("info", "abaixo dos limiares de resposta do protocolo"),
}
