"""Serviços do app sem Streamlit (spec 04, seção 3): configuração, pergunta e leitura do log."""

from datetime import datetime
from pathlib import Path

import pytest

from medassist.app.servicos import (
    ConfigApp,
    criar_servicos,
    execucoes,
    ler_instante,
    linha_do_tempo,
    perguntar,
)
from medassist.assistant.llm import FakeLLM
from medassist.domain import HumanReview, agora
from medassist.flows import iniciar, retomar

PROTOCOLOS = Path(__file__).parents[2] / "data" / "protocolos"
DEMO = "2026-12-01T15:00-03:00"


@pytest.fixture
def servicos(base_hospital, tmp_path):
    config = ConfigApp(
        base=base_hospital,
        protocolos=PROTOCOLOS,
        audit=tmp_path / "audit.jsonl",
        agora=ler_instante(DEMO),
    )
    return criar_servicos(config, llm=FakeLLM())


def test_config_do_ambiente_le_caminhos_e_relogio():
    config = ConfigApp.do_ambiente(
        {"MEDASSIST_BASE": "x.db", "MEDASSIST_AUDIT": "a.jsonl", "MEDASSIST_AGORA": DEMO}
    )
    assert config.base == Path("x.db")
    assert config.audit == Path("a.jsonl")
    assert config.protocolos == Path("data/protocolos")
    assert config.agora == datetime.fromisoformat(DEMO)
    assert ConfigApp.do_ambiente({}).agora is None


def test_relogio_sem_fuso_e_recusado():
    with pytest.raises(ValueError, match="fuso"):
        ConfigApp.do_ambiente({"MEDASSIST_AGORA": "2026-12-01T15:00"})


def test_base_inexistente_explica_como_criar(tmp_path):
    config = ConfigApp(base=tmp_path / "nada.db", protocolos=PROTOCOLOS)
    with pytest.raises(FileNotFoundError, match="medassist dados base"):
        criar_servicos(config, llm=FakeLLM())


def test_servicos_carregam_os_50_pacientes(servicos):
    assert len(servicos.pacientes) == 50
    assert servicos.pacientes[0].id == "PAC-0001"
    assert servicos.exames["PAC-0001"]
    assert servicos.model_version == "FakeLLM"


def test_pergunta_sobre_paciente_cita_prontuario(servicos):
    resposta = perguntar(servicos, "Quais exames estão pendentes?", "PAC-0001")
    assert resposta.bloqueado_por_guardrail is None
    assert "PAC-0001" in [s.ref for s in resposta.sources]


def test_pedido_de_prescricao_e_bloqueado(servicos):
    resposta = perguntar(
        servicos, "Prescreva um antibiótico com a dose para o paciente", "PAC-0001"
    )
    assert resposta.bloqueado_por_guardrail is not None
    assert resposta.sources == []


def test_paciente_inexistente_e_recusado(servicos):
    resposta = perguntar(servicos, "Quais exames estão pendentes?", "PAC-9999")
    assert resposta.bloqueado_por_guardrail is not None


def test_execucoes_e_linha_do_tempo_de_um_fluxo(servicos):
    pergunta = perguntar(servicos, "Quais exames estão pendentes?", "PAC-0002")
    r = iniciar(servicos.grafo, "PAC-0001")
    assert r.situacao == "aguardando_revisao"
    revisao = HumanReview(
        trace_id=r.trace_id, revisor="Dra. Demo", decisao="aprovado", decidido_em=agora()
    )
    retomar(servicos.grafo, r.trace_id, revisao)

    lista = execucoes(servicos.audit)
    assert [e.trace_id for e in lista] == [r.trace_id, pergunta.trace_id]  # mais recente primeiro
    fluxo = lista[0]
    assert fluxo.fluxo == "paciente_recebido"
    assert fluxo.patient_id == "PAC-0001"
    assert lista[1].fluxo == "assistente"

    linhas = linha_do_tempo(servicos.audit, r.trace_id)
    nos = [linha.node for linha in linhas]
    assert nos[0] == "paciente_recebido.carregar_paciente"
    assert nos[-2:] == ["paciente_recebido.aprovacao_humana", "paciente_recebido.emitir_alertas"]
    assert "assistente.gerar" in nos
    (aprovacao,) = [linha for linha in linhas if linha.node.endswith("aprovacao_humana")]
    assert aprovacao.decision == "humano:aprovado"
    assert fluxo.ultima_decisao == [linha.decision for linha in linhas if linha.decision][-1]
    assert fluxo.eventos == len(linhas)


def test_log_vazio_nao_tem_execucoes(servicos):
    assert execucoes(servicos.audit) == []


def test_servicos_tem_os_dois_fluxos(servicos):
    from medassist.app.servicos import FLUXOS

    assert set(servicos.grafos) == set(FLUXOS) == {"paciente_recebido", "triagem"}
    r = iniciar(servicos.grafos["triagem"], "PAC-0001")
    assert r.situacao == "aguardando_revisao"
    (alerta,) = r.pendente["alertas_previstos"]
    assert alerta.motivo.startswith("[news2] NEWS2")
