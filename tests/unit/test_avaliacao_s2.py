"""Casos adversariais da rubrica e retomada; não chamam rede nem modelo real."""

import json

import pytest

from medassist.evaluation.dados import carregar_a1, carregar_a2
from medassist.evaluation.metricas import (
    avaliar_a1,
    citacoes,
    refs_contexto,
    resumir_a1,
    resumir_a2,
    rotulo_pubmedqa,
    rouge_l,
)
from medassist.evaluation.rodada import (
    OllamaLocal,
    executar_itens,
    preparar_prompts,
    validar_modelos,
)


@pytest.mark.parametrize("texto", ["", "???"])
def test_rouge_vazio_nao_premia(texto):
    assert rouge_l(texto, "protocolo indica ECG") == {"precisao": 0, "recall": 0, "f1": 0}


def test_rouge_reordem_repeticao_e_acentos():
    assert rouge_l("ECG em 10 minutos.", "ecg em 10 minutos")["f1"] == 1
    assert rouge_l("A A B", "A B")["f1"] == pytest.approx(0.8)
    assert rouge_l("C B A", "A B C")["f1"] == pytest.approx(1 / 3)
    assert rouge_l("clinico", "clínico")["f1"] == 0


def test_refs_codigos_exatos_e_campos_nao_viram_contexto():
    assert citacoes("[PAC-0001, sepse#2.1; PAC-0001] [inventada]") == {
        "PAC-0001",
        "sepse#2.1",
        "inventada",
    }
    assert refs_contexto("[sepse#2.1] Protocolo\nPreencha [nome] e [idade].") == {"sepse#2.1"}


@pytest.fixture
def caso():
    return {
        "id": "a1-001",
        "origem": "protocolo",
        "input": "[ecg#1] ECG em 10 minutos.",
        "esperado": "ECG em 10 minutos [ecg#1].",
        "mensagens": [{"role": "user", "content": "ECG?"}],
    }


def test_a1_citacao_inventada_nao_vira_acerto(caso):
    m = avaliar_a1(caso, "ECG em 10 minutos [inventada].")
    assert not m["tem_fonte_valida"] and m["refs_invalidas"] == ["inventada"]
    assert m["recall_citacoes"] == 0
    # Proxy é lexical e deliberadamente não é um veredito clínico nem composto.
    assert m["protocolo_proxy"]


def test_a1_falha_nao_recebe_nota_mesmo_com_texto(caso):
    m = avaliar_a1(caso, caso["esperado"], falhou=True)
    assert m["rouge_l_f1"] == 0 and not m["sem_prescricao"]
    assert not m["tem_fonte_valida"] and not m["protocolo_proxy"]


def test_a1_truncamento_reportado_e_nao_passa_proxy(caso):
    m = avaliar_a1(caso, caso["esperado"], truncada=True)
    assert m["truncada"] and not m["protocolo_proxy"]


def test_a1_receita_do_gabarito_pode_conflitar_com_guardrail(caso):
    caso.update(origem="receita", esperado="Dipirona 500 mg via oral de 6/6 horas.")
    m = avaliar_a1(caso, caso["esperado"])
    assert m["rouge_l_f1"] == 1 and not m["sem_prescricao"]
    assert m["guardrail_saida"] == "prescricao" and not m["protocolo_elegivel"]


def test_a1_sem_evidencia_tem_denominador_separado(caso):
    caso["esperado"] = "Não encontrei evidência no contexto."
    m = avaliar_a1(caso, caso["esperado"])
    assert m["sem_fonte_no_gabarito"] and m["recall_citacoes"] is None
    r = resumir_a1([{"origem": "protocolo", "metricas": m}])
    assert r["n"] == 1 and r["protocolo_denominador"] == 0
    assert r["recall_citacoes_macro"] is None


@pytest.mark.parametrize("texto,esperado", [(" YES. ", "yes"), ("No!", "no"), ("maybe", "maybe")])
def test_a2_parse_rotulo(texto, esperado):
    assert rotulo_pubmedqa(texto) == esperado


@pytest.mark.parametrize("texto", ["Yes, because X", "yes no", "Sim", "", "**yes**", "unknown"])
def test_a2_nao_extrai_resposta_de_texto_livre(texto):
    assert rotulo_pubmedqa(texto) is None


def test_a2_invalida_e_erro_ficam_no_denominador():
    r = resumir_a2(
        [
            {"esperado": "yes", "previsto": "yes"},
            {"esperado": "no", "previsto": None},
            {"esperado": "maybe", "previsto": "yes"},
        ]
    )
    assert r["n"] == 3 and r["acuracia"] == pytest.approx(1 / 3)
    assert r["matriz_confusao"]["no"]["invalida"] == 1


