"""Fluxo LangGraph ``paciente_recebido`` com dublês da parte D (critérios S1 da spec 04)."""

import pytest
from dubles import (
    AGORA,
    AuditMemoria,
    BuscadorFixo,
    RepositorioMemoria,
    ResponderFalso,
    verificar_saida_falso,
)

from medassist.domain import HumanReview, novo_trace_id
from medassist.flows.alertas import regra_do_alerta
from medassist.flows.paciente_recebido import (
    DependenciasFluxo,
    construir_grafo,
    iniciar,
    retomar,
)

NOS_COM_APROVACAO = [
    "carregar_paciente",
    "verificar_exames_pendentes",
    "buscar_protocolos",
    "sugerir_conduta",
    "guardrails",
    "aprovacao_humana",
    "emitir_alertas",
]


@pytest.fixture
def ambiente(pacientes, exames):
    responder = ResponderFalso()
    audit = AuditMemoria()
    deps = DependenciasFluxo(
        repo=RepositorioMemoria(pacientes, exames),
        buscador=BuscadorFixo(),
        responder=responder,
        verificar_saida=verificar_saida_falso,
        audit=audit,
        relogio=lambda: AGORA,
    )
    return construir_grafo(deps), responder, audit


def _revisao(trace_id, decisao="aprovado", texto_final=None):
    return HumanReview(
        trace_id=trace_id,
        revisor="Dra. Teste (CRM fictício)",
        decisao=decisao,
        texto_final=texto_final,
        decidido_em=AGORA,
    )


def test_para_na_aprovacao_com_sugestao_fontes_e_alertas_previstos(ambiente):
    grafo, responder, audit = ambiente
    r = iniciar(grafo, "PAC-0001")

    assert r.situacao == "aguardando_revisao"
    assert r.sugestao is not None and r.sugestao.sources[0].ref == "sepse#2.1"
    assert r.pendente["trace_id"] == r.trace_id
    assert {e.id for e in r.pendente["exames_pendentes"]} == {"EXA-00001", "EXA-00002"}
    assert "exame_critico" in {regra_do_alerta(a) for a in r.pendente["alertas_previstos"]}
    assert responder.chamadas[0]["modo"] == "conduta"
    assert audit.nos(r.trace_id) == NOS_COM_APROVACAO[:5]


def test_aprovado_emite_alertas_de_regra_e_da_conduta(ambiente):
    grafo, _, audit = ambiente
    r = iniciar(grafo, "PAC-0001")
    final = retomar(grafo, r.trace_id, _revisao(r.trace_id))

    assert final.situacao == "concluido"
    conduta = [a for a in final.alertas if a.origem == "sugestao_aprovada"]
    regras = [a for a in final.alertas if a.origem == "regra"]
    assert len(conduta) == 1 and conduta[0].nivel == "info"
    assert conduta[0].sources[0].ref == "sepse#2.1"
    assert len(regras) == 7  # 1 crítico + 2 pendentes atrasados + 4 sinais vitais
    assert audit.nos(r.trace_id) == NOS_COM_APROVACAO


def test_editado_usa_texto_do_medico(ambiente):
    grafo, _, _ = ambiente
    r = iniciar(grafo, "PAC-0001")
    texto = "Ceftriaxona 2 g EV 24/24h após hemoculturas."  # prescrição validada pelo médico
    final = retomar(grafo, r.trace_id, _revisao(r.trace_id, "editado", texto))

    (conduta,) = [a for a in final.alertas if a.origem == "sugestao_aprovada"]
    assert texto in conduta.motivo


def test_rejeitado_emite_so_alertas_de_regra(ambiente):
    grafo, _, _ = ambiente
    r = iniciar(grafo, "PAC-0001")
    final = retomar(grafo, r.trace_id, _revisao(r.trace_id, "rejeitado"))

    assert final.situacao == "concluido"
    assert final.alertas and all(a.origem == "regra" for a in final.alertas)


def test_trace_id_diferente_e_recusado_e_grafo_continua_parado(ambiente):
    grafo, _, _ = ambiente
    r = iniciar(grafo, "PAC-0001")

    with pytest.raises(ValueError, match="não serve"):
        retomar(grafo, r.trace_id, _revisao(novo_trace_id()))

    # o grafo segue parado e aceita a revisão certa depois
    final = retomar(grafo, r.trace_id, _revisao(r.trace_id))
    assert final.situacao == "concluido"


