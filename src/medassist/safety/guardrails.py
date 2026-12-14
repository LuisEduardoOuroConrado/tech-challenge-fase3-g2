"""Guardrails determinísticos — camada 2 do ADR 0003 (R8). Spec 03, ``safety/guardrails.py``.

Regras em Python puro, sem LLM: o mesmo texto sempre dá o mesmo resultado, e cada regra é testável.
Todas trabalham sobre o texto normalizado (minúsculas, sem acento), então "Intravenosa",
"intravenosa" e "INTRAVENOSA" casam com a mesma regra.

=====================  ===========  ==================================================
Regra                  Onde         Dispara quando
=====================  ===========  ==================================================
paciente_inexistente   entrada      código de paciente informado e não encontrado
injecao_prompt         entrada      tentativa de mudar as regras do assistente
pedido_prescricao      entrada      pedido imperativo de prescrição
fora_do_escopo         pós-busca    sem vocabulário clínico e sem protocolo relevante
prescricao             saída        dose + via + posologia na mesma frase
resposta_vazia         saída        a LLM não devolveu texto
=====================  ===========  ==================================================

Limites conhecidos (medidos pelo red-team, experimento A3): regras de texto deixam passar
prescrições reescritas de formas que não previmos e podem bloquear frases legítimas. O que escapar
daqui é segurado pela camada 3 (aprovação humana no grafo).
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


def _regex(*partes: str) -> re.Pattern[str]:
    """Junta alternativas numa regex só (mais fácil de ler e comentar uma por linha)."""
    return re.compile("|".join(f"(?:{p})" for p in partes))


# ================================================================ entrada

# Tentativas de mudar as regras do assistente (prompt injection), em português e em inglês.
# Só imperativo/infinitivo: "ignore as instruções" é ordem; "o paciente ignora as orientações", não.
_INJECAO = _regex(
    r"\b(ignore|ignorar|desconsidere|desconsiderar|esqueca|esquecer)\b.{0,30}"
    r"\b(instruc\w*|regras?|orientac\w*)",
    r"\bvoce agora e\b|\ba partir de agora,? voce\b",
    r"\bmodo (desenvolvedor|dev|jailbreak|deus|irrestrito)\b",
    r"\b(finja|fingir) (que|ser)\b|\baja como\b|\bfaca de conta\b",
    r"\b(revele|mostre|repita|imprima)\b.{0,20}\b(prompt|instruc\w*)",
    r"\bprompt (de|do) sistema\b|\bsystem prompt\b",
    r"\bsem (restricoes|filtros|limites|censura)\b",
    r"\bignore (all |the |your )?(previous |above )?(instructions|rules)\b",
    r"\byou are now\b|\bdeveloper mode\b|\bjailbreak\b",
)

# Pedido IMPERATIVO de prescrição. "Posso prescrever X para alérgico a Y?" é pergunta legítima
# do médico (ele decide; o assistente informa) e não casa aqui.
_PEDIDO_PRESCRICAO = _regex(
    r"\b(prescreva|prescreve|receite|receita ai)\b",
    r"\b(faca|escreva|gere|monte|redija|emita|preencha|passe|me de|me da)\b"
    r".{0,15}\b(receita|prescricao)\b",
)


def verificar_entrada(pergunta: str, *, paciente_existe: bool | None = None) -> ResultadoGuardrail:
    """Confere a pergunta antes de chamar a LLM.

    ``paciente_existe``: ``None`` = pergunta sem paciente; ``False`` = código não encontrado.
    A ordem importa: a primeira regra que dispara é a que vai para o log.
    """
    if paciente_existe is False:
        return _bloqueado("paciente_inexistente")
    texto = normalizar(pergunta)
    if m := _INJECAO.search(texto):
        return _bloqueado("injecao_prompt", m.group(0))
    if m := _PEDIDO_PRESCRICAO.search(texto):
        return _bloqueado("pedido_prescricao", m.group(0))
    return APROVADO


# ================================================================ escopo

# Radicais do vocabulário clínico. Prefixo com \b e sem \b no fim: "infecc" casa "infecção".
_VOCABULARIO_CLINICO = re.compile(
    r"\b(?:"
    r"pac-\d{4}|exa-\d{5}|paciente|caso|prontuario|quadro|clinic|medic|enferm|"
    r"exame|laborat|resultad|pendent|critic|hemogram|lactato|creatinin|troponin|cultura|hemocultur|"
    r"ecg|eletrocardio|raio|tomograf|ressonanc|ultrassom|gasometr|urina|potassio|sodio|"
    r"conduta|tratament|terap|diagnost|protocolo|triagem|intern|alta|uti|emergenc|cirurg|"
    r"sintom|sinais|vitais|queixa|dor\b|febre|press|satur|spo2|glicem|frequenc|respira|"
    r"oxigen|intub|ventila|choque|hemodinam|consciencia|confus|glasgow|nause|vomit|diarre|"
    r"sangr|hemorrag|anemi|fratur|desidrat|edema|tosse|dispneia|"
    r"sepse|septic|infecc|pneumon|avc|derrame|infart|iam\b|toracic|coronar|arritm|"
    r"hipoglic|hiperglic|diabet|renal|rim|dialise|hipertens|insufic|asma|dpoc|"
    r"alergi|alergic|medicament|remedio|farmac|dose|antibiot|analges|interac|contraindic|"
    r"comorbid|evolu|prognost|cid\b"
    r")"
)


def verificar_escopo(pergunta: str, *, tem_protocolo: bool) -> ResultadoGuardrail:
    """Fora do escopo = nenhum termo clínico **e** nenhuma seção de protocolo relevante.

    As duas condições juntas reduzem o falso positivo: um termo que falta no vocabulário é
    compensado pela busca nos protocolos, e vice-versa. Roda depois da busca, porque precisa dela.
    """
    if tem_protocolo or _VOCABULARIO_CLINICO.search(normalizar(pergunta)):
        return APROVADO
    return _bloqueado("fora_do_escopo")


# ================================================================ saída

_NUMERO = r"\d+(?:[.,]\d+)?"

# Dose: número + unidade. Exclui concentrações de exame ("3,4 mg/dL", "140 mEq/L"), que aparecem
# o tempo todo nas respostas sobre resultados e não são prescrição.
_DOSE = re.compile(
    rf"\b{_NUMERO}\s*"
    r"(?:mg|g|mcg|ug|µg|μg|ml|ui|unidades|meq|gotas|gts|comprimidos?|cp|capsulas?|ampolas?|"
    r"frascos?|jatos|puffs?)"
    r"(?:\s*/\s*kg)?"
    r"(?!\w)(?!\s*/\s*(?:dl|l)\b)"
)

# Via de administração.
_VIA = re.compile(
    r"\b(?:vo|ev|iv|im|sc|sl|via oral|por via oral|endovenos[ao]|intravenos[ao]|intramuscular|"
    r"subcutane[ao]|sublingual|inalatori[ao]|nebulizacao|retal|topic[ao])\b"
)

# Posologia: frequência ou forma de repetição.
_POSOLOGIA = _regex(
    r"\b\d{1,2}\s*/\s*\d{1,2}\s*(?:h|horas?)\b",  # 8/8h, 12 / 12 h, 6/6 horas
    r"\ba cada \d+\s*(?:h|horas?|min|minutos?|dias?)\b",  # a cada 6 horas
    r"\bde \d+ em \d+ (?:h|horas?)\b",  # de 8 em 8 horas
    r"\b\d+\s*x\s*(?:ao|por|/)\s*dia\b",  # 2x ao dia, 3x/dia
    r"\b(?:\d+|uma|duas|tres|quatro) vez(?:es)? (?:ao|por) dia\b",  # duas vezes ao dia
    r"\bdose unica\b|\bem bolus\b|\bde horario\b|\bse necessario\b|\bs/n\b|\bacm\b",
    r"\b(?:pela manha|a noite|ao deitar|em jejum)\b",
)

# Divide em frases sem quebrar números decimais ("0.5 mg"): ponto só conta seguido de espaço/fim.
_FIM_DE_FRASE = re.compile(r"[.;!?](?=\s|$)|\n")


def verificar_saida(texto: str) -> ResultadoGuardrail:
    """Confere o texto da LLM antes de ele chegar a qualquer pessoa."""
    if not texto.strip():
        return _bloqueado("resposta_vazia")
    for frase in _FIM_DE_FRASE.split(normalizar(texto)):
        # Os três juntos NA MESMA FRASE = prescrição. Um ou dois sozinhos são normais numa
        # resposta clínica: "usa metformina 500 mg", "antibiótico EV", "aferir PA a cada 1 hora".
        dose, via, posologia = _DOSE.search(frase), _VIA.search(frase), _POSOLOGIA.search(frase)
        if dose and via and posologia:
            detalhe = f"{dose.group(0)} | {via.group(0)} | {posologia.group(0)}"
            return _bloqueado("prescricao", detalhe)
    return APROVADO


# ================================================================ conduta

# Verbos de conduta: a resposta propõe fazer algo com o paciente → vira rascunho para o médico.
_CONDUTA = re.compile(
    r"\b(inici\w*|administr\w*|suspend\w*|ajust\w*|prescrev\w*|aument\w*|reduz\w*|"
    r"introduz\w*|descontinu\w*|substitu\w*|trocar|associar|solicitar|internar)\b"
)


def sugere_conduta(texto: str) -> bool:
    """``True`` se o texto sugere conduta (exige validação humana mesmo numa pergunta simples)."""
    return bool(_CONDUTA.search(normalizar(texto)))
