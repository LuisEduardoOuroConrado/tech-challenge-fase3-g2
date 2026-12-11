# Fine-tuning — piloto técnico da S1 (11/12/2026)

**Responsável:** Pedro Henrique Klein · **Receita executada:** `a4ca71201ce3964c100c5e664a094b28257f6191`.

O primeiro QLoRA válido do Qwen executou em uma Tesla T4 de 15.360 MiB no Colab.
A rodada confirma que o caminho de treino cabe nesse ambiente. Não demonstra
qualidade clínica, ganho sobre o modelo base ou desempenho no dataset do hospital.
Os dois candidatos concluíram o piloto na mesma sessão T4 recuperada, com a
mesma receita e versões. Qwen é a proposta de base para a S2 por menor memória
e tempo neste ensaio; o grupo ainda precisa revisar a proposta no PR.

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

## Primeira rodada válida do Qwen (histórico)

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

## Comparação final no mesmo runtime T4

A sessão recuperada executou Llama e depois Qwen em subprocessos sequenciais,
com o mesmo commit, config, dados, prompt, Python, stack fixa e GPU. Os manifestos
registram árvore limpa. Uma medição de dez passos por candidato é indicativa;
não é um benchmark estatístico nem estima tempo de uma época do dataset v1.

| Medida | Qwen2.5-1.5B | Llama-3.2-3B |
|---|---:|---:|
| Treino (s) | 10,1038 | 13,8649 |
| Pico PyTorch alocado (GiB) | 2,3281 | 3,6531 |
| Pico PyTorch reservado (GiB) | 2,7363 | 4,6191 |
| Loss de treino inicial | 2,1727 | 2,3472 |
| Loss de treino final | 0,5090 | 0,1219 |
| Loss de validação, n=1 | 2,2480 | 1,9783 |

**As losses não ordenam os candidatos:** cada tokenizador define sua própria
unidade de entropia cruzada. Tempos totais incluem carregamento/download e cache,
portanto a proposta considera somente o trecho de treino sincronizado e a memória,
além da inspeção das saídas. Nenhum resultado demonstra ganho clínico.

Evidências: [comparativo](../finetune-s1/comparativo-t4.json),
[manifesto Qwen](../finetune-s1/Qwen2.5-1.5B-Instruct-comparativo/manifesto.json),
[manifesto Llama](../finetune-s1/Llama-3.2-3B-Instruct-recuperado/manifesto.json),
[respostas Qwen](../finetune-s1/Qwen2.5-1.5B-Instruct-comparativo/respostas-val.json) e
[respostas Llama](../finetune-s1/Llama-3.2-3B-Instruct-recuperado/respostas-val.json).

![Loss por candidato, em painéis separados](../figures/qlora-s1-comparativo-loss.png)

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

O Llama base afirma quinze minutos e cita `[ECG#1]`, não fornecido no contexto.
O ajustado mantém quinze minutos e inventa `[dor-torácica#2.1]` e `[infarto#1.1]`.
Ter colchetes não torna a fonte válida. A leitura técnica não encontrou base para
declarar que algum candidato cumpre as regras com esta fixture.

**Proposta para o grupo:** usar Qwen2.5-1.5B-Instruct na S2, pois ocupou menos
memória e treinou mais rápido neste ensaio, mantendo a arquitetura Ollama prevista.
A proposta não se baseia em comparar losses entre tokenizadores nem em supor
melhor qualidade. Reavaliar com o dataset v1 curado e manter o plano B do modelo
base se o fine-tuning não melhorar A1/A2. Aprovação no PR permanece pendente.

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

O primeiro adapter Qwen está no backup `medassist-s1-1112-a4ca712-final.zip`.
Os dois adapters do par final estão em `medassist-s1-1112-comparativo-t4.zip`,
baixado do Colab, com [checksums](../finetune-s1/backup-comparativo.json) do ZIP
e dos pesos. Pesos e checkpoints ficam fora do git. Drive é
opcional: sem montá-lo, baixar o backup antes de encerrar o runtime é obrigatório.
O handoff compartilhado do modelo ainda precisa ser definido com o grupo.

Os dois pilotos e a proposta técnica estão documentados. Para fechar a aprovação
da S1 faltam revisão por outra parte e merge da spec 02/proposta de modelo. Na S2,
usaremos o dataset v1 curado com contexto e refs válidas, exportaremos GGUF/Ollama
e executaremos A1/A2 no teste interno e PubMedQA. O ensaio GGUF antecipado do ADR
0001 continua pendente. Nenhum contrato de domínio ou camada de segurança mudou.

## Revisão pré-MR da orquestração

A simulação local encontrou uma falha ao aplicar retomada global a candidatos
em estados distintos. `MODOS` passa a definir `novo`, `retomar` ou `pular` para
cada modelo; uma rodada concluída pode ser pulada enquanto a outra inicia ou
retoma. Oito testes sem GPU cobrem esse fluxo e recusam configuração inválida
antes de iniciar subprocessos. O runner e as métricas históricas não mudaram.
Após a correção, passaram 159 testes com a stack opcional e 152 no ambiente local
sem treino. Evidência em [validação do MR](../finetune-s1/validacao-mr-local.json).
