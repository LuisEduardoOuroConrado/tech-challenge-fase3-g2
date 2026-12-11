"""Invariantes da entrada SFT: splits, ausência de vazamento e máscara da resposta."""

import json
from pathlib import Path

import pytest

from medassist.domain import SFTExample
from medassist.finetune.dataset import carregar_splits, mensagens_sft, tokenizar_sft


class TokenizerDeterministico:
    """Template por caracteres, com marcador de fim de turno distinto do prompt."""

    def apply_chat_template(self, conversation, *, tokenize, add_generation_prompt):
        texto = "".join(f"<{m['role']}>{m['content']}<fim>" for m in conversation)
        if add_generation_prompt:
            texto += "<assistant>"
        return list(map(ord, texto))


def gravar(tmp_path, exemplos):
    caminho = tmp_path / "dados.jsonl"
    caminho.write_text(
        "\n".join(json.dumps(e.model_dump(), ensure_ascii=False) for e in exemplos) + "\n",
        encoding="utf-8",
    )
    return caminho


def test_preserva_contratos_e_splits(tmp_path, sft_exemplos):
    splits = carregar_splits([gravar(tmp_path, sft_exemplos)])
    assert [splits[s][0] for s in ("train", "val", "test")] == sft_exemplos


@pytest.mark.parametrize("split", ["train", "val", "test"])
def test_rejeita_pergunta_repetida_apos_normalizar(tmp_path, sft_exemplos, split):
    primeiro = sft_exemplos[0]
    repetido = primeiro.model_copy(
        update={"instruction": "  " + primeiro.instruction.upper() + "\n", "split": split}
    )
    with pytest.raises(ValueError, match="pergunta repetida"):
        carregar_splits([gravar(tmp_path, [primeiro, repetido])])


def test_detecta_vazamento_entre_arquivos(tmp_path, sft_exemplos):
    primeiro = gravar(tmp_path, [sft_exemplos[0]])
    outro = tmp_path / "val.jsonl"
    outro.write_text(
        sft_exemplos[0].model_copy(update={"split": "val"}).model_dump_json(), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="pergunta repetida"):
        carregar_splits([primeiro, outro])


def test_contexto_diferente_nao_e_mesma_pergunta(tmp_path, sft_exemplos):
    exemplo = sft_exemplos[0]
    outro = exemplo.model_copy(update={"input": "outro contexto", "split": "val"})
    splits = carregar_splits([gravar(tmp_path, [exemplo, outro])])
    assert len(splits["train"]) == len(splits["val"]) == 1


@pytest.mark.parametrize("conteudo", ["{", '{"instruction": "segredo"}', "null", "[]"])
def test_erro_tem_localizacao_sem_revelar_dados(tmp_path, conteudo):
    caminho = tmp_path / "invalido.jsonl"
    caminho.write_text("\n" + conteudo, encoding="utf-8")
    with pytest.raises(ValueError, match=r"invalido.jsonl:2: SFTExample inválido") as erro:
        carregar_splits([caminho])
    assert "segredo" not in str(erro.value)


def test_rejeita_split_invalido_e_campos_desconhecidos(tmp_path, sft_exemplos):
    for alteracao in ({"split": "validation"}, {"paciente_nome": "segredo"}):
        caminho = tmp_path / "invalido.jsonl"
        caminho.write_text(
            json.dumps({**sft_exemplos[0].model_dump(), **alteracao}), encoding="utf-8"
        )
        with pytest.raises(ValueError, match="SFTExample inválido"):
            carregar_splits([caminho])


def test_entrada_vazia_e_arquivo_ausente(tmp_path):
    with pytest.raises(ValueError, match="ao menos um"):
        carregar_splits([])
    vazio = tmp_path / "vazio.jsonl"
    vazio.write_text("\n  \n", encoding="utf-8")
    with pytest.raises(ValueError, match="sem exemplos"):
        carregar_splits([vazio])
    with pytest.raises(FileNotFoundError):
        carregar_splits([tmp_path / "ausente.jsonl"])


def test_chat_preserva_alvo_e_nao_vaza_gabarito_no_prompt(sft_exemplos):
    exemplo = sft_exemplos[2]
    mensagens = mensagens_sft(exemplo, "sistema@v1")
    assert [m["role"] for m in mensagens] == ["system", "user", "assistant"]
    assert exemplo.input in mensagens[1]["content"]
    assert mensagens[2]["content"] == exemplo.output
    assert exemplo.output not in mensagens[1]["content"]
    assert sft_exemplos[0].instruction == mensagens_sft(sft_exemplos[0], "s")[1]["content"]
    with pytest.raises(ValueError, match="sistema vazio"):
        mensagens_sft(exemplo, " ")


def test_mascara_prompt_mantem_resposta_e_fim_de_turno(sft_exemplos):
    exemplo = sft_exemplos[0]
    tokens = tokenizar_sft(exemplo, "s", TokenizerDeterministico(), max_length=2000)
    labels = tokens["labels"]
    fronteira = next(i for i, label in enumerate(labels) if label != -100)
    assert all(label == -100 for label in labels[:fronteira])
    assert labels[fronteira:] == tokens["input_ids"][fronteira:]
    assert "".join(map(chr, labels[fronteira:])) == exemplo.output + "<fim>"
    assert tokens["attention_mask"] == [1] * len(labels)


def test_nao_trunca_resposta_ou_fonte(sft_exemplos):
    with pytest.raises(ValueError, match="sem truncar"):
        tokenizar_sft(sft_exemplos[0], "s", TokenizerDeterministico(), max_length=32)
    with pytest.raises(ValueError, match="positivo"):
        tokenizar_sft(sft_exemplos[0], "s", TokenizerDeterministico(), max_length=0)


def test_rejeita_template_incompativel(sft_exemplos):
    class TokenizerIncompativel(TokenizerDeterministico):
        def apply_chat_template(self, conversation, *, tokenize, add_generation_prompt):
            return [1, 2] if add_generation_prompt else [3, 4, 5]

    with pytest.raises(ValueError, match="prefixo incompatível"):
        tokenizar_sft(sft_exemplos[0], "s", TokenizerIncompativel(), max_length=100)


def test_rejeita_resposta_sem_tokens(sft_exemplos):
    class TokenizerSemResposta(TokenizerDeterministico):
        def apply_chat_template(self, conversation, *, tokenize, add_generation_prompt):
            return [1, 2]

    with pytest.raises(ValueError, match="sem tokens"):
        tokenizar_sft(sft_exemplos[0], "s", TokenizerSemResposta(), max_length=100)


def test_fixture_original_continua_no_contrato():
    caminho = Path("tests/fixtures/sft_exemplos.jsonl")
    assert all(isinstance(e, SFTExample) for s in carregar_splits([caminho]).values() for e in s)
