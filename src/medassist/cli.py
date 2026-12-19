"""CLI do medassist. Os comandos de cada módulo entram aqui conforme forem ficando prontos."""

import importlib
import sys
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from medassist import __version__

app = typer.Typer(help="Assistente médico — Tech Challenge Fase 3, G2.", no_args_is_help=True)
console = Console()

# (módulo, parte do grupo, responsável)
MODULOS = [
    ("domain", "A", "Conrado"),
    ("flows", "A", "Conrado"),
    ("app", "A", "Conrado"),
    ("data_pipeline", "B", "Conrado"),
    ("finetune", "C", "Pedro"),
    ("evaluation", "C", "Pedro"),
    ("assistant", "D", "Rodrigo"),
    ("safety", "D", "Rodrigo"),
]


def _versao(valor: bool) -> None:
    if valor:
        console.print(f"medassist {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-V", callback=_versao, is_eager=True, help="Mostra a versão e sai."
    ),
) -> None:
    """Assistente médico — Tech Challenge Fase 3, G2."""
    # O console do Windows (cp1252) não tem "≥" nem "–" dos alertas: sem isto o comando quebra.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


@app.command()
def info() -> None:
    """Lista os módulos do pacote e quem é responsável por cada um."""
    tabela = Table(title=f"medassist {__version__}")
    tabela.add_column("Módulo")
    tabela.add_column("Parte")
    tabela.add_column("Responsável")
    tabela.add_column("Descrição")
    for nome, parte, quem in MODULOS:
        doc = (importlib.import_module(f"medassist.{nome}").__doc__ or "").strip()
        resumo = doc.splitlines()[0].removesuffix(f" Parte {parte}.") if doc else ""
        tabela.add_row(nome, parte, quem, resumo)
    console.print(tabela)


# O fluxo lê o prontuário de data/hospital.db (base da parte B, RepositorioSQLite da parte D, só
# leitura) e busca nos protocolos com o BM25 da parte D (ADR 0004). --pacientes e --exames trocam a
# base por arquivos JSON no formato de data/processed/ (testes e demonstração sem a base).
BASE_PADRAO = Path("data/hospital.db")
PROTOCOLOS_PADRAO = Path("data/protocolos")
DECISOES = ("aprovado", "editado", "rejeitado")
GRAFOS = ("paciente_recebido", "triagem")
AUDIT_PADRAO = Path("logs/audit.jsonl")


