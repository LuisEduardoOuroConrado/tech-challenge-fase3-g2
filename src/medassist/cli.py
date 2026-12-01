"""CLI do medassist. Os comandos de cada módulo entram aqui conforme forem ficando prontos."""

import importlib

import typer
from rich.console import Console
from rich.table import Table

from medassist import __version__

app = typer.Typer(help="Assistente médico — Tech Challenge Fase 3, G2.", no_args_is_help=True)
console = Console()

# (módulo, parte do grupo, responsável)
MODULOS = [
    ("domain", "A", "Conrado"),
    ("flows", "A", "Conrado"),
    ("app", "A", "Conrado"),
    ("data_pipeline", "B", "Beatriz"),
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
