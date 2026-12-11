"""Retomada real e opcional do SFTTrainer/LoRA em CPU, sem download de pesos.

Executar a partir da raiz do repositório com ``python -m pytest``. O primeiro
trainer mantém max_steps=2, mas um callback interrompe após salvar checkpoint-1.
O segundo reconstrói o modelo-base local e retoma esse checkpoint até o passo 2.
Isto valida a persistência do trainer; não valida QLoRA/CUDA nem o CLI de GPU.
"""

import json
import math

import pytest

pytest.importorskip("torch")
pytest.importorskip("trl")
pytest.importorskip("peft")

from tokenizers import Tokenizer, models, pre_tokenizers  # noqa: E402
from transformers import (  # noqa: E402
    LlamaConfig,
    LlamaForCausalLM,
    PreTrainedTokenizerFast,
    TrainerCallback,
    set_seed,
)
from transformers.trainer_utils import get_last_checkpoint  # noqa: E402

from medassist.domain import SFTExample  # noqa: E402
from medassist.finetune.artefatos import validar_historico  # noqa: E402
from medassist.finetune.config import ConfigPiloto  # noqa: E402
from notebooks.colab_s1 import preparar_trainer  # noqa: E402


class PararDepoisDoPrimeiroCheckpoint(TrainerCallback):
    """Interrupção controlada: preserva receita, otimizador e estado aleatório."""

    def on_step_end(self, args, state, control, **kwargs):
        if state.global_step == 1:
            control.should_save = True
            control.should_training_stop = True
        return control


def test_retoma_checkpoint_real_em_cpu_ate_o_segundo_passo(tmp_path):
    vocab = {
        palavra: indice
        for indice, palavra in enumerate(
            [
                "<unk>",
                "<pad>",
                "<eos>",
                "<s>",
                "<u>",
                "<a>",
                "sistema",
                "pergunta",
                "contexto",
                "resposta",
                "outra",
                "longa",
                "[demo#1]",
            ]
        )
    }
    backend = Tokenizer(models.WordLevel(vocab=vocab, unk_token="<unk>"))
    backend.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=backend, unk_token="<unk>", pad_token="<pad>", eos_token="<eos>"
    )
    tokenizer.chat_template = (
        "{% for m in messages %}"
        "{% if m['role'] == 'system' %}<s> {% elif m['role'] == 'user' %}<u> "
        "{% else %}<a> {% endif %}{{ m['content'] }} <eos> "
        "{% endfor %}{% if add_generation_prompt %}<a> {% endif %}"
    )
    exemplo = SFTExample(
        instruction="pergunta",
        input="contexto",
        output="resposta [demo#1]",
        origem="protocolo",
        ref="demo#1",
        split="train",
    )
    splits = {
        "train": [exemplo, exemplo.model_copy(update={"instruction": "outra pergunta longa"})],
        "val": [exemplo.model_copy(update={"instruction": "outra pergunta", "split": "val"})],
    }
    config = ConfigPiloto(
        max_steps=2, max_length=128, gradient_accumulation_steps=1, max_new_tokens=2
    )
    destino = tmp_path / "checkpoints"

    def novo_trainer():
        # O checkpoint PEFT contém o adapter, não os pesos da base. Recriar a
        # mesma base aleatória equivale a recarregar a revisão fixa no piloto HF.
        set_seed(config.seed)
        model = LlamaForCausalLM(
            LlamaConfig(
                vocab_size=len(vocab),
                hidden_size=16,
                intermediate_size=32,
                num_hidden_layers=1,
                num_attention_heads=2,
                num_key_value_heads=2,
                max_position_embeddings=128,
                eos_token_id=tokenizer.eos_token_id,
                pad_token_id=tokenizer.pad_token_id,
            )
        )
        return preparar_trainer(model, tokenizer, splits, "sistema", config, destino, use_cpu=True)

    interrompido = novo_trainer()
    interrompido.add_callback(PararDepoisDoPrimeiroCheckpoint())
    primeiro = interrompido.train()
    assert interrompido.args.max_steps == 2
    assert interrompido.state.global_step == 1
    assert math.isfinite(primeiro.training_loss)
    checkpoint = destino / "checkpoint-1"
    assert get_last_checkpoint(str(destino)) == str(checkpoint)
    assert json.loads((checkpoint / "trainer_state.json").read_text())["global_step"] == 1
    for nome in (
        "adapter_model.safetensors",
        "adapter_config.json",
        "optimizer.pt",
        "scheduler.pt",
        "rng_state.pth",
    ):
        assert (checkpoint / nome).is_file(), nome

    retomado = novo_trainer()
    segundo = retomado.train(resume_from_checkpoint=str(checkpoint))
    assert retomado.args.max_steps == 2
    assert retomado.state.global_step == 2
    assert math.isfinite(segundo.training_loss)
    # O histórico do checkpoint é restaurado; aparece apenas um passo novo.
    perdas = [r for r in retomado.state.log_history if "loss" in r]
    assert [r["step"] for r in perdas] == [1, 2]
    validar_historico(retomado.state.log_history)
    assert (destino / "checkpoint-2/trainer_state.json").is_file()
    retomado.save_model(str(tmp_path / "adapter"))
    assert (tmp_path / "adapter/adapter_config.json").is_file()
    assert (tmp_path / "adapter/adapter_model.safetensors").is_file()
