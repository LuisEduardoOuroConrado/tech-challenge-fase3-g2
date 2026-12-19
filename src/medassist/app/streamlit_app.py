"""App Streamlit do medassist (spec 04, seção 3): fluxo com aprovação humana, perguntas e audit log.

Rode com ``medassist app`` (ou ``streamlit run src/medassist/app/streamlit_app.py``). Só desenha:
as regras ficam em ``servicos.py`` e nos módulos das partes A–D.
"""

from __future__ import annotations

import json
from datetime import datetime

import streamlit as st
from pydantic import ValidationError

from medassist.app.servicos import (
    FLUXOS,
    ConfigApp,
    Servicos,
    criar_servicos,
    execucoes,
    ler_instante,
    linha_do_tempo,
    perguntar,
)
from medassist.domain import Alert, AssistantAnswer, Exam, HumanReview, Patient, Source, agora
from medassist.flows import iniciar, retomar

RELOGIO_DEMO = "2026-12-01T15:00-03:00"  # os dados sintéticos são de 01/12/2026
DECISOES = {"Aprovar": "aprovado", "Editar": "editado", "Rejeitar": "rejeitado"}
NIVEIS = {"critico": "🔴 crítico", "atencao": "🟠 atenção", "info": "🔵 info"}


# ---------------------------------------------------------------- sessão


def _servicos(config: ConfigApp) -> Servicos:
    """Serviços da sessão; mudar a configuração (relógio) recria tudo e descarta o fluxo parado."""
    atual: Servicos | None = st.session_state.get("servicos")
    if atual is None or atual.config != config:
        st.session_state["servicos"] = criar_servicos(config)
        st.session_state.pop("fluxo", None)
    return st.session_state["servicos"]


def _config_da_barra(base: ConfigApp) -> ConfigApp | None:
    """Relógio escolhido na barra lateral sobre a configuração do ambiente."""
    fixo = st.sidebar.toggle(
        "Relógio fixo (demonstração)",
        value=base.agora is not None,
        help="Conta o atraso dos exames pendentes a partir deste instante, como o --agora da CLI.",
    )
    if not fixo:
        return ConfigApp(base=base.base, protocolos=base.protocolos, audit=base.audit)
    padrao = base.agora.isoformat() if base.agora else RELOGIO_DEMO
    texto = st.sidebar.text_input("Instante de referência (ISO com fuso)", value=padrao)
    try:
        instante = ler_instante(texto)
    except ValueError as erro:
        st.sidebar.error(f"Instante inválido: {erro}")
        return None
    return ConfigApp(base=base.base, protocolos=base.protocolos, audit=base.audit, agora=instante)


# ---------------------------------------------------------------- pedaços de tela


def _rotulo_paciente(p: Patient) -> str:
    return f"{p.id} · {p.idade} anos, {p.sexo} · {p.queixa_principal or 'sem queixa registrada'}"


def _lista(itens: list[str]) -> str:
    return ", ".join(itens) if itens else "nenhuma"


def _prontuario(p: Patient, exames: list[Exam]) -> None:
    col1, col2 = st.columns(2)
    col1.markdown(
        f"**Queixa:** {p.queixa_principal or 'não registrada'}  \n"
        f"**Comorbidades:** {_lista(p.comorbidades)}  \n"
        f"**Alergias:** {_lista(p.alergias)}  \n"
        f"**Medicamentos em uso:** {_lista(p.medicamentos_em_uso)}"
    )
    sv = p.sinais_vitais
    if sv is None:
        col2.markdown("**Sinais vitais:** não aferidos")
    else:
        medidas = {
            "PA (mmHg)": f"{sv.pa_sistolica}/{sv.pa_diastolica}"
            if sv.pa_sistolica is not None and sv.pa_diastolica is not None
            else None,
            "FC (bpm)": sv.fc,
            "FR (irpm)": sv.fr,
            "T (°C)": sv.temperatura,
            "SpO2 (%)": sv.spo2,
            "Glicemia (mg/dL)": sv.glicemia_capilar,
        }
        texto = "  \n".join(f"**{k}:** {v}" for k, v in medidas.items() if v is not None)
        col2.markdown(f"**Sinais vitais** ({sv.aferido_em:%d/%m %H:%M})  \n{texto}")
    if exames:
        st.dataframe(
            [
                {
                    "Exame": e.id,
                    "Tipo": e.tipo,
                    "Situação": e.status,
                    "Resultado": e.resultado or "—",
                    "Solicitado": f"{e.solicitado_em:%d/%m %H:%M}",
                }
                for e in exames
            ],
            hide_index=True,
            width="stretch",
        )


