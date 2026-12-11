"""Audit log JSONL (spec 03, critérios S1)."""

import threading

import pytest

from medassist.domain import AuditEvent, Source, agora, novo_trace_id
from medassist.safety.audit import AuditLogger, auditar


def _evento(trace_id: str, node: str = "teste.no", **extra) -> AuditEvent:
    return AuditEvent(trace_id=trace_id, timestamp=agora(), node=node, latency_ms=1.0, **extra)


def test_grava_e_rele_filtrando_por_trace_id(tmp_path):
    logger = AuditLogger(tmp_path / "logs" / "audit.jsonl")  # pasta ainda não existe
    a, b = novo_trace_id(), novo_trace_id()
    logger.registrar(_evento(a, "n1"))
    logger.registrar(_evento(b, "n1"))
    logger.registrar(_evento(a, "n2"))

    assert [e.node for e in logger.eventos(a)] == ["n1", "n2"]
    assert len(logger.eventos()) == 3


def test_uma_linha_json_por_evento_em_utf8_sem_sobrescrever(tmp_path):
    caminho = tmp_path / "audit.jsonl"
    trace = novo_trace_id()
    AuditLogger(caminho).registrar(_evento(trace, output={"texto": "infecção, pressão"}))
    AuditLogger(caminho).registrar(_evento(trace))  # outra instância: acrescenta

    linhas = caminho.read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 2
    assert "infecção" in linhas[0]  # acentos legíveis no arquivo, não ç


def test_arquivo_inexistente_nao_tem_eventos(tmp_path):
    assert AuditLogger(tmp_path / "nada.jsonl").eventos() == []


def test_escrita_concorrente_nao_mistura_linhas(tmp_path):
    logger = AuditLogger(tmp_path / "audit.jsonl")
    trace = novo_trace_id()
    threads = [
        threading.Thread(target=lambda: [logger.registrar(_evento(trace)) for _ in range(20)])
        for _ in range(5)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(logger.eventos(trace)) == 100  # todas as linhas válidas


def test_auditar_grava_o_que_o_bloco_preencheu(tmp_path):
    logger = AuditLogger(tmp_path / "audit.jsonl")
    trace = novo_trace_id()
    fonte = Source(tipo="protocolo", ref="sepse#2.1", trecho="colher lactato")

    with auditar(logger, trace, "assistente.gerar", {"pergunta": "p"}, model_version="fake") as reg:
        reg.output = {"texto": "t"}
        reg.sources = [fonte]
        reg.decision = "guardrail:aprovado"

    (evento,) = logger.eventos(trace)
    assert evento.node == "assistente.gerar"
    assert evento.input == {"pergunta": "p"}
    assert evento.output == {"texto": "t"}
    assert evento.sources == [fonte]
    assert evento.model_version == "fake"
    assert evento.decision == "guardrail:aprovado"
    assert evento.latency_ms >= 0


def test_auditar_registra_erro_e_repassa_a_excecao(tmp_path):
    logger = AuditLogger(tmp_path / "audit.jsonl")
    trace = novo_trace_id()

    with pytest.raises(ConnectionError), auditar(logger, trace, "assistente.gerar"):
        raise ConnectionError("Ollama fora do ar")

    (evento,) = logger.eventos(trace)
    assert evento.decision == "erro:ConnectionError"
    assert evento.output == {"erro": "Ollama fora do ar"}
