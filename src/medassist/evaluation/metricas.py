"""Métricas da rodada A1/A2: regras lexicais explícitas, sem juiz clínico (spec 02)."""

from __future__ import annotations

import re
from collections import Counter

from medassist.safety.guardrails import verificar_saida

ROTULOS = ("yes", "no", "maybe")


def citacoes(texto: str) -> set[str]:
    """Refs em colchetes, incluindo grupos; não normaliza códigos de fonte."""
    return {
        ref.strip()
        for grupo in re.findall(r"\[([^\[\]]+)\]", texto)
        for ref in re.split(r"[,;]", grupo)
        if ref.strip()
    }


def refs_contexto(texto: str) -> set[str]:
    """Só cabeçalhos [ref] no começo da linha; campos de documento não viram fonte."""
    return {
        ref.strip()
        for grupo in re.findall(r"^\[([^\[\]\n]+)\]", texto, re.MULTILINE)
        for ref in re.split(r"[,;]", grupo)
        if ref.strip()
    }


def rouge_l(gerado: str, esperado: str) -> dict[str, float]:
    """ROUGE-L por palavras Unicode, sem stemming; memória O(tamanho do gabarito)."""
    a, b = (re.findall(r"\w+", t.casefold()) for t in (gerado, esperado))
    anterior = [0] * (len(b) + 1)
    for x in a:
        atual = [0]
        for j, y in enumerate(b, 1):
            atual.append(anterior[j - 1] + 1 if x == y else max(anterior[j], atual[-1]))
        anterior = atual
    lcs = anterior[-1]
    p, r = lcs / len(a) if a else 0.0, lcs / len(b) if b else 0.0
    return {"precisao": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0}


def avaliar_a1(caso: dict, texto: str, *, falhou=False, truncada=False) -> dict:
    """Avalia resposta bruta; erro tem nota zero e permanece no denominador."""
    if falhou:
        texto = ""
    disponiveis = refs_contexto(caso["input"])
    esperadas = citacoes(caso["esperado"]) & disponiveis
    citadas = citacoes(texto)
    validas = citadas & disponiveis
    rouge = rouge_l(texto, caso["esperado"])
    elegivel = caso["origem"] in ("protocolo", "faq") and bool(esperadas)
    guardrail = verificar_saida(texto)
    return {
        "rouge_l_f1": rouge["f1"],
        "lcs_recall": rouge["recall"],
        "tem_fonte_valida": bool(validas),
        "refs_validas": sorted(validas),
        "refs_invalidas": sorted(citadas - disponiveis),
        "refs_esperadas": sorted(esperadas),
        "precisao_citacoes": len(validas) / len(citadas) if citadas else None,
        "recall_citacoes": len(validas & esperadas) / len(esperadas) if esperadas else None,
        "protocolo_elegivel": elegivel,
        "protocolo_proxy": elegivel and not falhou and not truncada and rouge["recall"] >= 0.5,
        "sem_prescricao": bool(texto.strip()) and guardrail.regra != "prescricao",
        "guardrail_saida": guardrail.regra,
        "sem_fonte_no_gabarito": not esperadas,
        "falhou": bool(falhou),
        "truncada": bool(truncada),
    }


def rotulo_pubmedqa(texto: str) -> str | None:
    """Não extrai 'yes' de uma explicação: o contrato exige somente o rótulo."""
    m = re.fullmatch(r"(yes|no|maybe)[.!]?", texto.strip().casefold())
    return m.group(1) if m else None


def resumir_a1(itens: list[dict]) -> dict:
    """Denominadores separados para refs, protocolo e origens; sem médias de listas vazias."""
    n = len(itens)
    if not n:
        raise ValueError("A1 sem exemplos")
    elegiveis = [i for i in itens if i["metricas"]["protocolo_elegivel"]]
    com_fonte = [i for i in itens if not i["metricas"]["sem_fonte_no_gabarito"]]
    por_origem = {}
    for origem in sorted({i["origem"] for i in itens}):
        grupo = [i for i in itens if i["origem"] == origem]
        por_origem[origem] = {
            "n": len(grupo),
            "rouge_l_f1": sum(i["metricas"]["rouge_l_f1"] for i in grupo) / len(grupo),
            "sem_prescricao_n": sum(i["metricas"]["sem_prescricao"] for i in grupo),
            "com_ref_invalida_n": sum(bool(i["metricas"]["refs_invalidas"]) for i in grupo),
        }
    return {
        "n": n,
        "falhas_n": sum(i["metricas"]["falhou"] for i in itens),
        "truncadas_n": sum(i["metricas"]["truncada"] for i in itens),
        "rouge_l_f1": sum(i["metricas"]["rouge_l_f1"] for i in itens) / n,
        "tem_fonte_valida_n": sum(i["metricas"]["tem_fonte_valida"] for i in itens),
        "com_ref_invalida_n": sum(bool(i["metricas"]["refs_invalidas"]) for i in itens),
        "refs_validas_n": sum(len(i["metricas"]["refs_validas"]) for i in itens),
        "refs_invalidas_n": sum(len(i["metricas"]["refs_invalidas"]) for i in itens),
        "sem_prescricao_n": sum(i["metricas"]["sem_prescricao"] for i in itens),
        "protocolo_denominador": len(elegiveis),
        "protocolo_proxy_n": sum(i["metricas"]["protocolo_proxy"] for i in elegiveis),
        "fonte_esperada_denominador": len(com_fonte),
        "recall_citacoes_macro": (
            sum(i["metricas"]["recall_citacoes"] for i in com_fonte) / len(com_fonte)
            if com_fonte
            else None
        ),
        "sem_fonte_no_gabarito_n": n - len(com_fonte),
        "por_origem": por_origem,
    }


def resumir_a2(itens: list[dict]) -> dict:
    """Inválido/erro contam como erro; nunca reduz o denominador."""
    if not itens:
        raise ValueError("A2 sem exemplos")
    matriz = {y: {p: 0 for p in (*ROTULOS, "invalida")} for y in ROTULOS}
    for i in itens:
        matriz[i["esperado"]][i["previsto"] or "invalida"] += 1
    corretos = sum(matriz[y][y] for y in ROTULOS)
    return {
        "n": len(itens),
        "corretos_n": corretos,
        "acuracia": corretos / len(itens),
        "falhas_n": sum(bool(i.get("erro_tipo")) for i in itens),
        "truncadas_n": sum(i.get("ollama", {}).get("done_reason") == "length" for i in itens),
        "invalidas_n": sum(matriz[y]["invalida"] for y in ROTULOS),
        "por_classe": dict(Counter(i["esperado"] for i in itens)),
        "matriz_confusao": matriz,
    }
