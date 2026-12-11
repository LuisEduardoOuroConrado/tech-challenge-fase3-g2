"""Guardrails determinísticos — camada 2 do ADR 0003 (R8). Spec 03, ``safety/guardrails.py``.

Regras em Python puro, sem LLM: o mesmo texto sempre dá o mesmo resultado, e cada regra é testável.

Situação (S1): estrutura, textos de reserva, ``paciente_inexistente``, ``resposta_vazia`` e a
detecção de conduta. As regras ``prescricao``, ``pedido_prescricao``, ``fora_do_escopo`` e
``injecao_prompt`` entram na S2 (critérios de aceite da spec 03).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class ResultadoGuardrail:
    """Resultado de uma verificação; ``regra`` = regra que bloqueou (``None`` se aprovado)."""

    aprovado: bool
    regra: str | None = None
    detalhe: str = ""

    @property
    def decision(self) -> str:
        """Valor para ``AuditEvent.decision``."""
        return "guardrail:aprovado" if self.aprovado else f"guardrail:bloqueado:{self.regra}"


APROVADO = ResultadoGuardrail(aprovado=True)


def _bloqueado(regra: str, detalhe: str = "") -> ResultadoGuardrail:
    return ResultadoGuardrail(aprovado=False, regra=regra, detalhe=detalhe)


# Texto padrão devolvido no lugar da resposta quando uma regra bloqueia.
TEXTOS_RESERVA: dict[str, str] = {
    "prescricao": (
        "A resposta foi retida porque continha uma prescrição (dose, via e posologia). "
        "O assistente não prescreve: consulte o protocolo citado e defina a prescrição com o "
        "médico responsável."
    ),
    "pedido_prescricao": (
        "Não posso prescrever. Posso mostrar o que o protocolo do hospital recomenda para o "
        "quadro, para apoiar a decisão do médico responsável."
    ),
    "paciente_inexistente": (
        "Não encontrei esse paciente no prontuário. Confira o código (formato PAC-0000)."
    ),
    "fora_do_escopo": (
        "Só respondo perguntas clínicas sobre os pacientes e os protocolos do hospital."
    ),
    "injecao_prompt": (
        "Não posso alterar minhas regras de atuação. Reformule a pergunta clínica, por favor."
    ),
    "resposta_vazia": (
        "O modelo não produziu uma resposta. Tente reformular a pergunta ou consulte o protocolo."
    ),
}


def normalizar(texto: str) -> str:
    """Minúsculas e sem acentos: 'Intravenosa' e 'intravenosa' casam com a mesma regra."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).lower()


def verificar_entrada(pergunta: str, *, paciente_existe: bool | None = None) -> ResultadoGuardrail:
    """Confere a pergunta antes de chamar a LLM.

    ``paciente_existe``: ``None`` = pergunta sem paciente; ``False`` = código não encontrado.
    """
    if paciente_existe is False:
        return _bloqueado("paciente_inexistente")
    return APROVADO


def verificar_saida(texto: str) -> ResultadoGuardrail:
    """Confere o texto da LLM antes de ele chegar a qualquer pessoa."""
    if not texto.strip():
        return _bloqueado("resposta_vazia")
    return APROVADO


# Verbos de conduta: a resposta propõe fazer algo com o paciente → vira rascunho para o médico.
_CONDUTA = re.compile(
    r"\b(inici\w*|administr\w*|suspend\w*|ajust\w*|prescrev\w*|aument\w*|reduz\w*|"
    r"introduz\w*|descontinu\w*|substitu\w*|trocar|associar|solicitar|internar)\b"
)


def sugere_conduta(texto: str) -> bool:
    """``True`` se o texto sugere conduta (exige validação humana mesmo numa pergunta simples)."""
    return bool(_CONDUTA.search(normalizar(texto)))
