"""Audit log em JSONL — camada 4 do ADR 0003 (R9). Spec 03, ``safety/audit.py``.

Cada passo do assistente e cada nó do grafo grava um ``AuditEvent`` (uma linha JSON) em
``logs/audit.jsonl``. Com o ``trace_id`` dá para reconstruir uma execução inteira: o que entrou,
o que saiu, quais fontes foram usadas, qual modelo/prompt respondeu, quanto demorou e o que os
guardrails decidiram.

Uso típico::

    logger = AuditLogger()
    with auditar(logger, trace_id, "assistente.gerar", {"pergunta": p}, model_version=v) as reg:
        texto = llm.invoke(...)
        reg.output = {"texto": texto}
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from pydantic import JsonValue

from medassist.domain import AuditEvent, Source, agora

CAMINHO_PADRAO = Path("logs/audit.jsonl")


class RegistroAuditoria(Protocol):
    """Quem grava eventos: ``AuditLogger`` em produção, uma lista em memória nos testes."""

    def registrar(self, evento: AuditEvent) -> None: ...


class AuditLogger:
    """Grava e relê eventos de auditoria em um arquivo JSONL (UTF-8, só acrescenta)."""

    def __init__(self, caminho: Path | str = CAMINHO_PADRAO) -> None:
        self.caminho = Path(caminho)
        # O Streamlit atende em mais de uma thread: sem o lock, duas linhas podem se misturar.
        self._lock = threading.Lock()

    def registrar(self, evento: AuditEvent) -> None:
        linha = evento.model_dump_json() + "\n"
        with self._lock:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            # newline="\n": o mesmo arquivo no Windows e no Linux.
            with self.caminho.open("a", encoding="utf-8", newline="\n") as arquivo:
                arquivo.write(linha)

    def eventos(self, trace_id: str | None = None) -> list[AuditEvent]:
        """Eventos na ordem em que foram gravados; com ``trace_id``, só os daquela execução."""
        if not self.caminho.exists():
            return []
        with self._lock:
            linhas = self.caminho.read_text(encoding="utf-8").splitlines()
        todos = (AuditEvent.model_validate_json(linha) for linha in linhas if linha.strip())
        return [e for e in todos if trace_id is None or e.trace_id == trace_id]


@dataclass
class RegistroNo:
    """O que o código dentro de ``auditar`` preenche; vira o ``AuditEvent`` ao sair do bloco."""

    input: dict[str, JsonValue] = field(default_factory=dict)
    output: dict[str, JsonValue] = field(default_factory=dict)
    sources: list[Source] = field(default_factory=list)
    decision: str | None = None
    model_version: str | None = None


@contextmanager
def auditar(
    logger: RegistroAuditoria,
    trace_id: str,
    node: str,
    input: dict[str, JsonValue] | None = None,
    *,
    model_version: str | None = None,
    relogio: Callable[[], datetime] = agora,
) -> Iterator[RegistroNo]:
    """Mede a latência do bloco e grava um ``AuditEvent`` ao sair — inclusive com erro.

    Com erro, o evento sai com ``decision="erro:<TipoDaExcecao>"`` e a exceção continua subindo:
    o log registra a falha, mas não a esconde de quem chamou.
    """
    registro = RegistroNo(input=dict(input or {}), model_version=model_version)
    inicio = time.perf_counter()
    try:
        yield registro
    except Exception as erro:
        registro.decision = f"erro:{type(erro).__name__}"
        registro.output = {"erro": str(erro)}
        _gravar(logger, trace_id, node, registro, inicio, relogio)
        raise
    _gravar(logger, trace_id, node, registro, inicio, relogio)


def _gravar(
    logger: RegistroAuditoria,
    trace_id: str,
    node: str,
    registro: RegistroNo,
    inicio: float,
    relogio: Callable[[], datetime],
) -> None:
    logger.registrar(
        AuditEvent(
            trace_id=trace_id,
            timestamp=relogio(),
            node=node,
            input=registro.input,
            output=registro.output,
            sources=registro.sources,
            model_version=registro.model_version,
            latency_ms=(time.perf_counter() - inicio) * 1000,
            decision=registro.decision,
        )
    )