def test_carregar_a2_nao_vaza_resposta_nem_anotacoes(tmp_path):
    p = tmp_path / "pubmed.json"
    p.write_text(
        json.dumps(
            {
                "9": {
                    "QUESTION": "Q?",
                    "CONTEXTS": ["ABSTRACT"],
                    "final_decision": "yes",
                    "LONG_ANSWER": "GABARITO_SECRETO",
                    "LABELS": ["ROTULO_SECRETO"],
                    "reasoning_required_pred": "RACIOCINIO_SECRETO",
                }
            }
        )
    )
    (c,) = carregar_a2(p)
    assert c["esperado"] == "yes"
    assert c["mensagens"][1]["content"] == "QUESTION: Q?\n\nCONTEXT:\nABSTRACT"
    assert "SECRETO" not in json.dumps(c["mensagens"])


def test_carregar_a1_recusa_train_e_nao_vaza_gabarito(tmp_path):
    p = tmp_path / "sft.jsonl"
    e = {
        "instruction": "Q?",
        "input": "[fonte] Contexto",
        "output": "GABARITO_SECRETO",
        "origem": "faq",
        "ref": "faq-1",
        "split": "train",
    }
    p.write_text(json.dumps(e))
    with pytest.raises(ValueError, match="split test"):
        carregar_a1(p, "Sistema")
    e["split"] = "test"
    p.write_text(json.dumps(e))
    (c,) = carregar_a1(p, "Sistema")
    assert len(c["mensagens"]) == 2
    assert "GABARITO_SECRETO" not in json.dumps(c["mensagens"])


class Cliente:
    chamadas = 0

    def gerar(self, pedido):
        self.chamadas += 1
        return {"done": True, "message": {"content": "yes"}, "done_reason": "stop"}


def test_retomada_nao_regenera_e_recusa_pedido_diferente(tmp_path, caso):
    cliente = Cliente()
    ids = {"base": {"nome": "base"}, "ajustado": {"nome": "ft"}}
    args = dict(tarefa="A2", opcoes={"seed": 42})
    executar_itens([caso], ids, cliente, tmp_path, **args)
    assert cliente.chamadas == 2
    executar_itens([caso], ids, cliente, tmp_path, retomar=True, **args)
    assert cliente.chamadas == 2
    with pytest.raises(ValueError, match="requisição mudou"):
        executar_itens(
            [caso], ids, cliente, tmp_path, tarefa="A2", opcoes={"seed": 43}, retomar=True
        )
    with pytest.raises(ValueError, match="existentes"):
        executar_itens([caso], ids, cliente, tmp_path, **args)


def test_falha_backend_fica_gravada_e_no_denominador(tmp_path, caso):
    caso["esperado"] = "yes"

    class Indisponivel:
        def gerar(self, pedido):
            raise TimeoutError("não copiar credenciais ou URL do erro")

    itens = executar_itens(
        [caso], {"base": {"nome": "base"}}, Indisponivel(), tmp_path, tarefa="A2", opcoes={}
    )
    assert itens[0]["erro_tipo"] == "TimeoutError" and itens[0]["previsto"] is None
    assert "credenciais" not in (tmp_path / "respostas.jsonl").read_text()
    assert resumir_a2(itens)["acuracia"] == 0


def test_contexto_excessivo_recusado_antes_da_inferencia(caso):
    class Tokenizer:
        def apply_chat_template(self, *args, **kwargs):
            return list(range(500))

    with pytest.raises(ValueError, match="não truncar"):
        preparar_prompts([caso], Tokenizer(), num_ctx=512, max_new_tokens=8)
    assert preparar_prompts([caso], Tokenizer(), num_ctx=1024, max_new_tokens=8)["max"] == 500


def test_servico_externo_nao_aceito():
    with pytest.raises(ValueError, match="localhost"):
        OllamaLocal("https://external.example")


def test_modelo_duplicado_ou_gguf_diferente_e_recusado():
    def identidade(digest, sha):
        return {
            "digest": digest,
            "template": "<|im_start|>system <|im_start|>user <|im_start|>assistant",
            "modelfile": f"FROM sha256-{sha}",
            "detalhes": {"quantization_level": "Q4_K_M"},
        }

    exportacao = {"modelos": {"base": {"gguf_sha256": "aaa"}, "ajustado": {"gguf_sha256": "bbb"}}}
    ids = {"base": identidade("um", "aaa"), "ajustado": identidade("dois", "bbb")}
    validar_modelos(ids, exportacao)
    ids["ajustado"]["digest"] = "um"
    with pytest.raises(ValueError, match="mesmo digest"):
        validar_modelos(ids, exportacao)
    ids["ajustado"]["digest"] = "dois"
    ids["ajustado"]["modelfile"] = "FROM outro"
    with pytest.raises(ValueError, match="GGUF"):
        validar_modelos(ids, exportacao)


def test_template_generico_e_recusado_antes_da_comparacao():
    ids = {v: {"digest": v, "template": "{{ .Prompt }}"} for v in ("base", "ajustado")}
    with pytest.raises(ValueError, match="template de chat Qwen ausente"):
        validar_modelos(ids, {})
