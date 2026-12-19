"""Merge seguro em FP32 → GGUF F16 → Q4_K_M; pesos ficam em models/ (spec 02)."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from medassist.finetune.artefatos import salvar_json

MODELO = "Qwen/Qwen2.5-1.5B-Instruct"
REVISAO = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"


def hash_arquivo(p):
    """Hash por blocos: não mantém um GGUF inteiro em RAM."""
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for bloco in iter(lambda: f.read(2**20), b""):
            h.update(bloco)
    return h.hexdigest()


def validar_backup(treino, dataset):
    """Valida transporte do adapter e identidade do treino, sem confiar no nome do ZIP."""
    backup = json.loads((treino / "backup.json").read_text())
    essenciais = {
        "manifesto.json",
        "adapter/adapter_model.safetensors",
        "adapter/adapter_config.json",
    }
    if not essenciais <= set(backup["arquivos"]):
        raise ValueError("backup sem manifesto, configuração ou pesos do adapter")
    if backup["dataset"] != dataset:
        raise ValueError("dataset declarado no backup diverge da v1.1")
    for nome, info in backup["arquivos"].items():
        p = treino / nome
        if not p.resolve().is_relative_to(treino.resolve()):
            raise ValueError("caminho fora do backup")
        if p.stat().st_size != info["bytes"] or hash_arquivo(p) != info["sha256"]:
            raise ValueError(f"backup divergente: {nome}")
    m = json.loads((treino / "manifesto.json").read_text())
    if m["status"] != "concluido" or m["test_usado"] or m["receita"]["fixtures"]:
        raise ValueError("treino não concluído ou não é a rodada de dataset da S2")
    if m["receita"]["modelo"] != MODELO or m["receita"]["revisao"] != REVISAO:
        raise ValueError("modelo/revisão do adapter divergem da base")
    hashes = {d["sha256"] for d in m["receita"]["dados"]}
    if hashes != {d["sha256"] for d in dataset["splits"].values()}:
        raise ValueError("dados do treino divergem da v1.1 congelada")
    if m["contagens"] != {s: d["n"] for s, d in dataset["splits"].items()}:
        raise ValueError("contagens do treino divergem da v1.1")
    return m


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variante", choices=("base", "ajustado"))
    parser.add_argument("--base", type=Path, default=Path("models/qwen-base"))
    parser.add_argument("--treino", type=Path, default=Path("models/s2/treino"))
    parser.add_argument("--out", type=Path, default=Path("models/s2/exportacao"))
    parser.add_argument("--llama-cpp", type=Path, default=Path("models/tools/llama.cpp"))
    parser.add_argument("--quantizador", default="llama-quantize")
    args = parser.parse_args()
    dataset = json.loads(Path("notebooks/dataset-s2.json").read_text())
    revisao_conversor = subprocess.check_output(
        ["git", "-C", str(args.llama_cpp), "rev-parse", "HEAD"], text=True
    ).strip()
    if subprocess.check_output(
        ["git", "-C", str(args.llama_cpp), "status", "--porcelain"], text=True
    ).strip():
        raise ValueError("árvore do conversor modificada")
    base_congelada = json.loads(Path("notebooks/modelo-s2.json").read_text())
    for nome, esperado in base_congelada["arquivos"].items():
        if hash_arquivo(args.base / nome) != esperado:
            raise ValueError(f"arquivo da base diverge da revisão fixada: {nome}")
    destino = args.out / args.variante
    if destino.exists():
        raise ValueError("exportação já existe; use outro --out")
    manifesto_path = args.out / "manifesto.json"
    manifesto = (
        json.loads(manifesto_path.read_text())
        if manifesto_path.exists()
        else {
            "modelo": MODELO,
            "revisao": REVISAO,
            "dataset": dataset,
            "base_arquivos": base_congelada["arquivos"],
            "conversor_revisao": revisao_conversor,
            "modelos": {},
            "quantizador_sha256": hash_arquivo(shutil.which(args.quantizador)),
            "versoes": {
                p: importlib.metadata.version(p) for p in ("torch", "transformers", "peft")
            },
        }
    )
    if manifesto["conversor_revisao"] != revisao_conversor:
        raise ValueError("conversor mudou entre base e ajustado")
    if manifesto["quantizador_sha256"] != hash_arquivo(shutil.which(args.quantizador)):
        raise ValueError("quantizador mudou entre base e ajustado")
    if manifesto.get("base_arquivos", base_congelada["arquivos"]) != base_congelada["arquivos"]:
        raise ValueError("arquivos da base mudaram entre as exportações")
    manifesto["base_arquivos"] = base_congelada["arquivos"]
    versoes = {p: importlib.metadata.version(p) for p in ("torch", "transformers", "peft")}
    if manifesto["versoes"] != versoes or manifesto["dataset"] != dataset:
        raise ValueError("ambiente ou dataset mudou entre base e ajustado")
    template_path = Path("notebooks/ollama-qwen2.5.tmpl")
    template_sha = hash_arquivo(template_path)
    if manifesto.get("template_sha256", template_sha) != template_sha:
        raise ValueError("template mudou entre base e ajustado")
    manifesto["template_sha256"] = template_sha
    if args.variante == "ajustado" and "base" not in manifesto["modelos"]:
        raise ValueError("exporte a base primeiro para congelar as mesmas ferramentas")
    m = validar_backup(args.treino, dataset) if args.variante == "ajustado" else None
    destino.mkdir(parents=True, exist_ok=False)
    origem = args.base
    if args.variante == "ajustado":
        manifesto["treino_manifesto_sha256"] = hash_arquivo(args.treino / "manifesto.json")
        manifesto["treino_commit"] = m["receita"]["commit"]
        manifesto["adapter_sha256"] = hash_arquivo(
            args.treino / "adapter/adapter_model.safetensors"
        )
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        modelo = AutoModelForCausalLM.from_pretrained(
            args.base,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=torch.float32,
        )
        peft = PeftModel.from_pretrained(
            modelo,
            args.treino / "adapter",
            is_trainable=False,
            local_files_only=True,
            use_safetensors=True,
        )
        mesclado = peft.merge_and_unload(safe_merge=True)
        origem = destino / "mesclado"
        mesclado.to(dtype=torch.float16).save_pretrained(origem, safe_serialization=True)
        AutoTokenizer.from_pretrained(args.base, local_files_only=True).save_pretrained(origem)
        del peft, modelo, mesclado
        gc.collect()
    conversor = args.llama_cpp / "convert_hf_to_gguf.py"
    f16, quantizado = destino / "modelo-f16.gguf", destino / "modelo-Q4_K_M.gguf"
    comandos = [
        [sys.executable, str(conversor), str(origem), "--outfile", str(f16), "--outtype", "f16"],
        [args.quantizador, str(f16), str(quantizado), "Q4_K_M", "8"],
    ]
    with (destino / "conversao.log").open("w") as log:
        for comando in comandos:
            subprocess.run(comando, check=True, stdout=log, stderr=subprocess.STDOUT)
    modelfile = destino / "Modelfile"
    modelfile.write_text(
        f'FROM {quantizado.resolve()}\nTEMPLATE """'
        + Path("notebooks/ollama-qwen2.5.tmpl").read_text().rstrip("\n")
        + '"""\n'
        + "PARAMETER temperature 0\nPARAMETER seed 42\nPARAMETER num_ctx 8192\n"
        'PARAMETER stop "<|im_end|>"\nPARAMETER stop "<|endoftext|>"\n',
        encoding="utf-8",
    )
    manifesto["modelos"][args.variante] = {
        "gguf_sha256": hash_arquivo(quantizado),
        "gguf_bytes": quantizado.stat().st_size,
        "f16_sha256": hash_arquivo(f16),
        "modelfile_sha256": hash_arquivo(modelfile),
        "conversao_log_sha256": hash_arquivo(destino / "conversao.log"),
        "comandos": comandos,
        "quantizacao": "Q4_K_M",
        "exportado_em": datetime.now(UTC).isoformat(),
    }
    salvar_json(manifesto_path, manifesto)
    print(f"Exportado {args.variante}: {quantizado}; manifesto: {manifesto_path}")


if __name__ == "__main__":
    main()
