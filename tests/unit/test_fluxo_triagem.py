"""2º fluxo LangGraph ``triagem`` (NEWS2 + SBAR) com as peças reais da parte D e ``FakeLLM``."""

from pathlib import Path

import pytest
from dubles import AGORA, AuditMemoria, deps_reais

from medassist.assistant.llm import FakeLLM
from medassist.assistant.rag import indexar_protocolos
from medassist.domain import HumanReview
from medassist.flows import construir_grafo_triagem, iniciar, retomar

PROTOCOLOS = Path(__file__).parents[2] / "data" / "protocolos"
SBAR = (
    "S: hipotensão e hipoxemia [PAC-0001]. B: diabetes. A: NEWS2 alto [deterioracao-clinica#1.3]. "
    "R: acionar o time de resposta rápida [deterioracao-clinica#3.1]."
)
NOS = [
    "carregar_paciente",
    "verificar_exames_pendentes",
    "calcular_news2",
    "buscar_protocolos",
    "redigir_sbar",
    "guardrails",
    "aprovacao_humana",
    "emitir_alertas",
]


@pytest.fixture(scope="module")
def buscador():
    return indexar_protocolos(PROTOCOLOS)


@pytest.fixture
def ambiente(pacientes, exames, buscador):
    llm = FakeLLM(padrao=SBAR)
    audit = AuditMemoria()
    deps = deps_reais(pacientes, exames, audit, llm=llm, buscador=buscador)
    return construir_grafo_triagem(deps), llm, audit


def _nos(audit, trace_id):
    return audit.nos(trace_id, prefixo="triagem.")


def _revisao(trace_id, decisao="aprovado", texto_final=None):
    return HumanReview(
        trace_id=trace_id, revisor="Enf. Teste", decisao=decisao, texto_final=texto_final,
        decidido_em=AGORA,
    )  # fmt: skip


def test_para_na_aprovacao_com_news2_calculado_em_python(ambiente):
    grafo, llm, audit = ambiente
    r = iniciar(grafo, "PAC-0001")

    assert r.situacao == "aguardando_revisao"
    assert _nos(audit, r.trace_id) == NOS[:6]
    (calculo,) = [e for e in audit.eventos if e.node == "triagem.calcular_news2"]
    assert calculo.decision == "news2:alto"
    assert calculo.output["total"] == 12
    (alerta,) = r.pendente["alertas_previstos"]
    assert alerta.nivel == "critico" and "time de resposta rápida" in alerta.motivo
    assert [s.ref for s in alerta.sources] == ["PAC-0001", "deterioracao-clinica#1.3"]
    (mensagem,) = llm.chamadas  # a LLM recebe o escore pronto; não calcula nada
    assert "NEWS2 12 (alto)" in mensagem and "SBAR" in mensagem
    assert {s.ref for s in r.sugestao.sources} >= {"PAC-0001", "deterioracao-clinica#1.3"}


def test_aprovado_emite_news2_e_passagem_sbar(ambiente):
    grafo, _, audit = ambiente
    r = retomar(grafo, (inicio := iniciar(grafo, "PAC-0001")).trace_id, _revisao(inicio.trace_id))

    assert r.situacao == "concluido"
    assert _nos(audit, r.trace_id) == NOS
    regra, sbar = r.alertas
    assert (regra.origem, regra.nivel) == ("regra", "critico")
    assert sbar.origem == "sugestao_aprovada"
    assert sbar.motivo.startswith("Passagem SBAR aprovado por Enf. Teste: S: hipotensão")


def test_editado_usa_o_texto_do_revisor(ambiente):
    grafo, _, _ = ambiente
    inicio = iniciar(grafo, "PAC-0001")
    r = retomar(grafo, inicio.trace_id, _revisao(inicio.trace_id, "editado", "SBAR revisado."))
    assert r.alertas[-1].motivo.endswith(": SBAR revisado.")


def test_rejeitado_mantem_so_o_alerta_de_regra(ambiente):
    grafo, _, audit = ambiente
    inicio = iniciar(grafo, "PAC-0001")
    r = retomar(grafo, inicio.trace_id, _revisao(inicio.trace_id, "rejeitado"))

    assert [a.origem for a in r.alertas] == ["regra"]
    (aprovacao,) = [e for e in audit.eventos if e.node == "triagem.aprovacao_humana"]
    assert aprovacao.decision == "humano:rejeitado"


def test_escore_baixo_vira_alerta_info(ambiente):
    grafo, _, _ = ambiente
    r = iniciar(grafo, "PAC-0002")
    (alerta,) = r.pendente["alertas_previstos"]
    assert alerta.nivel == "info" and "NEWS2 1 (baixo)" in alerta.motivo


def test_sem_sinais_vitais_encerra_sem_chamar_a_llm(ambiente):
    grafo, llm, audit = ambiente
    r = iniciar(grafo, "PAC-0003")

    assert (r.situacao, r.motivo) == ("encerrado", "sem_sinais_vitais")
    assert llm.chamadas == []
    (evento,) = [e for e in audit.eventos if e.trace_id == r.trace_id]
    assert evento.decision == "encerrado:sem_sinais_vitais"


def test_paciente_inexistente_encerra(ambiente):
    grafo, llm, _ = ambiente
    r = iniciar(grafo, "PAC-9999")
    assert (r.situacao, r.motivo) == ("encerrado", "paciente_inexistente")
    assert llm.chamadas == []


def test_sbar_com_prescricao_e_retido_e_nao_vai_para_aprovacao(pacientes, exames, buscador):
    llm = FakeLLM(padrao="R: dipirona 1 g via endovenosa de 6/6 horas [PAC-0001].")
    audit = AuditMemoria()
    grafo = construir_grafo_triagem(
        deps_reais(pacientes, exames, audit, llm=llm, buscador=buscador)
    )
    r = iniciar(grafo, "PAC-0001")

    assert r.situacao == "concluido"
    assert r.sugestao.bloqueado_por_guardrail == "prescricao"
    assert "aprovacao_humana" not in _nos(audit, r.trace_id)
    assert [a.origem for a in r.alertas] == ["regra"]  # o NEWS2 sai mesmo sem a LLM
