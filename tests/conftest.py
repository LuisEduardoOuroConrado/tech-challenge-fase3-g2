"""Fixtures compartilhadas: dados sintéticos mínimos para cada parte testar sozinha."""

import json
from pathlib import Path

import pytest

from medassist.domain import Exam, Patient, SFTExample

FIXTURES = Path(__file__).parent / "fixtures"


def _json(nome: str):
    return json.loads((FIXTURES / nome).read_text(encoding="utf-8"))


@pytest.fixture
def pacientes() -> dict[str, Patient]:
    """Três pacientes: sepse (PAC-0001), dor torácica (PAC-0002) e sem queixas (PAC-0003)."""
    return {p.id: p for p in map(Patient.model_validate, _json("pacientes.json"))}


@pytest.fixture
def exames() -> list[Exam]:
    """Exames dos pacientes acima: pendentes, com resultado e crítico."""
    return [Exam.model_validate(e) for e in _json("exames.json")]


@pytest.fixture
def sft_exemplos() -> list[SFTExample]:
    """Um exemplo de SFT por split, de origens diferentes."""
    linhas = (FIXTURES / "sft_exemplos.jsonl").read_text(encoding="utf-8").splitlines()
    return [SFTExample.model_validate_json(linha) for linha in linhas if linha.strip()]


RAIZ = Path(__file__).parents[1]


@pytest.fixture
def base_hospital(tmp_path) -> Path:
    """``hospital.db`` criada dos 50 pacientes da parte B (a base é gerada e fica fora do git)."""
    from medassist.assistant.tools.prontuario import RepositorioMemoria
    from medassist.data_pipeline.base import criar_base

    processados = RAIZ / "data" / "processed"
    memoria = RepositorioMemoria.de_json(
        processados / "pacientes.json", processados / "exames.json"
    )
    caminho = tmp_path / "hospital.db"
    criar_base(caminho, list(memoria.pacientes.values()), memoria.lista_exames)
    return caminho