@app.command()
def fluxo(
    patient_id: str = typer.Argument(..., help="Código do paciente, ex.: PAC-0001."),
    grafo_nome: str = typer.Option(
        "paciente_recebido",
        "--grafo",
        help="paciente_recebido (conduta inicial) ou triagem (NEWS2 + passagem SBAR).",
    ),
    base: Annotated[
        Path, typer.Option(help="Base SQLite do prontuário (crie com `medassist dados base`).")
    ] = BASE_PADRAO,
    pacientes: Annotated[
        Path | None, typer.Option(help="JSON de pacientes, no lugar da base (exige --exames).")
    ] = None,
    exames: Annotated[
        Path | None, typer.Option(help="JSON de exames, no lugar da base (exige --pacientes).")
    ] = None,
    protocolos: Annotated[
        Path, typer.Option(help="Pasta dos protocolos em Markdown, indexados com BM25.")
    ] = PROTOCOLOS_PADRAO,
    audit: Annotated[Path, typer.Option(help="Arquivo do audit log (JSONL).")] = AUDIT_PADRAO,
    decisao: str | None = typer.Option(
        None, help="aprovado, editado ou rejeitado; sem ela, a decisão é perguntada."
    ),
    revisor: str | None = typer.Option(None, help="Quem revisa (fictício na demo)."),
    agora_em: str | None = typer.Option(
        None,
        "--agora",
        help="Instante de referência dos alertas, ISO com fuso (ex.: 2026-12-01T15:00-03:00). "
        "Sem ele, o relógio atual: os dados sintéticos são de dez/2026.",
    ),
    texto_final: str | None = typer.Option(None, help="Conduta reescrita, se 'editado'."),
) -> None:
    """Roda um fluxo de ponta a ponta, com a aprovação humana no terminal.

    O LLM vem de MEDASSIST_LLM (fake por padrão; ollama usa o modelo ajustado).
    """
    from medassist.assistant.rag import indexar_protocolos
    from medassist.assistant.tools.prontuario import RepositorioMemoria, RepositorioSQLite
    from medassist.domain import HumanReview, agora
    from medassist.flows import (
        construir_grafo,
        construir_grafo_triagem,
        iniciar,
        montar_dependencias,
        retomar,
    )
    from medassist.safety.audit import AuditLogger

    if grafo_nome not in GRAFOS:
        raise typer.BadParameter(f"use um de {GRAFOS}", param_hint="--grafo")
    if decisao is not None and decisao not in DECISOES:
        raise typer.BadParameter(f"use um de {DECISOES}", param_hint="--decisao")
    if (pacientes is None) != (exames is None):
        raise typer.BadParameter("use --pacientes e --exames juntos", param_hint="--pacientes")
    if pacientes is not None and exames is not None:
        for caminho, opcao in ((pacientes, "--pacientes"), (exames, "--exames")):
            if not caminho.is_file():
                raise typer.BadParameter(f"arquivo não encontrado: {caminho}", param_hint=opcao)
        repo = RepositorioMemoria.de_json(pacientes, exames)
    elif base.is_file():
        repo = RepositorioSQLite(base)
    else:
        raise typer.BadParameter(
            f"base não encontrada: {base}; crie com `medassist dados base`", param_hint="--base"
        )
    if not protocolos.is_dir():
        raise typer.BadParameter(f"pasta não encontrada: {protocolos}", param_hint="--protocolos")
    relogio = agora
    if agora_em is not None:
        try:
            instante = datetime.fromisoformat(agora_em)
        except ValueError as erro:
            raise typer.BadParameter(str(erro), param_hint="--agora") from erro
        if instante.tzinfo is None:
            raise typer.BadParameter("informe o fuso, ex.: -03:00", param_hint="--agora")
        relogio = lambda: instante  # noqa: E731

    deps = montar_dependencias(
        repo=repo,
        buscador=indexar_protocolos(protocolos),
        audit=AuditLogger(audit),
        relogio=relogio,
    )
    grafo = (construir_grafo_triagem if grafo_nome == "triagem" else construir_grafo)(deps)
    r = iniciar(grafo, patient_id)
    console.print(f"[bold]trace_id[/bold] {r.trace_id}")

    if r.situacao == "encerrado":
        console.print(f"[red]Fluxo encerrado:[/red] {escape(r.motivo or '')}")
        raise typer.Exit(1)

    if r.situacao == "aguardando_revisao":
        _mostrar_pendente(r.pendente)
        while decisao not in DECISOES:
            decisao = typer.prompt(f"Decisão ({'/'.join(DECISOES)})").strip().lower()
        revisor = revisor or typer.prompt("Revisor")
        if decisao == "editado" and not texto_final:
            texto_final = typer.prompt("Conduta final")
        revisao = HumanReview(
            trace_id=r.trace_id,
            revisor=revisor,
            decisao=decisao,
            texto_final=texto_final if decisao == "editado" else None,
            decidido_em=agora(),
        )
        r = retomar(grafo, r.trace_id, revisao)
    else:
        console.print("[yellow]Sugestão retida pelo guardrail; sem aprovação humana.[/yellow]")
        if r.sugestao is not None:
            console.print(escape(r.sugestao.texto))

    _mostrar_alertas(r.alertas)
    console.print(f"Audit log: {audit} (filtre por trace_id {r.trace_id})")


