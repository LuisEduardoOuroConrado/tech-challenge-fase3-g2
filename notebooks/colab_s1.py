"""Execução do notebook 01; dependências pesadas importadas só durante o treino.

A função preparar_trainer também permite validar o caminho SFT em CPU com pesos
aleatórios minúsculos. Isso não executa QLoRA nem avalia os candidatos reais.
"""

from __future__ import annotations

import importlib.metadata
import json
import platform
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from medassist.finetune.artefatos import (
    assinatura_receita,
    salvar_json,
    salvar_loss,
    sha256_arquivo,
    validar_historico,
)
from medassist.finetune.config import CANDIDATOS, ConfigPiloto
from medassist.finetune.dataset import carregar_splits, mensagens_sft, tokenizar_sft


def preparar_trainer(model, tokenizer, splits, sistema, config, destino, *, use_cpu=False):
    """Mesmo SFTTrainer/LoRA e collator para o piloto CUDA e o ensaio técnico em CPU."""
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import DataCollatorForSeq2Seq
    from trl import SFTConfig, SFTTrainer

    if not splits["train"] or not splits["val"]:
        raise ValueError("o piloto exige ao menos um exemplo de train e de val")
    datasets = {
        split: Dataset.from_list(
            [
                tokenizar_sft(e, sistema, tokenizer, max_length=config.max_length)
                for e in splits[split]
            ]
        )
        for split in ("train", "val")
    }
    if getattr(model, "is_loaded_in_4bit", False):
        model = prepare_model_for_kbit_training(
            model, gradient_checkpointing_kwargs={"use_reentrant": False}
        )
    model = get_peft_model(
        model,
        LoraConfig(
            r=config.lora_r,
            lora_alpha=config.lora_alpha,
            lora_dropout=config.lora_dropout,
            target_modules="all-linear",
            bias="none",
            task_type="CAUSAL_LM",
        ),
    )
    model.config.use_cache = False
    args = SFTConfig(
        output_dir=str(destino),
        max_steps=config.max_steps,
        per_device_train_batch_size=config.batch_size,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=config.gradient_accumulation_steps,
        learning_rate=config.learning_rate,
        seed=config.seed,
        data_seed=config.seed,
        # O autocast FP16 produziu NaN no Qwen/T4; compute NF4 segue em FP16.
        fp16=False,
        bf16=False,
        use_cpu=use_cpu,
        gradient_checkpointing=not use_cpu,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        optim="adamw_torch" if use_cpu else "paged_adamw_8bit",
        logging_steps=1,
        logging_nan_inf_filter=False,
        eval_strategy="steps",
        eval_steps=config.max_steps,
        save_strategy="steps",
        save_steps=min(5, config.max_steps),
        save_total_limit=2,
        report_to="none",
        max_length=None,
        packing=False,
        completion_only_loss=False,
        dataset_kwargs={"skip_prepare_dataset": True},
        remove_unused_columns=False,
    )
    return SFTTrainer(
        model=model,
        args=args,
        train_dataset=datasets["train"],
        eval_dataset=datasets["val"],
        processing_class=tokenizer,
        # Preserva os labels preparados; padding nunca contribui para a loss.
        data_collator=DataCollatorForSeq2Seq(tokenizer, label_pad_token_id=-100),
    )


def gerar_validacao(model, tokenizer, exemplos, sistema, config):
    """Geração greedy sem o gabarito; somente o split val é passado pelo chamador."""
    import torch

    def exigir_logits_validos(input_ids, scores):
        # -inf pode ser uma máscara legítima; NaN, +inf ou todos -inf são inválidos.
        invalido = (
            torch.isnan(scores).any()
            or torch.isposinf(scores).any()
            or torch.isneginf(scores).all(dim=-1).any()
        )
        if invalido:
            raise FloatingPointError(
                "logits inválidos na geração; não registrar resposta como válida"
            )
        return scores

    model.eval()
    respostas = []
    for exemplo in exemplos:
        mensagens = mensagens_sft(exemplo, sistema)[:-1]
        entrada = tokenizer.apply_chat_template(
            mensagens, tokenize=True, add_generation_prompt=True, return_tensors="pt"
        ).to(model.device)
        with torch.inference_mode():
            saida = model.generate(
                input_ids=entrada,
                attention_mask=torch.ones_like(entrada),
                do_sample=False,
                max_new_tokens=config.max_new_tokens,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=model.generation_config.eos_token_id,
                use_cache=True,
                logits_processor=[exigir_logits_validos],
            )
        respostas.append(
            {
                "ref": exemplo.ref,
                "instruction": exemplo.instruction,
                "input": exemplo.input,
                "esperado": exemplo.output,
                "gerado": tokenizer.decode(saida[0, entrada.shape[1] :], skip_special_tokens=True),
            }
        )
    return respostas


