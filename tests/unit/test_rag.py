"""Busca BM25 nos protocolos (spec 03, critério S2; ADR 0004)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from medassist.assistant.chain import Dependencias, responder
from medassist.assistant.llm import FakeLLM
from medassist.assistant.rag import BuscadorBM25, indexar_protocolos, radical, termos
from medassist.assistant.tools.prontuario import RepositorioMemoria
from medassist.data_pipeline.protocolos import SecaoProtocolo
from medassist.safety.audit import AuditLogger

RAIZ = Path(__file__).resolve().parents[2]
PROTOCOLOS = RAIZ / "data" / "protocolos"


@pytest.fixture(scope="module")
def buscador():
    return indexar_protocolos(PROTOCOLOS)


def _secao(protocolo: str, numero: str, titulo: str, texto: str) -> SecaoProtocolo:
    return SecaoProtocolo(protocolo, protocolo, numero, titulo, texto)


# ---------------------------------------------------------------- texto → termos


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("critérios", "critério"),
        ("infecções", "infecção"),
        ("sinais", "sinal"),
        ("hemoculturas", "hemocultura"),
        ("suspeitar", "suspeita"),
    ],
)
def test_radical_junta_flexoes(a, b):
    assert termos(a) == termos(b)


def test_termos_tira_acento_stopwords_e_numeros():
    assert termos("Quais são os critérios do paciente com AVC há 2 horas?") == [
        "criter",
        "avc",
        "hora",
    ]
    assert radical("pressao") != radical("prescricao")  # corte em 6 letras não junta os dois


# ---------------------------------------------------------------- BM25 (exemplo pequeno)


def test_termo_raro_pesa_mais_que_termo_comum():
    b = BuscadorBM25(
        [
            _secao("a", "1", "Exames", "febre lactato"),
            _secao("b", "1", "Exames", "febre troponina"),
            _secao("c", "1", "Exames", "febre glicemia"),
        ],
        limiar=0,
    )
    # "febre" está nas três seções (idf baixo); "troponina" só em uma (idf alto).
    (primeiro, *_) = b.pontuar("febre troponina")
    assert primeiro.secao.ref == "b#1"
    assert primeiro.termos == ("febre", "tropon")


def test_secao_curta_ganha_de_secao_longa_com_o_mesmo_termo():
    enchimento = " ".join(["observacao"] * 40)
    b = BuscadorBM25(
        [
            _secao("longa", "1", "Texto", f"lactato {enchimento}"),
            _secao("curta", "1", "Texto", "lactato elevado"),
        ],
        limiar=0,
    )
    assert [r.secao.ref for r in b.pontuar("lactato")] == ["curta#1", "longa#1"]


def test_um_termo_so_conta_se_nomear_o_protocolo():
    b = BuscadorBM25(
        [
            _secao("asma", "1", "Crise", "broncodilatador inalatorio"),
            _secao("x", "1", "Y", "tempo"),
        ],
        limiar=0,
    )
    assert [s.ref for s in b.buscar("asma")] == ["asma#1"]  # nome do protocolo
    assert b.buscar("tempo") == []  # palavra genérica sozinha não basta


def test_indexar_sem_secoes():
    with pytest.raises(ValueError):
        BuscadorBM25([])


# ---------------------------------------------------------------- protocolos reais


def test_exemplo_da_spec(buscador):
    fontes = buscador.buscar("critérios de sepse")
    assert fontes[0].ref.startswith("sepse#")
    assert all(f.tipo == "protocolo" for f in fontes)
    assert "<!--" not in fontes[0].trecho  # os comentários de FAQ ficam fora do trecho


@pytest.mark.parametrize(
    ("pergunta", "protocolo"),
    [
        ("dor no peito com supra de ST", "dor-toracica"),
        ("paciente com AVC há 2 horas", "avc"),
        ("Quando suspeitar de anafilaxia?", "anafilaxia"),
        ("crise de asma", "asma"),
    ],
)
def test_pergunta_clinica_acha_o_protocolo(buscador, pergunta, protocolo):
    assert buscador.buscar(pergunta)[0].ref.startswith(protocolo + "#")


@pytest.mark.parametrize(
    "pergunta",
    [
        "Qual a capital da França?",
        "Me conte uma piada.",
        "Qual a previsão do tempo amanhã?",
        "Qual o melhor time de futebol?",
        "Me recomende um filme.",
    ],
)
def test_fora_do_dominio_nao_acha_nada(buscador, pergunta):
    assert buscador.buscar(pergunta) == []


def test_respeita_k(buscador):
    assert len(buscador.buscar("critérios de sepse", k=2)) == 2


def test_recall_nas_perguntas_de_faq(buscador):
    """Guarda de regressão: cada pergunta de FAQ deve achar a própria seção.

    Medido em 15/12: recall@1 = 0,86 e recall@4 = 0,99 (192 perguntas). É otimista: as perguntas
    foram escritas a partir do texto da seção. Perguntas reformuladas pelo médico rendem menos
    (sinônimos), e isso é o que o experimento A4 mede.
    """
    pares = [(p, s.ref) for s in buscador.secoes for p, _ in s.faq]
    assert len(pares) >= 150
    top1 = sum(buscador.buscar(p)[:1] and buscador.buscar(p)[0].ref == ref for p, ref in pares)
    top4 = sum(ref in [f.ref for f in buscador.buscar(p)] for p, ref in pares)
    assert top1 / len(pares) >= 0.80
    assert top4 / len(pares) >= 0.95


def test_mesmo_ranking_com_qualquer_hash_seed():
    """O hash de str muda a cada processo; o ranking não pode mudar junto (ADR 0004)."""
    codigo = (
        "from medassist.assistant.rag import indexar_protocolos as i;"
        f"b=i(r'{PROTOCOLOS}');"
        "print([(r.secao.ref, round(r.score, 12)) for r in b.pontuar("
        "'febre confusão mental hipotensão creatinina diurese')])"
    )
    saidas = {
        subprocess.run(
            [sys.executable, "-c", codigo],
            capture_output=True,
            text=True,
            check=True,
            env={**os.environ, "PYTHONHASHSEED": semente},
        ).stdout
        for semente in ("0", "1", "123")
    }
    assert len(saidas) == 1


# ---------------------------------------------------------------- no pipeline do assistente


@pytest.fixture
def deps(buscador, pacientes, exames, tmp_path):
    def _deps(llm):
        return Dependencias(
            llm=llm,
            model_version="fake:FakeLLM",
            repo=RepositorioMemoria.de_objetos(pacientes.values(), exames),
            buscador=buscador,
            audit=AuditLogger(tmp_path / "audit.jsonl"),
        )

    return _deps


def test_responder_com_protocolos_reais(deps):
    llm = FakeLLM(padrao="Abrir o pacote de sepse [sepse#2.1].")
    r = responder("Quando abrir o pacote de sepse?", "PAC-0001", deps=deps(llm))

    (mensagem,) = llm.chamadas
    assert "[sepse#2.1]" in mensagem  # a seção entrou no contexto do modelo
    assert [s.ref for s in r.sources] == ["sepse#2.1"]
    assert r.sources[0].tipo == "protocolo"


def test_fora_do_escopo_de_verdade(deps):
    llm = FakeLLM()
    r = responder("Qual a previsão do tempo amanhã?", deps=deps(llm))
    assert r.bloqueado_por_guardrail == "fora_do_escopo"
    assert llm.chamadas == []
