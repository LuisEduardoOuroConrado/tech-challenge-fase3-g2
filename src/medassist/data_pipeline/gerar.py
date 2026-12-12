"""Pipeline completo da parte B: ``medassist dados gerar`` (spec 01).

protocolos + prontuários brutos → anonymize → base SQLite
                                 → preprocess (sft) → curate → split → JSONL

Tudo é determinístico (seed fixa): rodar duas vezes grava os mesmos bytes.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

from medassist.data_pipeline.anonymize import RelatorioAnonimizacao, anonimizar
from medassist.data_pipeline.base import criar_base
from medassist.data_pipeline.curate import RelatorioCuradoria, curar
from medassist.data_pipeline.prontuarios import CENARIOS, gerar_prontuarios_brutos
from medassist.data_pipeline.protocolos import ler_protocolos
from medassist.data_pipeline.sft import (
    exemplos_documentos,
    exemplos_pacientes,
    exemplos_protocolos,
    exemplos_seguranca,
)
from medassist.data_pipeline.split import dividir
from medassist.domain import Exam, Patient, SFTExample

SEED = 42
N_PACIENTES = 50
TAMANHO_AMOSTRA = 40


@dataclass(frozen=True)
class Caminhos:
    raiz: Path

    @property
    def protocolos(self) -> Path:
        return self.raiz / "data" / "protocolos"

    @property
    def synthetic(self) -> Path:
        return self.raiz / "data" / "synthetic"

    @property
    def processed(self) -> Path:
        return self.raiz / "data" / "processed"

    @property
    def base(self) -> Path:
        return self.raiz / "data" / "hospital.db"


@dataclass
class ResumoGeracao:
    secoes: int
    pacientes: int
    exames: int
    exemplos: dict[str, int]
    curadoria: RelatorioCuradoria


def _escrever(caminho: Path, texto: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8", newline="\n")


def _json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def _jsonl(linhas: list[str]) -> str:
    return "".join(linha + "\n" for linha in linhas)


def gerar_tudo(raiz: Path, seed: int = SEED) -> ResumoGeracao:
    """Roda o pipeline inteiro e grava os arquivos da tabela da spec 01."""
    c = Caminhos(raiz)
    secoes = ler_protocolos(c.protocolos)

    # prontuários: bruto (com dados falsos) → anonimizado → SQLite
    brutos = gerar_prontuarios_brutos(N_PACIENTES, seed)
    _escrever(
        c.synthetic / "prontuarios_brutos.jsonl",
        _jsonl([json.dumps(asdict(b), ensure_ascii=False) for b in brutos]),
    )
    pacientes, exames, rel_anon = anonimizar(brutos)
    _escrever(c.processed / "pacientes.json", _json([p.model_dump(mode="json") for p in pacientes]))
    _escrever(c.processed / "exames.json", _json([e.model_dump(mode="json") for e in exames]))
    _escrever(
        c.processed / "anotacoes_anonimizadas.jsonl",
        _jsonl([json.dumps(a, ensure_ascii=False) for a in rel_anon.anotacoes]),
    )
    _escrever(c.processed / "anonimizacao.md", relatorio_anonimizacao(rel_anon))
    criar_base(c.base, pacientes, exames)

    # dataset SFT: preprocess → curate → split
    refs_cenario = {cen.protocolo: cen.refs_conduta for cen in CENARIOS}
    cenarios = {rel_anon.pseudonimos[b.atendimento]: refs_cenario[b.cenario] for b in brutos}
    seguranca = yaml.safe_load((c.synthetic / "perguntas_seguranca.yaml").read_text("utf-8"))
    modelos = yaml.safe_load((c.synthetic / "modelos_documentos.yaml").read_text("utf-8"))
    brutos_sft = (
        exemplos_protocolos(secoes, seed)
        + exemplos_pacientes(pacientes, exames, secoes, cenarios, seed)
        + exemplos_seguranca(seguranca, secoes, seed)
        + exemplos_documentos(modelos)
    )
    aceitos, rel_cur = curar(brutos_sft)
    dataset = dividir(aceitos, seed)
    for split in ("train", "val", "test"):
        _escrever(
            c.processed / "sft" / f"{split}.jsonl",
            _jsonl([e.model_dump_json() for e in dataset if e.split == split]),
        )
    _escrever(c.processed / "curadoria.json", _json(relatorio_curadoria(rel_cur, dataset, seed)))
    _escrever(c.processed / "amostra-revisao.md", amostra_revisao(dataset, seed))

    return ResumoGeracao(
        secoes=len(secoes),
        pacientes=len(pacientes),
        exames=len(exames),
        exemplos=dict(Counter(e.split for e in dataset)),
        curadoria=rel_cur,
    )


def recriar_base(raiz: Path) -> Path:
    """Só refaz ``data/hospital.db`` a partir de ``data/processed/`` (sem gerar nada de novo)."""
    c = Caminhos(raiz)
    pacientes = [
        Patient.model_validate(p)
        for p in json.loads((c.processed / "pacientes.json").read_text("utf-8"))
    ]
    exames = [
        Exam.model_validate(e) for e in json.loads((c.processed / "exames.json").read_text("utf-8"))
    ]
    criar_base(c.base, pacientes, exames)
    return c.base


# ---------------------------------------------------------------- relatórios


def relatorio_curadoria(rel: RelatorioCuradoria, dataset: list[SFTExample], seed: int) -> dict:
    por_split_origem: dict[str, dict[str, int]] = {}
    for e in dataset:
        por_split_origem.setdefault(e.split, {}).setdefault(e.origem, 0)
        por_split_origem[e.split][e.origem] += 1
    return {
        "seed": seed,
        "exemplos_gerados": rel.entrada,
        "exemplos_aceitos": rel.aceitos,
        "rejeitados_por_motivo": dict(sorted(rel.rejeitados.items())),
        "exemplos_rejeitados": rel.exemplos_rejeitados,
        "maior_exemplo_caracteres": rel.maior_exemplo,
        "por_split": {s: sum(v.values()) for s, v in sorted(por_split_origem.items())},
        "por_split_e_origem": {
            s: dict(sorted(v.items())) for s, v in sorted(por_split_origem.items())
        },
        "refs_distintos_por_split": {
            s: len({e.ref for e in dataset if e.split == s}) for s in ("train", "val", "test")
        },
    }


def relatorio_anonimizacao(rel: RelatorioAnonimizacao) -> str:
    linhas = [
        "# Anonimização dos prontuários sintéticos — antes × depois",
        "",
        'Gerado por `medassist dados gerar` (spec 01). Os dados pessoais do "antes" são',
        "**falsos**: nomes de listas comuns, CPF com dígitos verificadores inválidos, DDD 00,",
        'e-mail no domínio reservado `.invalid` e endereço na "Cidade Fictícia".',
        "",
        f"Registros anonimizados: **{rel.registros}**. Depois da troca, uma varredura procura",
        "cada valor pessoal do bruto em toda a saída (pacientes, exames e anotações);",
        "nenhum resíduo foi achado.",
        "",
        "| Marcador | Substituições |",
        "|----------|---------------|",
        *(f"| `{m}` | {n} |" for m, n in sorted(rel.substituicoes.items())),
        "",
        "## Exemplos",
        "",
    ]
    for antes, depois in rel.exemplos:
        linhas += ["**Antes**", "", f"> {antes}", "", "**Depois**", "", f"> {depois}", ""]
    return "\n".join(linhas)


def amostra_revisao(dataset: list[SFTExample], seed: int) -> str:
    rng = random.Random(f"{seed}:amostra")
    amostra = rng.sample(dataset, min(TAMANHO_AMOSTRA, len(dataset)))
    linhas = [
        "# Amostra do dataset SFT v1 para revisão humana",
        "",
        f"{len(amostra)} exemplos sorteados com seed fixa ({seed}) entre {len(dataset)}.",
        "Quem revisar preenche a coluna **Revisão** (ok / problema + nota) e assina no fim.",
        "O pipeline não marca nada como revisado.",
        "",
        "| # | Split | Origem | Ref | Pergunta | Revisão |",
        "|---|-------|--------|-----|----------|---------|",
    ]
    for i, e in enumerate(amostra, 1):
        pergunta = e.instruction.splitlines()[0].replace("|", "/")
        linhas.append(f"| {i} | {e.split} | {e.origem} | `{e.ref}` | {pergunta} | |")
    linhas += ["", "## Exemplos completos", ""]
    for i, e in enumerate(amostra, 1):
        linhas += [
            f"### {i}. `{e.ref}` ({e.origem}, {e.split})",
            "",
            "**Pergunta:** " + e.instruction.replace("\n", " "),
            "",
            "```text",
            e.input or "(sem contexto)",
            "```",
            "",
            "**Resposta esperada:**",
            "",
            "```text",
            e.output,
            "```",
            "",
        ]
    linhas += ["---", "", "Revisado por: ______ · data: ______", ""]
    return "\n".join(linhas)
