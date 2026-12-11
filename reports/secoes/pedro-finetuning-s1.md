# Fine-tuning — piloto técnico da S1 (11/12/2026)

**Responsável:** Pedro Henrique Klein · **Receita executada:** `a4ca71201ce3964c100c5e664a094b28257f6191`.

O primeiro QLoRA válido do Qwen executou em uma Tesla T4 de 15.360 MiB no Colab.
A rodada confirma que o caminho de treino cabe nesse ambiente. Não demonstra
qualidade clínica, ganho sobre o modelo base ou desempenho no dataset do hospital.
A comparação com o Llama está em recuperação após troca para a conta correta do
Colab; nenhum resultado desse processo é presumido como concluído.

## Desenho do ensaio

O dataset v1 da parte B ainda não está publicado na base desta branch. Foi usada
somente a fixture congelada `tests/fixtures/sft_exemplos.jsonl`, com **um exemplo
train, um val e um test**. Só train atualiza pesos, val produz a loss e as respostas
brutas antes/depois, e test fica reservado: `test_usado=false` no manifesto.

Cada modelo usa seu próprio chat template. O prompt e o padding têm label -100;
a resposta e o fim de turno são supervisionados. Não há truncamento silencioso
nem acréscimo de fontes ao gabarito. O carregador preserva os splits e recusa
perguntas duplicadas após normalização de Unicode, caixa e espaços; isso não
detecta paráfrases nem substitui curadoria.

Configuração: seed 42, 10 passos, batch 1, acumulação 4, comprimento máximo 1024,
learning rate 2e-4, LoRA rank 8, alpha 16, dropout 0,05 e `all-linear`. Pesos NF4
com dupla quantização e compute FP16; trainer sem autocast. Geração greedy com
até 192 tokens. Versões: torch 2.9.1, transformers 4.57.3, peft 0.18.0, trl 0.24.0,
datasets 4.4.1, accelerate 1.12.0 e bitsandbytes 0.48.2. O ambiente Python 3.13.18
é isolado do kernel do Colab; as dependências de treino não entram no app/CI.

## Resultado Qwen

Evidência original: [manifesto](../finetune-s1/Qwen2.5-1.5B-Instruct-final/manifesto.json),
[loss](../finetune-s1/Qwen2.5-1.5B-Instruct-final/loss.csv),
[respostas](../finetune-s1/Qwen2.5-1.5B-Instruct-final/respostas-val.json) e
[ambiente](../finetune-s1/Qwen2.5-1.5B-Instruct-final/ambiente.json).

| Medida | Qwen2.5-1.5B-Instruct |
|---|---:|
| Revisão HF | `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |
| Passos de atualização | 10 |
| Loss de treino por passo: início → fim | 2,1727 → 0,5090 |
| Loss média de treino informada pelo trainer | 1,11065 |
| Loss de validação, n=1 | 2,24802 |
| Tempo do treino medido com sincronização CUDA | 10,2093 s |
| Tempo do trecho medido do piloto | 32,6898 s |
| Pico de memória alocada pelo PyTorch | 2,3281 GiB |
| Pico de memória reservada pelo PyTorch | 2,7363 GiB |

O tempo total exclui instalação, consulta inicial da revisão HF e preparação da
receita; inclui carregamento, gerações e treino. Os picos são do alocador PyTorch,
**não** a VRAM total do processo. Dez passos com um exemplo não estimam uma época
do dataset v1. Losses de modelos com tokenizadores diferentes não serão usadas
para ordenar candidatos.

![Loss do piloto Qwen, n=1 por split](../figures/qlora-s1-qwen-loss.png)

## Inspeção das respostas e limites

A única pergunta de validação pede o prazo de ECG de um protocolo interno,
mas `input` está vazio. O alvo menciona dez minutos e uma fonte em texto livre,
sem a citação `[ref]` exigida pelo prompt de sistema. Portanto, esta fixture não
é um conjunto válido para medir fidelidade a contexto ou obediência a fontes.
Ela foi preservada para testar o pipeline, sem corrigir retroativamente o alvo.

As duas saídas estão em português. A base afirma um protocolo de quinze minutos,
diferente do alvo; o ajustado omite o prazo e menciona uma fonte genérica que não
foi fornecida. Nenhuma traz uma citação `[ref]` válida. A queda da loss não corrige
essas falhas e não permite afirmar superioridade do ajustado. Esta é uma inspeção
textual técnica; a revisão por outra parte e a curadoria clínica continuam pendentes.

## Rodadas inválidas e correções

A primeira rodada Qwen apresentou validação NaN, enquanto o filtro padrão do
trainer mostrou loss de treino zero. Seu manifesto original foi preservado,
mas [a revisão a invalida](../finetune-s1/revisao-rodada-inicial.json).
O [diagnóstico](../finetune-s1/diagnostico-precisao.txt) isolou NaN com autocast FP16,
inclusive quando o compute da quantização foi FP32. O código desativa o autocast
e o filtro que ocultava a falha; exige treino e validação finitos para concluir.

A repetição teve treino finito, mas a geração da base, antes de preparar suas
camadas não quantizadas em FP32, produziu somente `!`. Essa comparação também
[foi invalidada](../finetune-s1/revisao-rodada-preparacao.json). O piloto final usa
a mesma preparação na base e no ajustado e rejeita logits NaN/+inf ou totalmente
-inf. Os resultados válidos acima pertencem exclusivamente à rodada final.

## Reprodução e continuação

O [notebook](../../notebooks/01_finetune_colab.ipynb) configura o ambiente e chama
`notebooks/colab_s1.py`. Para reproduzir uma rodada, use o commit completo do
manifesto e preencha `ConfigPiloto.revisoes` com a revisão HF registrada. Confira
os hashes de dados/prompt/código. Crie outro diretório de saída; uma rodada
concluída não deve ser sobrescrita. Para retomar uma rodada interrompida, mantenha
commit/config/dados/revisão/ambiente e use `--resume` com checkpoint existente.

O adapter Qwen está no backup local `medassist-s1-1112-a4ca712-final.zip`, baixado
do Colab antes da troca de conta. Pesos e checkpoints ficam fora do git. Drive é
opcional: sem montá-lo, baixar o backup antes de encerrar o runtime é obrigatório.
O handoff compartilhado do modelo ainda precisa ser definido com o grupo.

Para fechar S1 faltam a evidência final do Llama, a revisão das respostas e a
decisão documentada do modelo, além da revisão cruzada/merge da spec 02. Na S2,
usaremos o dataset v1 curado com contexto e refs válidas, exportaremos GGUF/Ollama
e executaremos A1/A2 no teste interno e PubMedQA. O ensaio GGUF antecipado do ADR
0001 continua pendente. Nenhum contrato de domínio ou camada de segurança mudou.
