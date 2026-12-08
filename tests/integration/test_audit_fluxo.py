"""Integração fluxo × audit log: reconstruir uma execução pelo ``trace_id`` a partir do JSONL (R9).

Usa o dublê ``AuditJsonl`` com o formato da spec 03 (uma linha JSON por evento). Quando o
``AuditLogger`` real da parte D existir, ele substitui o dublê sem mudar os testes (critério S2).
"""

import json

import pytest
from dubles import (
    AGORA,
    AuditJsonl,
    BuscadorFixo,
    RepositorioMemoria,
    ResponderFalso,
    verificar_saida_falso,
)

from medassist.domain import HumanReview
from medassist.flows import (
    DependenciasFluxo,
    construir_grafo,
    iniciar,
    novo_checkpointer,
    retomar,
)

NOS = [
    "carregar_paciente",
    "verificar_exames_pendentes",
    "buscar_protocolos",
    "sugerir_conduta",
    "guardrails",
    "aprovacao_humana",
    "emitir_alertas",
]


def _deps(pacientes, exames, audit, **kwargs):
    return DependenciasFluxo(
        repo=RepositorioMemoria(pacientes, exames),
        buscador=kwargs.pop("buscador", BuscadorFixo()),
        responder=kwargs.pop("responder", ResponderFalso()),
        verificar_saida=verificar_saida_falso,
        audit=audit,
        relogio=lambda: AGORA,
    )


def _revisao(trace_id, decisao="aprovado", texto_final=None):
    return HumanReview(
        trace_id=trace_id,
        revisor="Dra. Simões (CRM fictício)",
        decisao=decisao,
        texto_final=texto_final,
        comentario="Conferido com o protocolo de sepse.",
        decidido_em=AGORA,
    )


@pytest.fixture
def audit(tmp_path):
    return AuditJsonl(tmp_path / "logs" / "audit.jsonl")


def _nos(eventos):
    return [e.node.removeprefix("paciente_recebido.") for e in eventos]


def test_reconstroi_execucao_completa_pelo_trace_id(pacientes, exames, audit):
    grafo = construir_grafo(_deps(pacientes, exames, audit))
    r = iniciar(grafo, "PAC-0001")
    retomar(grafo, r.trace_id, _revisao(r.trace_id))

    eventos = audit.eventos(r.trace_id)
    assert _nos(eventos) == NOS
    decisoes = {e.node.split(".")[-1]: e.decision for e in eventos}
    assert decisoes["guardrails"] == "guardrail:aprovado"
    assert decisoes["aprovacao_humana"] == "humano:aprovado"

    por_no = {e.node.split(".")[-1]: e for e in eventos}
    assert [s.ref for s in por_no["buscar_protocolos"].sources] == ["sepse#2.1"]
    assert [s.ref for s in por_no["sugerir_conduta"].sources] == ["sepse#2.1"]
    refs_alertas = {s.ref for s in por_no["emitir_alertas"].sources}
    assert {"EXA-00003", "PAC-0001", "sepse#2.1"} <= refs_alertas
    assert por_no["aprovacao_humana"].input["revisor"] == "Dra. Simões (CRM fictício)"
    assert all(e.latency_ms >= 0 for e in eventos)


def test_cada_linha_e_um_json_valido_em_utf8(pacientes, exames, audit):
    grafo = construir_grafo(_deps(pacientes, exames, audit))
    r = iniciar(grafo, "PAC-0001")
    retomar(grafo, r.trace_id, _revisao(r.trace_id, "editado", "Conduta ajustada pela médica."))

    texto = audit.caminho.read_text(encoding="utf-8")
    linhas = texto.splitlines()
    assert len(linhas) == len(NOS)
    for linha in linhas:
        evento = json.loads(linha)
        assert evento["trace_id"] == r.trace_id
        assert {"timestamp", "node", "input", "output", "sources", "decision"} <= set(evento)
    assert "Simões" in texto and "crítico" in texto  # acentos gravados como texto, não escapados


def test_pausa_grava_ate_o_guardrail_e_retomada_completa_sem_duplicar(pacientes, exames, audit):
    grafo = construir_grafo(_deps(pacientes, exames, audit))
    r = iniciar(grafo, "PAC-0001")

    assert _nos(audit.eventos(r.trace_id)) == NOS[:5]
    (guardrail,) = [e for e in audit.eventos(r.trace_id) if e.node.endswith("guardrails")]
    assert guardrail.output["proximo"] == "aprovacao_humana"

    retomar(grafo, r.trace_id, _revisao(r.trace_id))
    assert _nos(audit.eventos(r.trace_id)) == NOS


def test_retomada_em_outra_instancia_do_grafo(pacientes, exames, audit):
    """Simula o rerun do Streamlit: o grafo é recompilado, o checkpointer é o mesmo."""
    checkpointer = novo_checkpointer()
    r = iniciar(construir_grafo(_deps(pacientes, exames, audit), checkpointer), "PAC-0001")

    outro = construir_grafo(_deps(pacientes, exames, audit), checkpointer)
    final = retomar(outro, r.trace_id, _revisao(r.trace_id, "rejeitado"))

    assert final.situacao == "concluido"
    assert _nos(audit.eventos(r.trace_id)) == NOS
    assert audit.eventos(r.trace_id)[-2].decision == "humano:rejeitado"


def test_execucoes_intercaladas_no_mesmo_arquivo(pacientes, exames, audit):
    grafo = construir_grafo(_deps(pacientes, exames, audit))
    a = iniciar(grafo, "PAC-0001")
    b = iniciar(grafo, "PAC-0002")
    inexistente = iniciar(grafo, "PAC-9999")
    retomar(grafo, b.trace_id, _revisao(b.trace_id, "rejeitado"))
    retomar(grafo, a.trace_id, _revisao(a.trace_id))

    assert _nos(audit.eventos(a.trace_id)) == NOS
    assert _nos(audit.eventos(b.trace_id)) == NOS
    (unico,) = audit.eventos(inexistente.trace_id)
    assert unico.decision == "encerrado:paciente_inexistente"
    total = len(audit.caminho.read_text(encoding="utf-8").splitlines())
    assert total == 2 * len(NOS) + 1


def test_erro_fica_registrado_no_arquivo(pacientes, exames, audit):
    class BuscadorQuebrado:
        def buscar(self, consulta, k=4):
            raise RuntimeError("índice indisponível")

    grafo = construir_grafo(_deps(pacientes, exames, audit, buscador=BuscadorQuebrado()))
    with pytest.raises(RuntimeError):
        iniciar(grafo, "PAC-0001", trace_id="a" * 32)

    eventos = audit.eventos("a" * 32)
    assert _nos(eventos) == NOS[:3]
    assert eventos[-1].decision == "erro:RuntimeError"
    assert eventos[-1].output["erro"] == "índice indisponível"


def test_sugestao_bloqueada_aparece_no_log_sem_aprovacao(pacientes, exames, audit):
    responder = ResponderFalso(texto="Texto de reserva.", bloqueado_por_guardrail="prescricao")
    grafo = construir_grafo(_deps(pacientes, exames, audit, responder=responder))
    r = iniciar(grafo, "PAC-0001")

    eventos = audit.eventos(r.trace_id)
    assert _nos(eventos) == [n for n in NOS if n != "aprovacao_humana"]
    assert eventos[4].decision == "guardrail:bloqueado:prescricao"
    assert eventos[4].output["proximo"] == "emitir_alertas"
