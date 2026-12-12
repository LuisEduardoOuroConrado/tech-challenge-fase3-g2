"""Spec 01 · protocolos em Markdown: formato, refs e ausência de prescrição."""

from pathlib import Path

import pytest

from medassist.data_pipeline.protocolos import ler_protocolo, ler_protocolos
from medassist.safety.guardrails import verificar_saida

PASTA = Path(__file__).resolve().parents[2] / "data" / "protocolos"


@pytest.fixture(scope="module")
def secoes():
    return ler_protocolos(PASTA)


def test_quinze_protocolos_com_refs_unicos(secoes):
    assert len({s.protocolo for s in secoes}) == 15
    refs = [s.ref for s in secoes]
    assert len(refs) == len(set(refs))


def test_refs_das_fixtures_existem(secoes):
    """As fixtures (tests/fixtures/sft_exemplos.jsonl) e a spec 03 citam estes refs."""
    refs = {s.ref for s in secoes}
    assert {"sepse#2.1", "dor-toracica#1.2"} <= refs


def test_trecho_tem_titulo_e_nao_tem_comentario(secoes):
    s = next(s for s in secoes if s.ref == "sepse#2.1")
    assert s.trecho().startswith("Critérios para abrir o pacote: O pacote de sepse")
    assert "faq" not in s.trecho() and "<!--" not in s.trecho()
    assert len(s.faq) == 2


@pytest.mark.parametrize("campo", ["texto", "faq"])
def test_nenhuma_secao_nem_faq_prescreve(secoes, campo):
    for s in secoes:
        textos = [s.texto] if campo == "texto" else [r for _, r in s.faq]
        for t in textos:
            assert verificar_saida(t).aprovado, f"{s.ref}: {t[:60]}"


def test_toda_secao_tem_faq(secoes):
    assert all(len(s.faq) >= 2 for s in secoes)


def test_formato_invalido_e_recusado(tmp_path):
    (tmp_path / "x.md").write_text("# Protocolo de x\n\ntexto solto antes da seção\n", "utf-8")
    with pytest.raises(ValueError, match="antes da primeira seção"):
        ler_protocolo(tmp_path / "x.md")


def test_ref_repetido_e_recusado(tmp_path):
    conteudo = "# Protocolo de x\n\n## 1. A\nTexto.\n\n## 1. B\nOutro.\n"
    (tmp_path / "x.md").write_text(conteudo, "utf-8")
    with pytest.raises(ValueError, match="ref repetido"):
        ler_protocolos(tmp_path)
