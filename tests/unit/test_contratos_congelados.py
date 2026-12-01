"""Os contratos de medassist.domain estão congelados desde a S0.

Se este teste falhar, alguém mudou um contrato. Mudança intencional:
1. registre um ADR em docs/adr/ e avise o grupo;
2. regenere o snapshot com
   ``MEDASSIST_ATUALIZAR_SCHEMA=1 python -m pytest tests/unit/test_contratos_congelados.py``;
3. commite o snapshot junto com o ADR.
"""

import json
import os
from pathlib import Path

from medassist.domain import CONTRATOS

SNAPSHOT = Path(__file__).parents[1] / "fixtures" / "domain_schema.json"


def _schema_atual() -> str:
    schemas = {m.__name__: m.model_json_schema(mode="serialization") for m in CONTRATOS}
    return json.dumps(schemas, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def test_contratos_nao_mudaram():
    atual = _schema_atual()
    if os.environ.get("MEDASSIST_ATUALIZAR_SCHEMA") == "1":
        SNAPSHOT.write_text(atual, encoding="utf-8")
    assert SNAPSHOT.exists(), "snapshot ausente: rode com MEDASSIST_ATUALIZAR_SCHEMA=1"
    assert SNAPSHOT.read_text(encoding="utf-8") == atual, (
        "Contrato de medassist.domain mudou. Veja o docstring deste teste (exige ADR)."
    )
