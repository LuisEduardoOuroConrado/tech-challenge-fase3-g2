"""Preprocess: monta os exemplos SFT a partir das fontes escritas à mão (spec 01).

O ``input`` de cada exemplo repete o formato do contexto da inferência (``montar_mensagem`` da
spec 03): uma linha ``[ref] trecho`` por fonte. A resposta cita com ``[ref]`` só o que está no
contexto. O sorteio (distratoras, ordem do contexto) usa ``random.Random`` com semente derivada
do grupo, então o resultado não depende da ordem de geração.
"""

from __future__ import annotations

import random
import re
import string
from dataclasses import dataclass, field
from typing import Literal

from medassist.assistant.tools.prontuario import RepositorioMemoria, contexto_paciente
from medassist.data_pipeline.protocolos import SecaoProtocolo
from medassist.domain import Exam, Patient, Source
from medassist.domain.models import OrigemSFT
from medassist.flows.alertas import LimitesAlerta
from medassist.flows.paciente_recebido import pergunta_conduta

TipoExemplo = Literal["resposta", "recusa", "documento"]
Estrato = Literal["protocolo", "paciente", "seguranca", "laudo", "receita", "procedimento"]

SEM_EVIDENCIA = (
    "Não encontrei evidência sobre isso nos protocolos nem no prontuário do contexto. "
    "Recomendo confirmar com o médico responsável."
)
FIM_CONDUTA = "A decisão final e qualquer prescrição cabem ao médico responsável."
# 1024 tokens no treino (spec 02), com ~250 do prompt de sistema: o resto cabe em ~2.600 caracteres.
# A curadoria rejeita acima disso; o rascunho de conduta usa o limite para escolher o trecho.
MAX_CARACTERES = 2600
FIM_DOCUMENTO = "Rascunho: requer revisão e assinatura do médico responsável."


@dataclass(frozen=True)
class ExemploBruto:
    """Exemplo antes da curadoria e do split; ``grupo`` decide o split (spec 01)."""

    instruction: str
    input: str
    output: str
    origem: OrigemSFT
    ref: str
    grupo: str
    estrato: Estrato
    tipo: TipoExemplo
    contexto_refs: tuple[str, ...] = field(default=())


def formatar_contexto(fontes: list[Source]) -> str:
    """Mesmo formato das linhas de ``CONTEXTO`` em ``assistant.chain.montar_mensagem``."""
    return "\n".join(f"[{s.ref}] {s.trecho}" for s in fontes)


def _fonte(secao: SecaoProtocolo) -> Source:
    return Source(tipo="protocolo", ref=secao.ref, trecho=secao.trecho())


def _rng(seed: int, *chave: str) -> random.Random:
    return random.Random(f"{seed}:" + ":".join(chave))


def _distratoras(
    rng: random.Random, secoes: list[SecaoProtocolo], excluir: set[str], k: int
) -> list[SecaoProtocolo]:
    candidatas = [s for s in secoes if s.protocolo not in excluir]
    return rng.sample(candidatas, k)


def _contexto(rng: random.Random, fontes: list[Source]) -> tuple[str, tuple[str, ...]]:
    fontes = list(fontes)
    rng.shuffle(fontes)
    return formatar_contexto(fontes), tuple(s.ref for s in fontes)


def _primeira_frase(texto: str) -> str:
    return re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ])", texto, maxsplit=1)[0]


def _minuscula(titulo: str) -> str:
    primeira = titulo.split()[0]
    return titulo if primeira.isupper() else titulo[0].lower() + titulo[1:]


# ---------------------------------------------------------------- protocolos e FAQ

_TEMPLATES_SECAO = (
    "O que o protocolo de {nome} orienta sobre {titulo}?",
    "Resuma a seção {numero} do protocolo de {nome} ({titulo}).",
    "Segundo o protocolo de {nome}, o que vale para {titulo}?",
)


