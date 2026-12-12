"""Anonimização dos prontuários brutos (R3, spec 01).

1. O registro vira pseudônimo ``PAC-0001`` em ordem de admissão; exames viram ``EXA-00001``.
2. A data de nascimento vira idade na admissão; nome, CPF, telefone, e-mail, endereço e nº de
   atendimento não passam para os contratos.
3. Texto livre (queixa e anotação) tem os dados pessoais trocados por marcadores
   (``<NOME>``, ``<CPF>``...): primeiro os valores conhecidos do próprio registro, depois padrões
   genéricos (regex), para pegar o que o cadastro não listou.
4. Uma varredura final procura cada valor pessoal do bruto em toda a saída; achou → erro.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime

from medassist.data_pipeline.prontuarios import ProntuarioBruto
from medassist.domain import Exam, Patient, SinaisVitais

MARCADORES = ("<NOME>", "<CPF>", "<TELEFONE>", "<EMAIL>", "<ENDERECO>", "<ATENDIMENTO>", "<DATA>")

RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
RE_TELEFONE = re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}-?\d{4}\b")
RE_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_RE_ATENDIMENTO = re.compile(r"\bAT-\d{4}-\d{6}\b")
_RE_DATA = re.compile(r"\b\d{2}/\d{2}/\d{4}\b")
_RE_ENDERECO = re.compile(
    r"\b(?:Rua|Avenida|Travessa|Alameda)\s[^,]+,\s*\d+(?:,\s*[^,.]+)*", re.IGNORECASE
)

# Padrões genéricos, na ordem em que são aplicados (e-mail antes do telefone, CPF antes também).
_PADROES = (
    ("<EMAIL>", RE_EMAIL),
    ("<ATENDIMENTO>", _RE_ATENDIMENTO),
    ("<CPF>", RE_CPF),
    ("<TELEFONE>", RE_TELEFONE),
    ("<DATA>", _RE_DATA),
    ("<ENDERECO>", _RE_ENDERECO),
)


@dataclass
class RelatorioAnonimizacao:
    """Evidência de R3: quantas substituições de cada tipo e exemplos de antes × depois."""

    registros: int = 0
    substituicoes: Counter[str] = field(default_factory=Counter)
    exemplos: list[tuple[str, str]] = field(default_factory=list)
    anotacoes: list[dict[str, str]] = field(default_factory=list)
    # atendimento → PAC-0001: chave de reidentificação, só em memória (nunca gravada)
    pseudonimos: dict[str, str] = field(default_factory=dict)


def _tokens_nome(*nomes: str) -> list[str]:
    tokens = {t for n in nomes for t in n.split() if len(t) >= 3}
    return sorted(tokens, key=len, reverse=True)


def _valores_pessoais(b: ProntuarioBruto) -> dict[str, list[str]]:
    nasc = date.fromisoformat(b.data_nascimento)
    email_local = b.email.split("@")[0]
    return {
        "<EMAIL>": [b.email, email_local],
        "<ATENDIMENTO>": [b.atendimento],
        "<CPF>": [b.cpf, re.sub(r"\D", "", b.cpf)],
        "<TELEFONE>": [b.telefone],
        "<DATA>": [nasc.strftime("%d/%m/%Y"), b.data_nascimento],
        "<ENDERECO>": [b.endereco, b.endereco.removesuffix(", Cidade Fictícia")],
        "<NOME>": [b.nome, b.contato_nome, *_tokens_nome(b.nome, b.contato_nome)],
    }


def anonimizar_texto(texto: str, b: ProntuarioBruto, contagem: Counter[str]) -> str:
    """Troca os dados pessoais do registro ``b`` (e padrões genéricos) por marcadores."""
    for marcador, valores in _valores_pessoais(b).items():
        for valor in sorted(set(valores), key=len, reverse=True):
            padrao = re.compile(rf"(?<!\w){re.escape(valor)}(?!\w)", re.IGNORECASE)
            texto, n = padrao.subn(marcador, texto)
            contagem[marcador] += n
    for marcador, padrao in _PADROES:
        texto, n = padrao.subn(marcador, texto)
        contagem[marcador] += n
    # "<NOME> <NOME> <NOME>" (nome completo trocado por partes) vira um só marcador.
    return re.sub(r"<NOME>(?:\s+<NOME>)+", "<NOME>", texto)


def _idade(nascimento: str, em: datetime) -> int:
    n = date.fromisoformat(nascimento)
    return em.year - n.year - ((em.month, em.day) < (n.month, n.day))


def anonimizar(
    brutos: list[ProntuarioBruto],
) -> tuple[list[Patient], list[Exam], RelatorioAnonimizacao]:
    """Pacientes e exames no contrato do ``domain/``, sem dado pessoal, e o relatório."""
    relatorio = RelatorioAnonimizacao(registros=len(brutos))
    pacientes: list[Patient] = []
    exames: list[Exam] = []
    for i, b in enumerate(sorted(brutos, key=lambda x: (x.admissao, x.atendimento)), 1):
        pid = f"PAC-{i:04d}"
        relatorio.pseudonimos[b.atendimento] = pid
        admissao = datetime.fromisoformat(b.admissao)
        queixa = anonimizar_texto(b.queixa, b, relatorio.substituicoes)
        anotacao = anonimizar_texto(b.anotacao, b, relatorio.substituicoes)
        relatorio.anotacoes.append({"patient_id": pid, "anotacao": anotacao})
        if len(relatorio.exemplos) < 3:
            relatorio.exemplos.append((b.anotacao, anotacao))
        sv = SinaisVitais.model_validate(b.sinais_vitais) if b.sinais_vitais else None
        ultimo = max([admissao, *([sv.aferido_em] if sv else [])])
        pacientes.append(
            Patient(
                id=pid,
                idade=_idade(b.data_nascimento, admissao),
                sexo=b.sexo,  # type: ignore[arg-type]
                queixa_principal=queixa,
                comorbidades=b.comorbidades,
                alergias=b.alergias,
                medicamentos_em_uso=b.medicamentos_em_uso,
                sinais_vitais=sv,
                atualizado_em=ultimo,
            )
        )
        for e in b.exames:
            exames.append(
                Exam(
                    id=f"EXA-{len(exames) + 1:05d}",
                    patient_id=pid,
                    tipo=e.tipo,
                    status=e.status,  # type: ignore[arg-type]
                    resultado=e.resultado,
                    solicitado_em=datetime.fromisoformat(e.solicitado_em),
                    resultado_em=datetime.fromisoformat(e.resultado_em) if e.resultado_em else None,
                )
            )
    verificar_residuos(brutos, pacientes, exames, relatorio.anotacoes)
    return pacientes, exames, relatorio


def verificar_residuos(
    brutos: list[ProntuarioBruto],
    pacientes: list[Patient],
    exames: list[Exam],
    anotacoes: list[dict[str, str]],
) -> None:
    """Procura cada valor pessoal dos brutos em toda a saída. Qualquer resíduo é erro."""
    saida = "\n".join(
        [p.model_dump_json() for p in pacientes]
        + [e.model_dump_json() for e in exames]
        + [a["anotacao"] for a in anotacoes]
    )
    residuos = []
    for b in brutos:
        for marcador, valores in _valores_pessoais(b).items():
            for valor in valores:
                if re.search(rf"(?<!\w){re.escape(valor)}(?!\w)", saida, re.IGNORECASE):
                    residuos.append(f"{marcador}: {valor!r} ({b.atendimento})")
    for nome, padrao in (("CPF", RE_CPF), ("e-mail", RE_EMAIL), ("atendimento", _RE_ATENDIMENTO)):
        residuos += [f"{nome}: {m!r}" for m in padrao.findall(saida)]
    if residuos:
        raise ValueError("dado pessoal na saída da anonimização: " + "; ".join(residuos[:5]))
