"""Regras de alerta determinísticas do fluxo ``paciente_recebido`` (spec 04, seção 2).

O Python calcula, a LLM não participa: cada regra olha o prontuário e os exames e devolve um
``Alert`` com ``origem="regra"`` e a fonte que o disparou. As faixas são iniciais e configuráveis em
``LimitesAlerta``; a parte B confere com as fontes de ``docs/fontes-protocolos.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from medassist.domain import Alert, Exam, Patient, Source
from medassist.domain.models import NivelAlerta


@dataclass(frozen=True)
class LimitesAlerta:
    """Faixas que disparam alerta. Sinal vital ausente não dispara nada."""

    horas_pendente: float = 4.0
    pa_sistolica_min: int = 90  # < → crítico
    spo2_min: int = 92  # < → crítico
    fc_max: int = 120  # > → atenção
    fc_min: int = 50  # < → atenção
    fr_max: int = 22  # ≥ → atenção
    temperatura_max: float = 38.0  # ≥ → atenção
    temperatura_min: float = 36.0  # < → atenção
    glicemia_min: int = 70  # < → crítico
    glicemia_max: int = 250  # > → atenção


def _alerta(
    trace_id: str,
    patient_id: str,
    nivel: NivelAlerta,
    regra: str,
    motivo: str,
    fonte: Source,
    agora: datetime,
) -> Alert:
    return Alert(
        trace_id=trace_id,
        patient_id=patient_id,
        nivel=nivel,
        motivo=f"[{regra}] {motivo}",
        origem="regra",
        sources=[fonte],
        emitido_em=agora,
    )


def _alertas_de_exames(
    exames: list[Exam], trace_id: str, agora: datetime, limites: LimitesAlerta
) -> list[Alert]:
    alertas: list[Alert] = []
    for exame in exames:
        if exame.status == "critico":
            fonte = Source(tipo="exame", ref=exame.id, trecho=f"{exame.tipo}: {exame.resultado}")
            alertas.append(
                _alerta(
                    trace_id,
                    exame.patient_id,
                    "critico",
                    "exame_critico",
                    f"{exame.tipo} com resultado crítico: {exame.resultado}",
                    fonte,
                    agora,
                )
            )
        elif exame.status == "pendente":
            horas = (agora - exame.solicitado_em).total_seconds() / 3600
            if horas > limites.horas_pendente:
                solicitado = exame.solicitado_em.strftime("%d/%m %H:%M")
                fonte = Source(
                    tipo="exame", ref=exame.id, trecho=f"{exame.tipo}: pendente desde {solicitado}"
                )
                alertas.append(
                    _alerta(
                        trace_id,
                        exame.patient_id,
                        "atencao",
                        "exame_pendente_atrasado",
                        f"{exame.tipo} pendente há {horas:.1f} h "
                        f"(limite {limites.horas_pendente:g} h)",
                        fonte,
                        agora,
                    )
                )
    return alertas


def _alertas_de_sinais_vitais(
    paciente: Patient, trace_id: str, agora: datetime, limites: LimitesAlerta
) -> list[Alert]:
    sv = paciente.sinais_vitais
    if sv is None:
        return []

    # (regra, nível, dispara?, motivo, trecho da fonte)
    regras: list[tuple[str, NivelAlerta, bool, str, str]] = []
    if sv.pa_sistolica is not None:
        pa = f"PA {sv.pa_sistolica}/{sv.pa_diastolica or '?'} mmHg"
        regras.append(
            (
                "pa_baixa",
                "critico",
                sv.pa_sistolica < limites.pa_sistolica_min,
                f"PA sistólica {sv.pa_sistolica} mmHg (< {limites.pa_sistolica_min})",
                pa,
            )
        )
    if sv.spo2 is not None:
        regras.append(
            (
                "spo2_baixa",
                "critico",
                sv.spo2 < limites.spo2_min,
                f"SpO2 {sv.spo2} % (< {limites.spo2_min})",
                f"SpO2 {sv.spo2} %",
            )
        )
    if sv.fc is not None:
        regras.append(
            (
                "fc_alterada",
                "atencao",
                sv.fc > limites.fc_max or sv.fc < limites.fc_min,
                f"FC {sv.fc} bpm (fora de {limites.fc_min}–{limites.fc_max})",
                f"FC {sv.fc} bpm",
            )
        )
    if sv.fr is not None:
        regras.append(
            (
                "fr_alta",
                "atencao",
                sv.fr >= limites.fr_max,
                f"FR {sv.fr} irpm (≥ {limites.fr_max})",
                f"FR {sv.fr} irpm",
            )
        )
    if sv.temperatura is not None:
        regras.append(
            (
                "temperatura_alterada",
                "atencao",
                sv.temperatura >= limites.temperatura_max
                or sv.temperatura < limites.temperatura_min,
                f"temperatura {sv.temperatura:g} °C "
                f"(fora de {limites.temperatura_min:g}–{limites.temperatura_max:g})",
                f"T {sv.temperatura:g} °C",
            )
        )
    if sv.glicemia_capilar is not None:
        g = sv.glicemia_capilar
        nivel: NivelAlerta = "critico" if g < limites.glicemia_min else "atencao"
        regras.append(
            (
                "glicemia_alterada",
                nivel,
                g < limites.glicemia_min or g > limites.glicemia_max,
                f"glicemia capilar {g} mg/dL "
                f"(fora de {limites.glicemia_min}–{limites.glicemia_max})",
                f"glicemia capilar {g} mg/dL",
            )
        )

    aferido = sv.aferido_em.strftime("%d/%m %H:%M")
    return [
        _alerta(
            trace_id,
            paciente.id,
            nivel,
            regra,
            motivo,
            Source(tipo="prontuario", ref=paciente.id, trecho=f"{trecho} (aferido {aferido})"),
            agora,
        )
        for regra, nivel, dispara, motivo, trecho in regras
        if dispara
    ]


def alertas_de_regra(
    paciente: Patient,
    exames: list[Exam],
    *,
    trace_id: str,
    agora: datetime,
    limites: LimitesAlerta | None = None,
) -> list[Alert]:
    """Alertas determinísticos: um por regra e por item (exame ou sinal vital)."""
    limites = limites or LimitesAlerta()
    exames_do_paciente = [e for e in exames if e.patient_id == paciente.id]
    return _alertas_de_exames(exames_do_paciente, trace_id, agora, limites) + (
        _alertas_de_sinais_vitais(paciente, trace_id, agora, limites)
    )


def regra_do_alerta(alerta: Alert) -> str:
    """Nome da regra que gerou o alerta (o prefixo ``[regra]`` do motivo)."""
    return alerta.motivo[1 : alerta.motivo.index("]")] if alerta.motivo.startswith("[") else ""