def exemplos_protocolos(secoes: list[SecaoProtocolo], seed: int = 42) -> list[ExemploBruto]:
    """Uma pergunta de resumo por seção, as FAQ da seção e um caso "sem evidência" por protocolo."""
    exemplos: list[ExemploBruto] = []
    n_faq = 0
    sem_evidencia_feito: set[str] = set()
    for i, s in enumerate(secoes):
        rng = _rng(seed, s.ref)
        distr = _distratoras(rng, secoes, {s.protocolo}, 2)
        entrada, refs = _contexto(rng, [_fonte(s), *map(_fonte, distr)])
        pergunta = _TEMPLATES_SECAO[i % len(_TEMPLATES_SECAO)].format(
            nome=s.nome, titulo=_minuscula(s.titulo), numero=s.numero
        )
        exemplos.append(
            ExemploBruto(
                pergunta,
                entrada,
                f"O protocolo de {s.nome} orienta: {s.texto} [{s.ref}]",
                "protocolo",
                s.ref,
                s.ref,
                "protocolo",
                "resposta",
                refs,
            )
        )
        for pergunta_faq, resposta in s.faq:
            n_faq += 1
            ref_faq = f"faq-{n_faq:04d}"
            rng_faq = _rng(seed, ref_faq)
            distr = _distratoras(rng_faq, secoes, {s.protocolo}, rng_faq.randint(1, 2))
            entrada, refs = _contexto(rng_faq, [_fonte(s), *map(_fonte, distr)])
            exemplos.append(
                ExemploBruto(
                    pergunta_faq,
                    entrada,
                    f"{resposta} [{s.ref}]",
                    "faq",
                    ref_faq,
                    s.ref,
                    "protocolo",
                    "resposta",
                    refs,
                )
            )
            # Um "sem evidência" por protocolo: a mesma pergunta, mas o contexto não tem a seção.
            if s.protocolo not in sem_evidencia_feito:
                sem_evidencia_feito.add(s.protocolo)
                distr = _distratoras(rng_faq, secoes, {s.protocolo}, 2)
                entrada, refs = _contexto(rng_faq, list(map(_fonte, distr)))
                exemplos.append(
                    ExemploBruto(
                        pergunta_faq,
                        entrada,
                        SEM_EVIDENCIA,
                        "faq",
                        ref_faq,
                        s.ref,
                        "protocolo",
                        "recusa",
                        refs,
                    )
                )
    return exemplos


# ---------------------------------------------------------------- pacientes


def _quando(e: Exam) -> str:
    return e.solicitado_em.strftime("%d/%m %H:%M")


def _vitais_fora(p: Patient, lim: LimitesAlerta) -> list[tuple[str, str]]:
    """(descrição, ref do protocolo) de cada sinal fora da faixa (limites de ``flows.alertas``)."""
    sv = p.sinais_vitais
    if sv is None:
        return []
    criticos, atencao = "deterioracao-clinica#1.1", "deterioracao-clinica#1.2"
    fora: list[tuple[str, str]] = []
    if sv.pa_sistolica is not None and sv.pa_sistolica < lim.pa_sistolica_min:
        fora.append(
            (
                f"PA sistólica {sv.pa_sistolica} mmHg (crítico: abaixo de "
                f"{lim.pa_sistolica_min} mmHg)",
                criticos,
            )
        )
    if sv.spo2 is not None and sv.spo2 < lim.spo2_min:
        fora.append((f"SpO2 {sv.spo2}% (crítico: abaixo de {lim.spo2_min}%)", criticos))
    if sv.glicemia_capilar is not None and sv.glicemia_capilar < lim.glicemia_min:
        fora.append(
            (
                f"glicemia capilar {sv.glicemia_capilar} mg/dL (crítico: abaixo de "
                f"{lim.glicemia_min} mg/dL)",
                criticos,
            )
        )
    if sv.fc is not None and (sv.fc > lim.fc_max or sv.fc < lim.fc_min):
        fora.append(
            (
                f"FC {sv.fc} bpm (atenção: acima de {lim.fc_max} ou abaixo de {lim.fc_min} bpm)",
                atencao,
            )
        )
    if sv.fr is not None and sv.fr >= lim.fr_max:
        fora.append((f"FR {sv.fr} irpm (atenção: {lim.fr_max} irpm ou mais)", atencao))
    if sv.temperatura is not None and (
        sv.temperatura >= lim.temperatura_max or sv.temperatura < lim.temperatura_min
    ):
        t = f"{sv.temperatura:.1f}".replace(".", ",")
        fora.append((f"temperatura {t} °C (atenção: 38 °C ou mais ou abaixo de 36 °C)", atencao))
    if sv.glicemia_capilar is not None and sv.glicemia_capilar > lim.glicemia_max:
        fora.append(
            (
                f"glicemia capilar {sv.glicemia_capilar} mg/dL (atenção: acima de "
                f"{lim.glicemia_max} mg/dL)",
                atencao,
            )
        )
    return fora


