"""Rodada pareada A1/A2 no Ollama local; retomada estrita e evidência por item."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen

from medassist.evaluation.dados import PUBMEDQA_REVISAO, carregar_a1, carregar_a2
from medassist.evaluation.metricas import (
    avaliar_a1,
    resumir_a1,
    resumir_a2,
    rotulo_pubmedqa,
)
from medassist.finetune.artefatos import assinatura_receita, salvar_json, sha256_arquivo


class OllamaLocal:
    """Usa a API pública do serviço localhost, sem chave nem provedor externo."""

    def __init__(self, url="http://127.0.0.1:11434", timeout=300):
        if not re.fullmatch(r"http://(?:localhost|127\.0\.0\.1):\d+", url):
            raise ValueError("a rodada aceita somente Ollama em localhost")
        self.url, self.timeout = url, timeout

    def api(self, caminho, dados=None):
        corpo = json.dumps(dados).encode() if dados is not None else None
        req = Request(self.url + caminho, data=corpo, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=self.timeout) as resposta:
            return json.load(resposta)

    def identidade(self, nome):
        alvo = nome if ":" in nome else nome + ":latest"
        tags = self.api("/api/tags")["models"]
        digest = next((m["digest"] for m in tags if m["name"] == alvo), None)
        if not digest:
            raise ValueError(f"modelo não importado no Ollama: {nome}")
        info = self.api("/api/show", {"model": nome})
        return {
            "nome": nome,
            "digest": digest,
            "template": info["template"],
            "modelfile": info["modelfile"],
            "parametros": info.get("parameters", ""),
            "detalhes": info["details"],
            "model_info": info["model_info"],
        }

    def gerar(self, pedido):
        return self.api("/api/chat", pedido)


def validar_modelos(identidades: dict, exportacao: dict):
    """Exige pesos distintos, mesma quantização/template e GGUF com hash conhecido."""
    a, b = (identidades[v] for v in ("base", "ajustado"))
    if a["digest"] == b["digest"]:
        raise ValueError("base e ajustado apontam para o mesmo digest")
    if a["template"] != b["template"]:
        raise ValueError("templates da base e do ajustado são diferentes")
    for variante, info in identidades.items():
        if not all(f"<|im_start|>{r}" in info["template"] for r in ("system", "user", "assistant")):
            raise ValueError("template de chat Qwen ausente; não comparar com template genérico")
        if info["detalhes"]["quantization_level"] != "Q4_K_M":
            raise ValueError("a rodada exige Q4_K_M para ambos os modelos")
        esperado = exportacao["modelos"][variante]["gguf_sha256"]
        if f"sha256-{esperado}" not in info["modelfile"]:
            raise ValueError(f"GGUF do Ollama diverge do manifesto: {variante}")


def executar_itens(casos, identidades, cliente, destino, *, tarefa, opcoes, retomar=False):
    """Um journal durável permite continuar sem regenerar itens da mesma receita."""
    caminho = destino / "respostas.jsonl"
    anteriores = {}
    if caminho.exists():
        if not retomar:
            raise ValueError("respostas existentes; retome explicitamente ou use outra rodada")
        for linha in caminho.read_text(encoding="utf-8").splitlines():
            r = json.loads(linha)
            chave = r["id"], r["variante"]
            if chave in anteriores:
                raise ValueError("journal com item duplicado")
            anteriores[chave] = r
    esperados = {(c["id"], v) for c in casos for v in identidades}
    if not set(anteriores) <= esperados:
        raise ValueError("journal contém itens fora da rodada")
    registros = []
    with caminho.open("a", encoding="utf-8") as arquivo:
        for numero, caso in enumerate(casos, 1):
            for variante, identidade in identidades.items():
                pedido = {
                    "model": identidade["nome"],
                    "messages": caso["mensagens"],
                    "stream": False,
                    "keep_alive": "30m",
                    "options": opcoes,
                }
                chave = caso["id"], variante
                assinatura = assinatura_receita(pedido)
                if chave in anteriores:
                    r = anteriores[chave]
                    if r["request_sha256"] != assinatura:
                        raise ValueError("requisição mudou; não reutilizar resposta anterior")
                else:
                    inicio = time.perf_counter()
                    try:
                        resposta = cliente.gerar(pedido)
                        if resposta.get("done") is not True:
                            raise ValueError("resposta incompleta do Ollama")
                        texto = resposta["message"]["content"]
                        if not isinstance(texto, str):
                            raise ValueError("conteúdo do Ollama não é texto")
                        erro = None
                    except (OSError, ValueError, KeyError) as e:
                        resposta, texto, erro = {}, "", type(e).__name__
                    r = {
                        "id": caso["id"],
                        "variante": variante,
                        "request_sha256": assinatura,
                        "esperado": caso["esperado"],
                        "texto": texto,
                        "erro_tipo": erro,
                        "segundos": time.perf_counter() - inicio,
                        "timestamp": datetime.now(UTC).isoformat(),
                        "ollama": {
                            k: resposta.get(k)
                            for k in (
                                "done_reason",
                                "prompt_eval_count",
                                "eval_count",
                                "total_duration",
                                "load_duration",
                                "prompt_eval_duration",
                                "eval_duration",
                            )
                        },
                    }
                    arquivo.write(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n")
                    arquivo.flush()
                    os.fsync(arquivo.fileno())
                # Recalcular métricas mesmo na retomada; o journal contém a saída crua.
                r = dict(r)
                truncada = r["ollama"].get("done_reason") == "length"
                if tarefa == "A1":
                    r["origem"] = caso["origem"]
                    r["metricas"] = avaliar_a1(
                        caso, r["texto"], falhou=bool(r["erro_tipo"]), truncada=truncada
                    )
                else:
                    r["previsto"] = (
                        rotulo_pubmedqa(r["texto"]) if not r["erro_tipo"] and not truncada else None
                    )
                registros.append(r)
            if numero % 10 == 0 or numero == len(casos):
                print(f"{tarefa}: {numero}/{len(casos)} pares gravados", flush=True)
    return registros


def preparar_prompts(casos, tokenizer, *, num_ctx, max_new_tokens):
    """Recusa estouro antes de fazer qualquer inferência, sem cortar o contexto."""
    comprimentos = []
    for caso in casos:
        n = len(
            tokenizer.apply_chat_template(
                caso["mensagens"], tokenize=True, add_generation_prompt=True
            )
        )
        if n + max_new_tokens + 16 > num_ctx:
            raise ValueError(f"{caso['id']}: prompt {n} excede contexto; não truncar")
        comprimentos.append(n)
    return {"n": len(casos), "min": min(comprimentos), "max": max(comprimentos)}


def main():
    parser = argparse.ArgumentParser(description="A1/A2 pareados, spec 02")
    parser.add_argument("tarefa", choices=("A1", "A2"))
    parser.add_argument("--dados", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exportacao", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, default=Path("models/qwen-base"))
    parser.add_argument("--base", default="medassist-base")
    parser.add_argument("--ajustado", default="medassist-ft")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    from transformers import AutoTokenizer

    prompt = Path("src/medassist/assistant/prompts/sistema_v1.md")
    casos = (
        carregar_a1(args.dados, prompt.read_text(encoding="utf-8"))
        if args.tarefa == "A1"
        else carregar_a2(args.dados)
    )
    quantidade = 71 if args.tarefa == "A1" else 1000
    if len(casos) != quantidade:
        raise ValueError(f"{args.tarefa} exige {quantidade} casos nesta rodada")
    if args.tarefa == "A2":
        if sha256_arquivo(args.dados) != (
            "8b3276be8942ebbd77f3ddcda12c1749bf0e490045a736fd8438ee40cf37a41d"
        ):
            raise ValueError("PubMedQA diverge da versão oficial congelada")
    exportacao = json.loads(args.exportacao.read_text(encoding="utf-8"))
    if args.tarefa == "A1":
        esperado = exportacao["dataset"]["splits"]["test"]["sha256"]
        if sha256_arquivo(args.dados) != esperado:
            raise ValueError("teste A1 diverge do dataset do treino")
    opcoes = {
        "temperature": 0,
        "seed": 42,
        "num_ctx": 8192,
        "num_predict": 512 if args.tarefa == "A1" else 8,
    }
    tokenizer = AutoTokenizer.from_pretrained(
        args.tokenizer, local_files_only=True, trust_remote_code=False
    )
    comprimentos = preparar_prompts(
        casos, tokenizer, num_ctx=opcoes["num_ctx"], max_new_tokens=opcoes["num_predict"]
    )
    cliente = OllamaLocal()
    nomes = {"base": args.base, "ajustado": args.ajustado}
    identidades = {v: cliente.identidade(n) for v, n in nomes.items()}
    validar_modelos(identidades, exportacao)
    fontes = sorted(Path("src/medassist/evaluation").glob("*.py")) + [
        Path("src/medassist/safety/guardrails.py"),
        Path("src/medassist/finetune/dataset.py"),
        Path("src/medassist/finetune/artefatos.py"),
        Path("notebooks/ollama-qwen2.5.tmpl"),
        Path("notebooks/ollama-s2.json"),
    ]
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        raise ValueError("árvore modificada; congele o código antes da avaliação")
    receita = {
        "tarefa": args.tarefa,
        "dados_sha256": sha256_arquivo(args.dados),
        "dataset_versao": "v1.1" if args.tarefa == "A1" else "PQA-L",
        "pubmedqa_revisao": PUBMEDQA_REVISAO if args.tarefa == "A2" else None,
        "exportacao_sha256": sha256_arquivo(args.exportacao),
        "servidor_config": json.loads(Path("notebooks/ollama-s2.json").read_text()),
        "opcoes": opcoes,
        "identidades": identidades,
        "prompts_sha256": assinatura_receita([c["mensagens"] for c in casos]),
        "codigo": {str(p): sha256_arquivo(p) for p in fontes},
        "tokenizer_sha256": sha256_arquivo(args.tokenizer / "tokenizer.json"),
        "comprimentos_prompt": comprimentos,
        "ollama": cliente.api("/api/version"),
        "python": platform.python_version(),
        "transformers": importlib.metadata.version("transformers"),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    }
    assinatura = assinatura_receita(receita)
    mpath = args.out / "manifesto.json"
    if args.out.exists():
        if not args.resume or not mpath.exists():
            raise ValueError("diretório existente; use --resume da mesma rodada ou outro --out")
        anterior = json.loads(mpath.read_text())
        if anterior["assinatura"] != assinatura:
            raise ValueError("receita/digest mudou; retomada recusada")
    else:
        args.out.mkdir(parents=True)
    manifesto = {"status": "executando", "assinatura": assinatura, "receita": receita}
    salvar_json(mpath, manifesto)
    itens = executar_itens(
        casos,
        identidades,
        cliente,
        args.out,
        tarefa=args.tarefa,
        opcoes=opcoes,
        retomar=args.resume,
    )
    for v, nome in nomes.items():
        if cliente.identidade(nome) != identidades[v]:
            raise ValueError("modelo mudou durante a execução; rodada não concluída")
    resumo = {}
    for v in nomes:
        grupo = [r for r in itens if r["variante"] == v]
        resumo[v] = resumir_a1(grupo) if args.tarefa == "A1" else resumir_a2(grupo)
    if args.tarefa == "A2":
        pares = {c["id"]: {} for c in casos}
        for r in itens:
            pares[r["id"]][r["variante"]] = r["previsto"] == r["esperado"]
        resumo["pares"] = {
            "ambos_corretos": sum(p["base"] and p["ajustado"] for p in pares.values()),
            "so_base": sum(p["base"] and not p["ajustado"] for p in pares.values()),
            "so_ajustado": sum(not p["base"] and p["ajustado"] for p in pares.values()),
            "ambos_errados": sum(not p["base"] and not p["ajustado"] for p in pares.values()),
        }
    salvar_json(args.out / "metricas.json", resumo)
    salvar_json(args.out / "itens-metricas.json", itens)
    falhas = sum(bool(r["erro_tipo"]) for r in itens)
    manifesto.update(
        status="concluido" if not falhas else "incompleto_com_falhas",
        falhas_n=falhas,
        finalizado_em=datetime.now(UTC).isoformat(),
        artefatos={
            p.name: sha256_arquivo(p)
            for p in args.out.iterdir()
            if p.is_file() and p.name != "manifesto.json"
        },
    )
    salvar_json(mpath, manifesto)
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    if falhas:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