def executar_piloto(model_id, caminhos, config, destino, *, fixtures, retomar=False):
    """Executa um candidato e grava sucesso/falha; não escolhe o vencedor."""
    import torch
    from huggingface_hub import HfApi
    from peft import prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, set_seed
    from transformers.trainer_utils import get_last_checkpoint

    if model_id not in CANDIDATOS:
        raise ValueError("use um dos candidatos da spec 02")
    destino = Path(destino)
    manifesto_path = destino / "manifesto.json"
    if destino.exists() and not retomar:
        raise ValueError("diretório já existe; use outra rodada ou retomar=True")
    anterior = json.loads(manifesto_path.read_text()) if retomar else None
    if anterior and anterior["status"] == "concluido":
        raise ValueError("rodada já concluída; use outro diretório")
    if not torch.cuda.is_available():
        raise RuntimeError("selecione GPU T4 em Ambiente de execução → Alterar tipo")
    raiz = Path.cwd()
    splits = carregar_splits(caminhos)
    if not splits["train"] or not splits["val"]:
        raise ValueError("train e val são obrigatórios; não reutilize train como val")
    prompt_path = raiz / "src/medassist/assistant/prompts/sistema_v1.md"
    sistema = prompt_path.read_text(encoding="utf-8")
    revisao = config.revisoes.get(model_id)
    if anterior and not revisao:
        revisao = anterior["receita"]["revisao"]
    revisao = HfApi().model_info(model_id, revision=revisao or "main").sha
    fontes = sorted((raiz / "src/medassist/finetune").glob("*.py")) + [
        raiz / "notebooks/colab_s1.py",
        raiz / "notebooks/01_finetune_colab.ipynb",
    ]
    receita = {
        "modelo": model_id,
        "revisao": revisao,
        "config": config.model_dump(),
        "dados": [{"arquivo": str(p), "sha256": sha256_arquivo(p)} for p in caminhos],
        "prompt_sha256": sha256_arquivo(prompt_path),
        "codigo": {str(p.relative_to(raiz)): sha256_arquivo(p) for p in fontes},
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "fixtures": fixtures,
    }
    assinatura = assinatura_receita(receita)
    if anterior and anterior["assinatura"] != assinatura:
        raise ValueError("receita mudou; não retome checkpoint com dados/código/config diferentes")
    pasta_checkpoints = destino / "checkpoints"
    checkpoint = (
        get_last_checkpoint(str(pasta_checkpoints))
        if retomar and pasta_checkpoints.is_dir()
        else None
    )
    if retomar and not checkpoint:
        raise ValueError("não há checkpoint salvo para retomar")
    manifesto = {
        "status": "executando",
        "iniciado_em": datetime.now(UTC).isoformat(),
        "assinatura": assinatura,
        "receita": receita,
        "contagens": {k: len(v) for k, v in splits.items()},
        "test_usado": False,
        "python": platform.python_version(),
        "versoes": {
            p: importlib.metadata.version(p)
            for p in (
                "torch",
                "transformers",
                "peft",
                "trl",
                "bitsandbytes",
                "datasets",
                "accelerate",
            )
        },
        "gpu": torch.cuda.get_device_name(0),
        "cuda": torch.version.cuda,
        "checkpoint_retomado": checkpoint,
        "arvore_modificada": bool(
            subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()
        ),
    }
    if not retomar:
        destino.mkdir(parents=True, exist_ok=False)
    salvar_json(manifesto_path, manifesto)
    salvar_json(
        destino / "ambiente.json",
        {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
    )
    inicio = time.perf_counter()
    trainer = None
    try:
        set_seed(config.seed)
        torch.cuda.reset_peak_memory_stats()
        tokenizer = AutoTokenizer.from_pretrained(
            model_id, revision=revisao, trust_remote_code=False
        )
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token
        tokenizer.padding_side = "right"
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            revision=revisao,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=torch.float16,
            device_map={"": 0},
            attn_implementation="eager",
            quantization_config=BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16,
            ),
        )
        # Mesma preparação numérica na base e no ajustado: camadas não quantizadas
        # em FP32; sem isto a base gerou apenas '!' no Qwen/T4 (revisão de 11/12).
        model = prepare_model_for_kbit_training(
            model, gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        # Verificar tamanho antes de gerar; recusa exemplos longos sem consumir treino.
        for split in ("train", "val"):
            for exemplo in splits[split]:
                tokenizar_sft(exemplo, sistema, tokenizer, max_length=config.max_length)
        base = gerar_validacao(model, tokenizer, splits["val"], sistema, config)
        salvar_json(destino / "respostas-base-val.json", base)
        trainer = preparar_trainer(
            model, tokenizer, splits, sistema, config, destino / "checkpoints"
        )
        torch.cuda.synchronize()
        inicio_treino = time.perf_counter()
        resultado = trainer.train(resume_from_checkpoint=checkpoint)
        torch.cuda.synchronize()
        manifesto["treino_segundos"] = time.perf_counter() - inicio_treino
        validar_historico(trainer.state.log_history)
        manifesto["metricas"] = resultado.metrics
        trainer.save_model(str(destino / "adapter"))
        tokenizer.save_pretrained(str(destino / "adapter"))
        ajustado = gerar_validacao(trainer.model, tokenizer, splits["val"], sistema, config)
        salvar_json(destino / "respostas-val.json", {"base": base, "ajustado": ajustado})
        salvar_loss(destino / "loss.csv", trainer.state.log_history)
        manifesto["status"] = "concluido"
        manifesto["revisao_humana"] = "pendente; não escolher modelo automaticamente"
    except Exception as erro:
        manifesto["status"] = "falhou"
        # Mensagens de bibliotecas de autenticação podem conter URLs privadas; só o tipo vai ao git.
        manifesto["erro_tipo"] = type(erro).__name__
        if trainer is not None:
            salvar_loss(destino / "loss.csv", trainer.state.log_history)
        raise
    finally:
        manifesto["total_segundos"] = time.perf_counter() - inicio
        manifesto["pico_vram_alocada_gib"] = torch.cuda.max_memory_allocated() / 2**30
        manifesto["pico_vram_reservada_gib"] = torch.cuda.max_memory_reserved() / 2**30
        manifesto["finalizado_em"] = datetime.now(UTC).isoformat()
        manifesto["artefatos"] = {
            p.name: sha256_arquivo(p)
            for p in destino.glob("*")
            if p.is_file() and p.name != "manifesto.json"
        }
        salvar_json(manifesto_path, manifesto)
    return manifesto


def main():
    """Entrada do subprocesso isolado usado pelo notebook."""
    import argparse

    parser = argparse.ArgumentParser(description="Piloto QLoRA S1 — spec 02")
    parser.add_argument("--model", choices=CANDIDATOS, required=True)
    parser.add_argument("--data", type=Path, action="append", required=True)
    parser.add_argument("--config", type=Path, default=Path("notebooks/qlora-s1.json"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fixtures", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = ConfigPiloto.model_validate_json(args.config.read_text(encoding="utf-8"))
    try:
        resultado = executar_piloto(
            args.model, args.data, config, args.out, fixtures=args.fixtures, retomar=args.resume
        )
    except Exception as erro:
        if not (args.out / "manifesto.json").exists():
            salvar_json(
                args.out / "preflight-falha.json",
                {
                    "status": "falhou_antes_do_treino",
                    "modelo": args.model,
                    "erro_tipo": type(erro).__name__,
                    "fixtures": args.fixtures,
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )
        print(f"Falha no piloto: {type(erro).__name__}; confira GPU, acesso HF e dados.")
        if isinstance(erro, (ValueError, FileNotFoundError)):
            print(str(erro))
        raise SystemExit(1) from None
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
