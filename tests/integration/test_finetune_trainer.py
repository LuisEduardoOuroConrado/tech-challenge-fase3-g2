"""Ensaio opcional com pesos aleatórios locais; não baixa modelos nem usa GPU.

Sem a pilha do notebook, o CI pula este arquivo. A validação obrigatória dos
auxiliares continua nos testes unitários sem torch/transformers.
"""

import math

import pytest

pytest.importorskip("torch")
pytest.importorskip("trl")
pytest.importorskip("peft")

from tokenizers import Tokenizer, models, pre_tokenizers  # noqa: E402
from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast  # noqa: E402

from medassist.domain import SFTExample  # noqa: E402
from medassist.finetune.config import ConfigPiloto  # noqa: E402
from notebooks.colab_s1 import gerar_validacao, preparar_trainer  # noqa: E402


@pytest.mark.parametrize("pad_equals_eos", [False, True])
def test_sft_real_em_cpu_preserva_labels_e_salva_adapter(tmp_path, pad_equals_eos):
    vocab = {p: n for n, p in enumerate(["<unk>", "<pad>", "<eos>", "<s>", "<u>", "<a>"])}
    backend = Tokenizer(models.WordLevel(vocab=vocab, unk_token="<unk>"))
    backend.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=backend, unk_token="<unk>", pad_token="<pad>", eos_token="<eos>"
    )
    if pad_equals_eos:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.chat_template = (
        "{% for m in messages %}"
        "{% if m['role'] == 'system' %}<s> {% elif m['role'] == 'user' %}<u> "
        "{% else %}<a> {% endif %}{{ m['content'] }} <eos> "
        "{% endfor %}{% if add_generation_prompt %}<a> {% endif %}"
    )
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
    exemplo = SFTExample(
        instruction="pergunta",
        input="contexto",
        output="resposta [demo#1]",
        origem="protocolo",
        ref="demo#1",
        split="train",
    )
    longo = exemplo.model_copy(update={"instruction": "pergunta com mais palavras"})
    splits = {"train": [exemplo, longo], "val": [exemplo.model_copy(update={"split": "val"})]}
    config = ConfigPiloto(
        max_steps=1, max_length=128, gradient_accumulation_steps=1, max_new_tokens=2
    )
    trainer = preparar_trainer(model, tokenizer, splits, "sistema", config, tmp_path, use_cpu=True)
    batch = trainer.data_collator([trainer.train_dataset[i] for i in range(2)])
    assert (batch["labels"][batch["attention_mask"] == 0] == -100).all()
    assert (batch["labels"] == tokenizer.eos_token_id).sum() == 2  # só fim da resposta
    resultado = trainer.train()
    assert math.isfinite(resultado.training_loss)
    assert trainer.state.global_step == 1
    trainer.save_model(str(tmp_path / "adapter"))
    assert (tmp_path / "adapter/adapter_config.json").exists()
    assert (tmp_path / "adapter/adapter_model.safetensors").exists()
    respostas = gerar_validacao(trainer.model, tokenizer, splits["val"], "sistema", config)
    assert len(respostas) == 1 and respostas[0]["ref"] == "demo#1"
    import torch

    handle = trainer.model.get_base_model().lm_head.register_forward_hook(
        lambda module, args, output: torch.full_like(output, float("nan"))
    )
    try:
        with pytest.raises(FloatingPointError, match="logits inválidos"):
            gerar_validacao(trainer.model, tokenizer, splits["val"], "sistema", config)
    finally:
        handle.remove()