def _mostrar_pendente(pendente) -> None:
    sugestao = pendente["sugestao"]
    console.rule(f"Sugestão para {pendente['patient_id']} — aguardando aprovação")
    console.print(escape(sugestao.texto))
    fontes = Table("Fonte", "Tipo", "Trecho", title="Fontes citadas")
    for s in sugestao.sources:
        fontes.add_row(escape(s.ref), s.tipo, escape(s.trecho))
    console.print(fontes if sugestao.sources else "[yellow]Sem evidência citada.[/yellow]")
    pendentes = ", ".join(e.tipo for e in pendente["exames_pendentes"]) or "nenhum"
    console.print(f"Exames pendentes: {pendentes}")
    _mostrar_alertas(pendente["alertas_previstos"], titulo="Alertas previstos")


def _mostrar_alertas(alertas, titulo: str = "Alertas emitidos") -> None:
    tabela = Table("Nível", "Origem", "Motivo", title=titulo)
    for a in alertas:
        tabela.add_row(a.nivel, a.origem, escape(a.motivo))
    console.print(tabela)


# ---------------------------------------------------------------- app (spec 04, seção 3)

APP_STREAMLIT = Path(__file__).parent / "app" / "streamlit_app.py"


@app.command("app")
def abrir_app(
    agora_em: str | None = typer.Option(
        None,
        "--agora",
        help="Relógio fixo da demonstração, ISO com fuso (vira MEDASSIST_AGORA).",
    ),
    porta: int = typer.Option(8501, help="Porta do servidor do Streamlit."),
) -> None:
    """Abre o app Streamlit: fluxo com aprovação humana, perguntas e audit log.

    Caminhos e modelo vêm do ambiente: MEDASSIST_BASE, MEDASSIST_PROTOCOLOS, MEDASSIST_AUDIT e
    MEDASSIST_LLM. Precisa do extra [app] (streamlit).
    """
    import importlib.util
    import os
    import subprocess

    if importlib.util.find_spec("streamlit") is None:
        console.print('[red]Streamlit não instalado:[/red] python -m pip install -e ".[app]"')
        raise typer.Exit(1)
    ambiente = dict(os.environ)
    if agora_em is not None:
        from medassist.app.servicos import ler_instante

        try:
            ler_instante(agora_em)
        except ValueError as erro:
            raise typer.BadParameter(str(erro), param_hint="--agora") from erro
        ambiente["MEDASSIST_AGORA"] = agora_em
    comando = [sys.executable, "-m", "streamlit", "run", str(APP_STREAMLIT)]
    comando += ["--server.port", str(porta)]
    raise typer.Exit(subprocess.run(comando, env=ambiente, check=False).returncode)


# ---------------------------------------------------------------- dados (parte B, spec 01)

dados_app = typer.Typer(
    help="Dados sintéticos: protocolos, prontuários, hospital.db e dataset SFT."
)
app.add_typer(dados_app, name="dados")


@dados_app.command("gerar")
def dados_gerar(
    raiz: Annotated[Path, typer.Option(help="Raiz do repositório.")] = Path("."),
) -> None:
    """Roda o pipeline inteiro (preprocess → anonymize → curate → split) e recria a base."""
    from medassist.data_pipeline.gerar import gerar_tudo

    r = gerar_tudo(raiz)
    tabela = Table("Item", "Quantidade", title="Dados gerados (seed fixa)")
    tabela.add_row("seções de protocolo", str(r.secoes))
    tabela.add_row("pacientes / exames", f"{r.pacientes} / {r.exames}")
    for split in ("train", "val", "test"):
        tabela.add_row(f"exemplos SFT · {split}", str(r.exemplos.get(split, 0)))
    rejeitados = ", ".join(f"{m}: {n}" for m, n in sorted(r.curadoria.rejeitados.items()))
    tabela.add_row("rejeitados na curadoria", rejeitados or "nenhum")
    console.print(tabela)
    console.print("Arquivos em data/processed/ e base em data/hospital.db.")


@dados_app.command("base")
def dados_base(
    raiz: Annotated[Path, typer.Option(help="Raiz do repositório.")] = Path("."),
) -> None:
    """Recria só data/hospital.db a partir de data/processed/ (sem gerar dados novos)."""
    from medassist.data_pipeline.gerar import recriar_base

    console.print(f"Base recriada: {recriar_base(raiz)}")
