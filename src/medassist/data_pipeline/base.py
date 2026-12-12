"""Base SQLite de prontuários e exames: ``data/hospital.db`` (R5, spec 01).

Esquema normalizado: listas do paciente (comorbidades, alergias, medicamentos) ficam em
``paciente_itens`` com a ordem original; datas em ISO 8601 com fuso. ``ler_base`` devolve
exatamente os objetos gravados. Consultas sempre com SQL parametrizado.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medassist.domain import Exam, Patient

ESQUEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE pacientes (
    id               TEXT PRIMARY KEY CHECK (id GLOB 'PAC-[0-9][0-9][0-9][0-9]'),
    idade            INTEGER NOT NULL CHECK (idade BETWEEN 0 AND 120),
    sexo             TEXT NOT NULL CHECK (sexo IN ('F', 'M')),
    queixa_principal TEXT,
    atualizado_em    TEXT NOT NULL
);
CREATE TABLE paciente_itens (
    patient_id TEXT NOT NULL REFERENCES pacientes (id),
    tipo       TEXT NOT NULL CHECK (tipo IN ('comorbidade', 'alergia', 'medicamento')),
    ordem      INTEGER NOT NULL,
    valor      TEXT NOT NULL,
    PRIMARY KEY (patient_id, tipo, ordem)
);
CREATE TABLE sinais_vitais (
    patient_id       TEXT PRIMARY KEY REFERENCES pacientes (id),
    pa_sistolica     INTEGER,
    pa_diastolica    INTEGER,
    fc               INTEGER,
    fr               INTEGER,
    temperatura      REAL,
    spo2             INTEGER,
    glicemia_capilar INTEGER,
    aferido_em       TEXT NOT NULL
);
CREATE TABLE exames (
    id            TEXT PRIMARY KEY CHECK (id GLOB 'EXA-[0-9][0-9][0-9][0-9][0-9]'),
    patient_id    TEXT NOT NULL REFERENCES pacientes (id),
    tipo          TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('pendente', 'resultado', 'critico')),
    resultado     TEXT,
    solicitado_em TEXT NOT NULL,
    resultado_em  TEXT
);
CREATE INDEX exames_por_paciente ON exames (patient_id, status);
"""

_ITENS = (
    ("comorbidade", "comorbidades"),
    ("alergia", "alergias"),
    ("medicamento", "medicamentos_em_uso"),
)
_VITAIS = ("pa_sistolica", "pa_diastolica", "fc", "fr", "temperatura", "spo2", "glicemia_capilar")


def criar_base(caminho: Path, pacientes: list[Patient], exames: list[Exam]) -> None:
    """Recria ``caminho`` do zero com os pacientes e exames dados."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.unlink(missing_ok=True)
    con = sqlite3.connect(caminho)
    try:
        con.executescript(ESQUEMA)
        for p in pacientes:
            con.execute(
                "INSERT INTO pacientes VALUES (?, ?, ?, ?, ?)",
                (p.id, p.idade, p.sexo, p.queixa_principal, p.atualizado_em.isoformat()),
            )
            for tipo, atributo in _ITENS:
                con.executemany(
                    "INSERT INTO paciente_itens VALUES (?, ?, ?, ?)",
                    [(p.id, tipo, i, v) for i, v in enumerate(getattr(p, atributo))],
                )
            if sv := p.sinais_vitais:
                con.execute(
                    "INSERT INTO sinais_vitais VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (p.id, *(getattr(sv, c) for c in _VITAIS), sv.aferido_em.isoformat()),
                )
        con.executemany(
            "INSERT INTO exames VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    e.id,
                    e.patient_id,
                    e.tipo,
                    e.status,
                    e.resultado,
                    e.solicitado_em.isoformat(),
                    e.resultado_em.isoformat() if e.resultado_em else None,
                )
                for e in exames
            ],
        )
        con.commit()
    finally:
        con.close()


def ler_base(caminho: Path) -> tuple[list[Patient], list[Exam]]:
    """Pacientes e exames da base, validados nos contratos, na ordem dos códigos."""
    if not caminho.exists():
        raise FileNotFoundError(f"{caminho} não existe; rode `medassist dados base`")
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    try:
        itens: dict[str, dict[str, list[str]]] = {}
        for r in con.execute("SELECT * FROM paciente_itens ORDER BY patient_id, tipo, ordem"):
            itens.setdefault(r["patient_id"], {}).setdefault(r["tipo"], []).append(r["valor"])
        vitais = {
            r["patient_id"]: {k: r[k] for k in (*_VITAIS, "aferido_em") if r[k] is not None}
            for r in con.execute("SELECT * FROM sinais_vitais")
        }
        pacientes = [
            Patient(
                id=r["id"],
                idade=r["idade"],
                sexo=r["sexo"],
                queixa_principal=r["queixa_principal"],
                **{a: itens.get(r["id"], {}).get(t, []) for t, a in _ITENS},
                sinais_vitais=vitais.get(r["id"]),
                atualizado_em=r["atualizado_em"],
            )
            for r in con.execute("SELECT * FROM pacientes ORDER BY id")
        ]
        exames = [
            Exam.model_validate(dict(r)) for r in con.execute("SELECT * FROM exames ORDER BY id")
        ]
    finally:
        con.close()
    return pacientes, exames