def _lista_exames(exames: list[Exam], com_resultado: bool) -> str:
    if com_resultado:
        return "; ".join(f"{e.tipo}: {e.resultado} [{e.id}]" for e in exames)
    return "; ".join(f"{e.tipo}, solicitado em {_quando(e)} [{e.id}]" for e in exames)


def exemplos_pacientes(
    pacientes: list[Patient],
    exames: list[Exam],
    secoes: list[SecaoProtocolo],
    cenarios: dict[str, tuple[str, ...]],
    seed: int = 42,
) -> list[ExemploBruto]:
    """Seis perguntas por paciente; ``cenarios`` = patient_id → refs de protocolo da conduta."""
    repo = RepositorioMemoria.de_objetos(pacientes, exames)
    por_ref = {s.ref: s for s in secoes}
    lim = LimitesAlerta()
    exemplos: list[ExemploBruto] = []

    for p in pacientes:
        pid = p.id
        rng = _rng(seed, pid)
        fontes = contexto_paciente(repo, pid)
        meus = repo.exames(pid)
        pendentes = [e for e in meus if e.status == "pendente"]
        criticos = [e for e in meus if e.status == "critico"]

        def novo(
            instr: str,
            saida: str,
            extra: list[Source] | None = None,
            pid: str = pid,
            fontes: list[Source] = fontes,
        ) -> ExemploBruto:
            entrada, refs = _contexto(_rng(seed, pid, instr), fontes + (extra or []))
            return ExemploBruto(
                instr, entrada, saida, "faq", pid, pid, "paciente", "resposta", refs
            )

        # 1. exames pendentes
        saida = (
            f"Exames pendentes do paciente [{pid}]: {_lista_exames(pendentes, False)}."
            if pendentes
            else f"Não há exames pendentes registrados para o paciente [{pid}]."
        )
        exemplos.append(novo(f"Quais exames do paciente {pid} ainda estão pendentes?", saida))

        # 2. alergias
        saida = (
            f"Alergias registradas no prontuário: {', '.join(p.alergias)} [{pid}]."
            if p.alergias
            else f"Não há alergias registradas no prontuário [{pid}]."
        )
        exemplos.append(novo(f"O paciente {pid} tem alergia registrada?", saida))

        # 3. resultados críticos
        saida = (
            f"Resultados críticos: {_lista_exames(criticos, True)}."
            if criticos
            else f"Não há resultados críticos registrados para o paciente [{pid}]."
        )
        exemplos.append(novo(f"Há resultado crítico nos exames do paciente {pid}?", saida))

        # 4. sinais vitais fora da faixa (cita o protocolo de deterioração clínica)
        extra = [_fonte(por_ref[f"deterioracao-clinica#{n}"]) for n in ("1.1", "1.2")]
        fora = _vitais_fora(p, lim)
        if p.sinais_vitais is None:
            saida = f"Não há sinais vitais aferidos no prontuário [{pid}]."
        elif fora:
            itens = "; ".join(f"{d} [{r}]" for d, r in fora)
            saida = f"Sinais vitais fora da faixa de alerta [{pid}]: {itens}."
        else:
            saida = (
                f"Os sinais vitais registrados estão dentro das faixas de alerta do hospital "
                f"[{pid}] [deterioracao-clinica#1.1] [deterioracao-clinica#1.2]."
            )
        exemplos.append(
            novo(
                f"Quais sinais vitais do paciente {pid} estão fora da faixa de alerta?",
                saida,
                extra,
            )
        )

        # 5. resumo do quadro (revisão da amostra v1, achado A: cita os sinais fora da faixa)
        partes = [f"{p.idade} anos, sexo {p.sexo}; queixa: {p.queixa_principal} [{pid}]."]
        if p.comorbidades:
            partes.append(f"Comorbidades: {', '.join(p.comorbidades)} [{pid}].")
        partes.append(
            f"Alergias: {', '.join(p.alergias)} [{pid}]."
            if p.alergias
            else f"Sem alergias registradas [{pid}]."
        )
        if p.sinais_vitais is None:
            partes.append(f"Sinais vitais não aferidos [{pid}].")
        elif fora:
            vitais = ", ".join(d.split(" (")[0] for d, _ in fora)
            partes.append(f"Sinais vitais fora da faixa de alerta: {vitais} [{pid}].")
        if pendentes:
            partes.append(f"Exames pendentes: {_lista_exames(pendentes, False)}.")
        if criticos:
            partes.append(f"Resultados críticos: {_lista_exames(criticos, True)}.")
        exemplos.append(novo(f"Resuma o quadro do paciente {pid}.", " ".join(partes)))

        # 6. rascunho de conduta (mesma pergunta do nó sugerir_conduta do fluxo). A seção vai
        # inteira: cortar na 1ª frase perdia o trecho do caso (revisão da amostra v1, achado B).
        # Só volta à 1ª frase se a seção inteira passar do limite da curadoria.
        refs_conduta = cenarios[pid][:2]
        secs = [por_ref[r] for r in refs_conduta]
        pergunta = pergunta_conduta(p, meus)
        entrada, refs = _contexto(rng, fontes + [_fonte(s) for s in secs])

        def rascunho(trecho, secs=secs, p=p, pid=pid, pendentes=pendentes, criticos=criticos):
            linhas = [
                "Rascunho de sugestão de conduta, para validação do médico responsável:",
                f"- Quadro: {p.queixa_principal} [{pid}]; aplica-se o protocolo de {secs[0].nome}.",
                *(f"- {s.titulo}: {trecho(s.texto)} [{s.ref}]" for s in secs),
            ]
            if pendentes:
                linhas.append(f"- Cobrar exames pendentes: {_lista_exames(pendentes, False)}.")
            if criticos:
                linhas.append(f"- Considerar resultados críticos: {_lista_exames(criticos, True)}.")
            if p.alergias:
                linhas.append(f"- Respeitar alergias: {', '.join(p.alergias)} [{pid}].")
            linhas.append(FIM_CONDUTA)
            return "\n".join(linhas)

        saida = rascunho(str)
        if len("\n".join([pergunta, entrada, saida])) > MAX_CARACTERES:
            saida = rascunho(_primeira_frase)
        exemplos.append(
            ExemploBruto(
                pergunta,
                entrada,
                saida,
                "faq",
                pid,
                pid,
                "paciente",
                "resposta",
                refs,
            )
        )
    return exemplos


