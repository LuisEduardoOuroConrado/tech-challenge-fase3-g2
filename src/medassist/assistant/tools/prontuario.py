"""Consultas determinísticas ao prontuário (R5). Spec 03, ``assistant/tools/prontuario.py``.

"O Python calcula, a LLM redige": quem busca os dados do paciente é este módulo, nunca a LLM.
Cada dado vira um ``Source`` com ``ref`` exato (``PAC-0001``, ``EXA-00003``), que a LLM cita e a
interface mostra.

Dois repositórios com a mesma interface (os mesmos testes rodam nos dois):

- ``RepositorioSQLite``: lê ``data/hospital.db`` (esquema da spec 01, gravado por
  ``data_pipeline.base.criar_base``), só leitura e com SQL parametrizado;
- ``RepositorioMemoria``: fixtures e JSON, para testes e demonstração sem a base.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from langchain_core.tools import BaseTool, StructuredTool

from medassist.domain import Exam, Patient, Source
from medassist.domain.models import StatusExame


class RepositorioProntuario(Protocol):
    def paciente(self, patient_id: str) -> Patient | None: ...
    def exames(self, patient_id: str, status: StatusExame | None = None) -> list[Exam]: ...


@dataclass
class RepositorioMemoria:
    """Prontuário em memória: testes e demonstração antes do SQLite."""

    pacientes: dict[str, Patient]
    lista_exames: list[Exam]

    @classmethod
    def de_objetos(cls, pacientes: Iterable[Patient], exames: Iterable[Exam]) -> RepositorioMemoria:
        return cls({p.id: p for p in pacientes}, list(exames))

    @classmethod
    def de_json(cls, pacientes: Path, exames: Path) -> RepositorioMemoria:
        """Lê arquivos no formato de ``tests/fixtures/pacientes.json`` e ``exames.json``."""
        return cls.de_objetos(
            (Patient.model_validate(p) for p in json.loads(pacientes.read_text("utf-8"))),
            (Exam.model_validate(e) for e in json.loads(exames.read_text("utf-8"))),
        )

    def paciente(self, patient_id: str) -> Patient | None:
        return self.pacientes.get(patient_id)

    def exames(self, patient_id: str, status: StatusExame | None = None) -> list[Exam]:
        return [
            e
            for e in self.lista_exames
            if e.patient_id == patient_id and (status is None or e.status == status)
        ]


CAMINHO_BASE = Path("data/hospital.db")

# Mesmo mapeamento de data_pipeline.base (tabela paciente_itens → campos do Patient). Um teste
# confere que este repositório devolve exatamente o que ler_base devolve, para não divergirem.
_ITENS = {
    "comorbidade": "comorbidades",
    "alergia": "alergias",
    "medicamento": "medicamentos_em_uso",
}
_VITAIS = ("pa_sistolica", "pa_diastolica", "fc", "fr", "temperatura", "spo2", "glicemia_capilar")


class RepositorioSQLite:
    """Prontuário em ``data/hospital.db``: uma consulta por chamada, só leitura.

    - **Só leitura** (``mode=ro``): o assistente nunca altera o prontuário; nem um bug consegue.
    - **SQL parametrizado** (``?``): o código do paciente nunca vira parte do SQL, então um texto
      como ``"PAC-0001' OR '1'='1"`` é só um código inexistente (sem injeção de SQL).
    - **Uma conexão por consulta**: conexão SQLite não é compartilhável entre threads por padrão,
      e o Streamlit atende em mais de uma. Abrir um arquivo local custa microssegundos.
    """

    def __init__(self, caminho: Path | str = CAMINHO_BASE) -> None:
        self.caminho = Path(caminho)
        if not self.caminho.exists():
            raise FileNotFoundError(f"{self.caminho} não existe; rode `medassist dados base`")
        # URI com mode=ro: o SQLite recusa qualquer escrita nesta conexão.
        self._uri = self.caminho.resolve().as_uri() + "?mode=ro"

    @contextmanager
    def _conexao(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self._uri, uri=True)
        con.row_factory = sqlite3.Row
        try:
            yield con
        finally:
            con.close()

    def paciente(self, patient_id: str) -> Patient | None:
        with self._conexao() as con:
            linha = con.execute("SELECT * FROM pacientes WHERE id = ?", (patient_id,)).fetchone()
            if linha is None:
                return None
            listas: dict[str, list[str]] = {campo: [] for campo in _ITENS.values()}
            for item in con.execute(
                "SELECT tipo, valor FROM paciente_itens WHERE patient_id = ? ORDER BY tipo, ordem",
                (patient_id,),
            ):
                listas[_ITENS[item["tipo"]]].append(item["valor"])
            sv = con.execute(
                "SELECT * FROM sinais_vitais WHERE patient_id = ?", (patient_id,)
            ).fetchone()
        vitais = None
        if sv is not None:
            vitais = {k: sv[k] for k in (*_VITAIS, "aferido_em") if sv[k] is not None}
        return Patient(
            id=linha["id"],
            idade=linha["idade"],
            sexo=linha["sexo"],
            queixa_principal=linha["queixa_principal"],
            sinais_vitais=vitais,
            atualizado_em=linha["atualizado_em"],
            **listas,
        )

    def exames(self, patient_id: str, status: StatusExame | None = None) -> list[Exam]:
        sql = "SELECT * FROM exames WHERE patient_id = ?"
        parametros: tuple[str, ...] = (patient_id,)
        if status is not None:
            sql += " AND status = ?"
            parametros += (status,)
        with self._conexao() as con:
            linhas = con.execute(sql + " ORDER BY id", parametros).fetchall()
        return [Exam.model_validate(dict(linha)) for linha in linhas]


# ---------------------------------------------------------------- texto das fontes


def _lista(itens: list[str]) -> str:
    return ", ".join(itens) if itens else "nenhuma"


def resumo_paciente(p: Patient) -> str:
    """Resumo do prontuário em uma linha; é o ``trecho`` do ``Source`` e o que a LLM lê."""
    partes = [
        f"{p.idade} anos, sexo {p.sexo}",
        f"queixa: {p.queixa_principal or 'não registrada'}",
        f"comorbidades: {_lista(p.comorbidades)}",
        f"alergias: {_lista(p.alergias)}",
        f"medicamentos em uso: {_lista(p.medicamentos_em_uso)}",
    ]
    sv = p.sinais_vitais
    if sv is None:
        partes.append("sinais vitais: não aferidos")
    else:
        medidas = [
            f"PA {sv.pa_sistolica}/{sv.pa_diastolica} mmHg"
            if sv.pa_sistolica is not None and sv.pa_diastolica is not None
            else None,
            f"FC {sv.fc} bpm" if sv.fc is not None else None,
            f"FR {sv.fr} irpm" if sv.fr is not None else None,
            f"T {sv.temperatura:.1f} °C".replace(".", ",") if sv.temperatura is not None else None,
            f"SpO2 {sv.spo2}%" if sv.spo2 is not None else None,
            f"glicemia capilar {sv.glicemia_capilar} mg/dL"
            if sv.glicemia_capilar is not None
            else None,
        ]
        aferido = sv.aferido_em.strftime("%d/%m %H:%M")
        partes.append(f"sinais vitais ({aferido}): " + ", ".join(m for m in medidas if m))
    return "; ".join(partes)


def resumo_exame(e: Exam) -> str:
    solicitado = e.solicitado_em.strftime("%d/%m %H:%M")
    if e.status == "pendente":
        return f"{e.tipo}: PENDENTE (solicitado em {solicitado})"
    assert e.resultado_em is not None  # garantido pelo contrato Exam
    rotulo = "CRÍTICO" if e.status == "critico" else "resultado"
    return f"{e.tipo}: {rotulo} {e.resultado} (em {e.resultado_em.strftime('%d/%m %H:%M')})"


def contexto_paciente(repo: RepositorioProntuario, patient_id: str) -> list[Source]:
    """Prontuário + exames do paciente como fontes. Paciente inexistente → lista vazia."""
    paciente = repo.paciente(patient_id)
    if paciente is None:
        return []
    fontes = [Source(tipo="prontuario", ref=paciente.id, trecho=resumo_paciente(paciente))]
    fontes += [
        Source(tipo="exame", ref=e.id, trecho=resumo_exame(e)) for e in repo.exames(patient_id)
    ]
    return fontes


# ---------------------------------------------------------------- tools LangChain


def ferramentas_langchain(repo: RepositorioProntuario) -> list[BaseTool]:
    """As mesmas consultas como tools do LangChain (para o grafo ou um agente com tool calling)."""

    def consultar_prontuario(patient_id: str) -> str:
        """Dados atuais do paciente: idade, queixa, comorbidades, alergias, medicamentos e sinais
        vitais. Recebe o código do paciente (ex.: PAC-0001)."""
        paciente = repo.paciente(patient_id)
        if paciente is None:
            return f"Paciente {patient_id} não encontrado."
        return f"[{paciente.id}] {resumo_paciente(paciente)}"

    def listar_exames(patient_id: str, status: StatusExame | None = None) -> str:
        """Exames do paciente; filtre por status: 'pendente', 'resultado' ou 'critico'."""
        exames = repo.exames(patient_id, status)
        if not exames:
            return f"Nenhum exame encontrado para {patient_id}."
        return "\n".join(f"[{e.id}] {resumo_exame(e)}" for e in exames)

    return [
        StructuredTool.from_function(consultar_prontuario),
        StructuredTool.from_function(listar_exames),
    ]
