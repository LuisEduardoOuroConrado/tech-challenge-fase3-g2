"""Testes de fumaça do esqueleto: o pacote importa, os módulos existem e a CLI responde."""

import importlib

import pytest
from typer.testing import CliRunner

import medassist
from medassist.cli import MODULOS, app

runner = CliRunner()


def test_versao_definida():
    assert medassist.__version__ == "0.1.0"


@pytest.mark.parametrize("nome", [m[0] for m in MODULOS] + ["assistant.tools"])
def test_modulo_importa_e_tem_docstring(nome):
    modulo = importlib.import_module(f"medassist.{nome}")
    assert modulo.__doc__ and modulo.__doc__.strip()


def test_cli_version():
    resultado = runner.invoke(app, ["--version"])
    assert resultado.exit_code == 0
    assert medassist.__version__ in resultado.output


def test_cli_info_lista_os_modulos():
    resultado = runner.invoke(app, ["info"])
    assert resultado.exit_code == 0
    for nome, _, quem in MODULOS:
        assert nome in resultado.output
        assert quem in resultado.output
