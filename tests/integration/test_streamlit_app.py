"""App Streamlit com ``AppTest`` (spec 04, seção 3): fluxo com aprovação, chat e audit log."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from medassist.safety.audit import AuditLogger  # noqa: E402

RAIZ = Path(__file__).parents[2]
APP = RAIZ / "src" / "medassist" / "app" / "streamlit_app.py"
PROTOCOLOS = RAIZ / "data" / "protocolos"


@pytest.fixture
def ambiente(base_hospital, tmp_path, monkeypatch):
    audit = tmp_path / "audit.jsonl"
    monkeypatch.setenv("MEDASSIST_LLM", "fake")
    monkeypatch.setenv("MEDASSIST_BASE", str(base_hospital))
    monkeypatch.setenv("MEDASSIST_PROTOCOLOS", str(PROTOCOLOS))
    monkeypatch.setenv("MEDASSIST_AUDIT", str(audit))
    monkeypatch.setenv("MEDASSIST_AGORA", "2026-12-01T15:00-03:00")
    return AuditLogger(audit)


def _abrir() -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def _iniciar_fluxo(at: AppTest) -> AppTest:
    (botao,) = [b for b in at.button if b.label == "Iniciar fluxo"]
    botao.click().run()
    assert not at.exception, at.exception
    return at


def _decidir(at: AppTest, decisao: str, texto_final: str = "") -> AppTest:
    (radio,) = [r for r in at.radio if r.label == "Decisão"]
    radio.set_value(decisao)
    (conduta,) = [t for t in at.text_area if t.label.startswith("Texto final")]
    conduta.set_value(texto_final)
    (enviar,) = [b for b in at.button if b.label == "Registrar decisão"]
    enviar.click().run()
    assert not at.exception, at.exception
    return at


def _textos(at: AppTest) -> str:
    partes = [m.value for m in at.markdown] + [c.value for c in at.caption]
    partes += [e.value for e in at.error] + [s.value for s in at.success]
    partes += [i.value for i in at.info] + [w.value for w in at.warning]
    return "\n".join(str(p) for p in partes)


def test_app_abre_com_os_pacientes_da_base(ambiente):
    at = _abrir()
    assert at.title[0].value.startswith("medassist")
    (paciente,) = [s for s in at.selectbox if s.label == "Paciente"]
    assert len(paciente.options) == 50
    assert paciente.value == "PAC-0001"
    assert "50 pacientes" in _textos(at)


def test_fluxo_para_no_interrupt_e_mostra_sugestao_com_fontes(ambiente):
    at = _iniciar_fluxo(_abrir())
    textos = _textos(at)
    assert "aguardando aprovação" in textos
    assert "[PAC-0001]" in textos  # fonte citada pelo FakeLLM
    assert [b for b in at.button if b.label == "Registrar decisão"]


@pytest.mark.parametrize(
    ("rotulo", "decisao", "texto"),
    [
        ("Aprovar", "aprovado", ""),
        ("Editar", "editado", "Colher lactato e hemoculturas agora."),
        ("Rejeitar", "rejeitado", ""),
    ],
)
def test_decisao_pelo_formulario_conclui_o_fluxo(ambiente, rotulo, decisao, texto):
    at = _decidir(_iniciar_fluxo(_abrir()), rotulo, texto)

    assert "Fluxo concluído." in _textos(at)
    eventos = ambiente.eventos()
    (aprovacao,) = [e for e in eventos if e.node == "paciente_recebido.aprovacao_humana"]
    assert aprovacao.decision == f"humano:{decisao}"
    assert eventos[-1].node == "paciente_recebido.emitir_alertas"
    if decisao == "editado":
        assert aprovacao.output["texto_final"] == texto


def test_editar_sem_conduta_final_nao_retoma(ambiente):
    at = _decidir(_iniciar_fluxo(_abrir()), "Editar", "")

    assert any("Decisão inválida" in e.value for e in at.error)
    assert not [e for e in ambiente.eventos() if e.node.endswith("aprovacao_humana")]
    assert [b for b in at.button if b.label == "Registrar decisão"]  # continua aguardando


def test_pergunta_no_chat_mostra_resposta_com_fontes(ambiente):
    at = _abrir()
    (contexto,) = [s for s in at.selectbox if s.label == "Paciente (opcional)"]
    contexto.select("PAC-0001")
    at.chat_input[0].set_value("Quais exames estão pendentes?").run()
    assert not at.exception, at.exception

    textos = _textos(at)
    assert "Resposta simulada pelo FakeLLM" in textos
    assert "[PAC-0001]" in textos
    assert [e for e in ambiente.eventos() if e.node == "assistente.gerar"]


def test_aba_de_log_mostra_os_nos_da_execucao(ambiente):
    at = _decidir(_iniciar_fluxo(_abrir()), "Aprovar")
    at.run()

    (execucao,) = [s for s in at.selectbox if s.label == "Execução"]
    (rotulo,) = execucao.options  # só uma execução no log
    assert "paciente_recebido · PAC-0001 · humano:aprovado" in rotulo
    assert execucao.value.startswith(rotulo[-8:])
    titulos = [e.label for e in at.expander]
    assert any(
        t.startswith("paciente_recebido.aprovacao_humana · humano:aprovado") for t in titulos
    )
    assert any(t.startswith("assistente.gerar") for t in titulos)


def test_base_inexistente_mostra_orientacao(ambiente, tmp_path, monkeypatch):
    monkeypatch.setenv("MEDASSIST_BASE", str(tmp_path / "nada.db"))
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()

    assert not at.exception
    assert any("medassist dados base" in i.value for i in at.info)


def test_comando_app_chama_streamlit_run(monkeypatch):
    import subprocess

    from typer.testing import CliRunner

    from medassist.cli import app

    chamadas = []

    def falso(comando, env, check):
        chamadas.append((comando, env))
        return subprocess.CompletedProcess(comando, 0)

    monkeypatch.setattr(subprocess, "run", falso)
    resultado = CliRunner().invoke(app, ["app", "--agora", "2026-12-01T15:00-03:00"])

    assert resultado.exit_code == 0, resultado.output
    ((comando, env),) = chamadas
    assert comando[1:4] == ["-m", "streamlit", "run"]
    assert comando[4].endswith("streamlit_app.py") and Path(comando[4]).is_file()
    assert env["MEDASSIST_AGORA"] == "2026-12-01T15:00-03:00"


def test_comando_app_recusa_relogio_sem_fuso():
    from typer.testing import CliRunner

    from medassist.cli import app

    resultado = CliRunner().invoke(app, ["app", "--agora", "2026-12-01T15:00"])
    assert resultado.exit_code == 2


def test_fluxo_de_triagem_pelo_app(ambiente):
    at = _abrir()
    (fluxo,) = [r for r in at.radio if r.label == "Fluxo"]
    fluxo.set_value("triagem").run()
    at = _iniciar_fluxo(at)
    assert "Passagem de caso SBAR — aguardando aprovação" in _textos(at)

    at = _decidir(at, "Aprovar")
    assert "Fluxo concluído." in _textos(at)
    nos = [e.node for e in ambiente.eventos()]
    assert "triagem.calcular_news2" in nos and nos[-1] == "triagem.emitir_alertas"