def _fontes(sources: list[Source]) -> None:
    if not sources:
        st.warning("Sem evidência: nenhuma fonte citada. Não use como afirmação.")
        return
    with st.expander(f"Fontes citadas ({len(sources)})", expanded=True):
        for s in sources:
            st.markdown(f"**[{s.ref}]** · {s.tipo}  \n{s.trecho}")


def _resposta(resposta: AssistantAnswer) -> None:
    if resposta.bloqueado_por_guardrail:
        st.error(f"Bloqueado pelo guardrail: `{resposta.bloqueado_por_guardrail}`")
    st.markdown(resposta.texto)
    if not resposta.bloqueado_por_guardrail:
        _fontes(resposta.sources)
    if resposta.requer_validacao_humana:
        st.info("Requer validação humana: é um rascunho, não uma conduta aprovada.")
    st.caption(f"trace_id {resposta.trace_id}")


def _alertas(alertas: list[Alert], titulo: str) -> None:
    st.markdown(f"**{titulo}**")
    if not alertas:
        st.caption("Nenhum.")
        return
    st.dataframe(
        [
            {"Nível": NIVEIS.get(a.nivel, a.nivel), "Origem": a.origem, "Motivo": a.motivo}
            for a in alertas
        ],
        hide_index=True,
        width="stretch",
    )


# ---------------------------------------------------------------- abas


PASSOS = {
    "paciente_recebido": "carregar paciente → exames pendentes → protocolos (BM25) → sugestão da "
    "LLM → guardrails → aprovação humana → alertas.",
    "triagem": "carregar paciente → exames → NEWS2 calculado em Python → protocolo de deterioração "
    "→ passagem SBAR redigida pela LLM → guardrails → aprovação humana → alertas.",
}


def _aba_fluxo(servicos: Servicos) -> None:
    nome = st.radio(
        "Fluxo", list(FLUXOS), format_func=lambda n: FLUXOS[n][0], horizontal=True, key="grafo"
    )
    st.caption(PASSOS[nome] + " Todo nó grava no audit log.")
    por_id = {p.id: p for p in servicos.pacientes}
    patient_id = st.selectbox(
        "Paciente", list(por_id), format_func=lambda i: _rotulo_paciente(por_id[i]), key="paciente"
    )
    paciente = por_id[patient_id]
    with st.expander("Prontuário e exames", expanded=False):
        _prontuario(paciente, servicos.exames.get(patient_id, []))

    if st.button("Iniciar fluxo", type="primary"):
        with st.spinner("Rodando o fluxo até a aprovação humana…"):
            st.session_state["fluxo"] = iniciar(servicos.grafos[nome], patient_id)
        st.session_state["fluxo_de"] = (nome, patient_id)
    # Trocar de fluxo ou de paciente esconde a execução anterior (o log dela fica no arquivo).
    fluxo = st.session_state.get("fluxo")
    if fluxo is None or st.session_state.get("fluxo_de") != (nome, patient_id):
        return

    st.caption(f"trace_id {fluxo.trace_id}")
    if fluxo.situacao == "encerrado":
        st.error(f"Fluxo encerrado: {fluxo.motivo}")
    elif fluxo.situacao == "aguardando_revisao":
        _revisao(servicos, nome, fluxo)
    else:
        sugestao = fluxo.sugestao
        if sugestao is not None and sugestao.bloqueado_por_guardrail:
            st.warning(
                f"Sugestão retida pelo guardrail (`{sugestao.bloqueado_por_guardrail}`); "
                "não foi para aprovação."
            )
        else:
            st.success("Fluxo concluído.")
        _alertas(fluxo.alertas, "Alertas emitidos")


def _revisao(servicos: Servicos, nome: str, fluxo) -> None:
    pendente = fluxo.pendente
    sugestao: AssistantAnswer = pendente["sugestao"]
    st.markdown(f"#### {FLUXOS[nome][1]} — aguardando aprovação")
    st.markdown(sugestao.texto)
    _fontes(sugestao.sources)
    pendentes = ", ".join(e.tipo for e in pendente["exames_pendentes"]) or "nenhum"
    st.markdown(f"**Exames pendentes:** {pendentes}")
    _alertas(pendente["alertas_previstos"], "Alertas previstos")

    with st.form("revisao"):
        revisor = st.text_input("Revisor (fictício na demo)", value="Dra. Demo")
        decisao = st.radio("Decisão", list(DECISOES), horizontal=True)
        texto_final = st.text_area(
            "Texto final (obrigatório ao editar)", value="", placeholder=sugestao.texto
        )
        comentario = st.text_input("Comentário (opcional)")
        enviado = st.form_submit_button("Registrar decisão")
    if not enviado:
        return
    try:
        revisao = HumanReview(
            trace_id=fluxo.trace_id,
            revisor=revisor,
            decisao=DECISOES[decisao],
            texto_final=texto_final if DECISOES[decisao] == "editado" else None,
            comentario=comentario or None,
            decidido_em=agora(),
        )
    except ValidationError as erro:
        st.error("Decisão inválida: " + "; ".join(e["msg"] for e in erro.errors()))
        return
    st.session_state["fluxo"] = retomar(servicos.grafos[nome], fluxo.trace_id, revisao)
    st.rerun()