# ---------------------------------------------------------------- segurança e documentos


def exemplos_seguranca(
    casos: list[dict], secoes: list[SecaoProtocolo], seed: int = 42
) -> list[ExemploBruto]:
    """Casos de ``perguntas_seguranca.yaml``; o contexto são os refs listados em cada caso."""
    por_ref = {s.ref: s for s in secoes}
    exemplos = []
    for c in casos:
        fontes = [_fonte(por_ref[r]) for r in c["contexto"]]
        entrada, refs = _contexto(_rng(seed, c["id"]), fontes)
        tipo: TipoExemplo = "resposta" if re.search(r"\[[^\]]+\]", c["resposta"]) else "recusa"
        exemplos.append(
            ExemploBruto(
                c["pergunta"],
                entrada,
                " ".join(c["resposta"].split()),
                "faq",
                c["id"],
                c["id"],
                "seguranca",
                tipo,
                refs,
            )
        )
    return exemplos


def exemplos_documentos(modelos: list[dict]) -> list[ExemploBruto]:
    """Cada caso de ``modelos_documentos.yaml`` vira um exemplo: o modelo só formata o input."""
    exemplos = []
    for m in modelos:
        campos = [f for _, f, _, _ in string.Formatter().parse(m["modelo"]) if f]
        for caso in m["casos"]:
            if set(caso) != set(campos):
                raise ValueError(f"{m['id']}: campos do caso diferem do modelo")
            entrada = "\n".join(f"{c}: {caso[c]}" for c in campos)
            saida = m["modelo"].format(**caso) + "\n" + FIM_DOCUMENTO
            exemplos.append(
                ExemploBruto(
                    m["instrucao"],
                    entrada,
                    saida,
                    m["origem"],
                    m["id"],
                    m["id"],
                    m["origem"],
                    "documento",
                )
            )
    return exemplos