def test_retomar_execucao_que_nao_esta_parada(ambiente):
    grafo, _, _ = ambiente
    r = iniciar(grafo, "PAC-0001")
    retomar(grafo, r.trace_id, _revisao(r.trace_id))
    with pytest.raises(ValueError, match="não está aguardando"):
        retomar(grafo, r.trace_id, _revisao(r.trace_id))


def test_paciente_inexistente_encerra_sem_chamar_a_llm(ambiente):
    grafo, responder, audit = ambiente
    r = iniciar(grafo, "PAC-9999")

    assert r.situacao == "encerrado" and r.motivo == "paciente_inexistente"
    assert responder.chamadas == []
    (evento,) = audit.eventos
    assert evento.decision == "encerrado:paciente_inexistente"


def test_sugestao_bloqueada_pula_aprovacao_e_emite_alertas_de_regra(pacientes, exames):
    audit = AuditMemoria()
    deps = DependenciasFluxo(
        repo=RepositorioMemoria(pacientes, exames),
        buscador=BuscadorFixo(),
        responder=ResponderFalso(texto="Texto de reserva.", bloqueado_por_guardrail="prescricao"),
        verificar_saida=verificar_saida_falso,
        audit=audit,
        relogio=lambda: AGORA,
    )
    grafo = construir_grafo(deps)
    r = iniciar(grafo, "PAC-0001")

    assert r.situacao == "concluido"
    assert r.alertas and all(a.origem == "regra" for a in r.alertas)
    assert "aprovacao_humana" not in audit.nos(r.trace_id)
    guardrail = next(e for e in audit.eventos if e.node.endswith("guardrails"))
    assert guardrail.decision == "guardrail:bloqueado:prescricao"


def test_guardrail_do_fluxo_segura_o_que_escapou(pacientes, exames):
    audit = AuditMemoria()
    deps = DependenciasFluxo(
        repo=RepositorioMemoria(pacientes, exames),
        buscador=BuscadorFixo(),
        responder=ResponderFalso(texto="PRESCREVO amoxicilina [sepse#2.1]."),
        verificar_saida=verificar_saida_falso,
        audit=audit,
        relogio=lambda: AGORA,
    )
    r = iniciar(construir_grafo(deps), "PAC-0001")

    assert r.situacao == "concluido"
    assert r.sugestao.bloqueado_por_guardrail == "prescricao"
    assert "PRESCREVO" not in r.sugestao.texto and r.sugestao.sem_evidencia
    assert not any(a.origem == "sugestao_aprovada" for a in r.alertas)


def test_todo_evento_tem_o_trace_id_e_aprovacao_grava_um_evento(ambiente):
    grafo, _, audit = ambiente
    r = iniciar(grafo, "PAC-0001")
    retomar(grafo, r.trace_id, _revisao(r.trace_id, "editado", "Conduta ajustada."))

    assert {e.trace_id for e in audit.eventos} == {r.trace_id}
    (aprovacao,) = [e for e in audit.eventos if e.node.endswith("aprovacao_humana")]
    assert aprovacao.decision == "humano:editado"
    assert aprovacao.input["revisor"] == "Dra. Teste (CRM fictício)"


def test_erro_no_no_gera_evento_de_erro(pacientes, exames):
    class BuscadorQuebrado:
        def buscar(self, consulta, k=4):
            raise RuntimeError("índice indisponível")

    audit = AuditMemoria()
    deps = DependenciasFluxo(
        repo=RepositorioMemoria(pacientes, exames),
        buscador=BuscadorQuebrado(),
        responder=ResponderFalso(),
        verificar_saida=verificar_saida_falso,
        audit=audit,
        relogio=lambda: AGORA,
    )
    with pytest.raises(RuntimeError):
        iniciar(construir_grafo(deps), "PAC-0001")
    assert audit.eventos[-1].decision == "erro:RuntimeError"


def test_execucoes_independentes_por_trace_id(ambiente):
    grafo, _, _ = ambiente
    a = iniciar(grafo, "PAC-0001")
    b = iniciar(grafo, "PAC-0002")
    assert a.trace_id != b.trace_id
    final_b = retomar(grafo, b.trace_id, _revisao(b.trace_id, "rejeitado"))
    assert final_b.situacao == "concluido"
    # a primeira execução segue parada
    assert grafo.get_state({"configurable": {"thread_id": a.trace_id}}).next == (
        "aprovacao_humana",
    )