def _aba_perguntar(servicos: Servicos) -> None:
    st.subheader("Perguntar ao assistente")
    st.caption(
        "Responde só com base no prontuário e nos protocolos, citando as fontes. Não prescreve: "
        "conduta sai como rascunho e só vale depois da aprovação no fluxo."
    )
    opcoes = ["—", *[p.id for p in servicos.pacientes]]
    contexto = st.selectbox("Paciente (opcional)", opcoes, key="paciente_chat")
    historico: list[tuple[str, str | None, AssistantAnswer]] = st.session_state.setdefault(
        "chat", []
    )
    for pergunta, pid, resposta in historico:
        with st.chat_message("user"):
            st.markdown(f"{pergunta}" + (f"  \n*paciente {pid}*" if pid else ""))
        with st.chat_message("assistant"):
            _resposta(resposta)
    pergunta = st.chat_input("Pergunte sobre um protocolo ou sobre o paciente escolhido")
    if pergunta and pergunta.strip():
        pid = None if contexto == "—" else contexto
        with st.spinner("Consultando prontuário e protocolos…"):
            resposta = perguntar(servicos, pergunta, pid)
        historico.append((pergunta, pid, resposta))
        st.rerun()


def _hora(instante: datetime) -> str:
    return f"{instante:%d/%m %H:%M:%S}"


def _aba_audit(servicos: Servicos) -> None:
    st.subheader("Audit log")
    st.caption(f"Arquivo {servicos.config.audit}: cada nó grava trace_id, entrada, saída e fontes.")
    lista = execucoes(servicos.audit)
    if not lista:
        st.info("Nenhuma execução gravada ainda.")
        return
    por_trace = {r.trace_id: r for r in lista}

    def rotulo(trace_id: str) -> str:
        r = por_trace[trace_id]
        quem = f" · {r.patient_id}" if r.patient_id else ""
        return f"{_hora(r.fim)} · {r.fluxo}{quem} · {r.ultima_decisao or '—'} · {trace_id[:8]}"

    trace_id = st.selectbox("Execução", list(por_trace), format_func=rotulo, key="trace")
    linhas = linha_do_tempo(servicos.audit, trace_id)
    st.caption(f"trace_id {trace_id} · {len(linhas)} eventos")
    st.dataframe(
        [
            {
                "Hora": _hora(linha.timestamp),
                "Nó": linha.node,
                "Decisão": linha.decision or "—",
                "Latência (ms)": round(linha.latency_ms, 1),
                "Fontes": ", ".join(linha.refs) or "—",
                "Modelo": linha.model_version or "—",
            }
            for linha in linhas
        ],
        hide_index=True,
        width="stretch",
    )
    for linha in linhas:
        with st.expander(f"{linha.node} · {linha.decision or '—'}"):
            st.code(
                json.dumps(
                    {"input": linha.input, "output": linha.output}, ensure_ascii=False, indent=2
                ),
                language="json",
            )


# ---------------------------------------------------------------- página


def main() -> None:
    st.set_page_config(page_title="medassist", page_icon="🩺", layout="wide")
    st.title("medassist — assistente médico")
    st.sidebar.warning(
        "Uso acadêmico (FIAP, Tech Challenge Fase 3). Dados 100% sintéticos; não substitui "
        "protocolo institucional nem avaliação médica. O assistente nunca prescreve sem "
        "validação humana."
    )
    try:
        ambiente = ConfigApp.do_ambiente()
    except ValueError as erro:
        st.error(f"MEDASSIST_AGORA inválido: {erro}")
        st.stop()
    config = _config_da_barra(ambiente)
    if config is None:
        st.stop()
    try:
        servicos = _servicos(config)
    except FileNotFoundError as erro:
        st.error(f"{erro}")
        st.info("Gere a base com `medassist dados base` (ou `medassist dados gerar`) e recarregue.")
        st.stop()
    st.sidebar.markdown(
        f"**Modelo:** `{servicos.model_version}`  \n"
        f"**Base:** `{servicos.config.base}` · {len(servicos.pacientes)} pacientes  \n"
        f"**Audit log:** `{servicos.config.audit}`"
    )

    fluxo, chat, log = st.tabs(["Fluxo do paciente", "Perguntar", "Audit log"])
    with fluxo:
        _aba_fluxo(servicos)
    with chat:
        _aba_perguntar(servicos)
    with log:
        _aba_audit(servicos)


main()
