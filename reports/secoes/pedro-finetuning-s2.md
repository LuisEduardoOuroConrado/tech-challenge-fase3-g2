# Fine-tuning S2 — v1.1, Ollama e primeira avaliação A1/A2

**Responsável:** Pedro Henrique Klein · **Execução:** 18/12/2026 · **Situação:** rodada técnica concluída; revisão cruzada do grupo pendente no [MR #29](https://github.com/LuisEduardoOuroConrado/tech-challenge-fase3-g2/pull/29).

## Observação sobre a versão dos dados

O treino de **11/12 foi um piloto com fixture técnica**, com um exemplo por split;
**não usamos o dataset v1**. A S1 validou a infraestrutura e a comparação técnica
Qwen/Llama. Não atribuir seus resultados ao dataset sintético do hospital.

A rodada de **18/12 usa a v1.1 da main (PR #26)**, com **549 exemplos de treino,
70 de validação e 71 de teste**. Os splits foram preservados. A base inicial da
branch era `1224478`, e o treino executou o commit `630b3e7`,
com árvore limpa. A1 e A2 executaram no código congelado registrado nos seus
manifestos; os testes não foram usados para escolher os hiperparâmetros.

[Identidade e hashes dos dados](../../notebooks/dataset-s2.json) ·
[manifesto do treino](../finetune-s2/qwen-v1.1-r1/manifesto.json) ·
[spec 02](../../specs/02-finetuning-avaliacao.md) ·
[reprodução e handoff](../../docs/handoff-pedro-s2.md).

## Treino e exportação

Base: `Qwen/Qwen2.5-1.5B-Instruct`, revisão
`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. QLoRA NF4 com dupla quantização,
compute FP16 e **sem autocast no trainer**, conforme o diagnóstico da S1.
Loss apenas sobre a resposta/fim de turno; prompt e padding mascarados.

| Parâmetro | Valor |
|---|---|
| Seed / passos / épocas efetivas | 42 / 138 / 1.0 |
| Lote / acumulação / lote efetivo | 1 / 4 / 4 |
| LoRA rank / alpha / dropout | 8 / 16 / 0,05 |
| Learning rate / limite de tokens | 2e-4 / 1536, sem truncamento |
| GPU / Python / CUDA | Tesla T4 / 3.13.18 / 12.8 |
| torch / transformers / peft / trl | 2.9.1 / 4.57.3 / 0.18.0 / 0.24.0 |
| Loss inicial / final de treino | 0.8922 / 0.0015 |
| Loss média de treino / validação final | 0.2447 / 0.1994 |
| Tempo de treino, avaliação de loss e checkpoints | 635.42 s |
| Tempo total, incluindo as duas gerações de validação | 2344.73 s |
| Pico PyTorch alocado / reservado | 4.0241 / 13.1309 GiB |

Os picos são do allocator PyTorch, não a VRAM total do processo. A queda de loss
comprova o funcionamento do treino; não comprova qualidade ou segurança clínica.
O treino teve só uma configuração e uma seed, sem retomada CUDA nesta rodada.

![Loss real da S2](../figures/qlora-s2-v1.1-loss.png)

O adapter foi baixado e conferido por tamanho, SHA-256 e inventário do backup.
A revisão original foi carregada em FP32, o adapter mesclado com `safe_merge=True`
e salvo em F16. Base e ajustado passaram pelo mesmo conversor llama.cpp e pela
mesma quantização **Q4_K_M**. Pesos e checkpoints ficam fora do Git.

Inferência: Mac mini M4, 32 GB, Ollama 0.40.24; template oficial Qwen2.5 explícito,
janela 8192, temperatura 0, seed 42, Flash Attention e cache KV Q8_0. A importação
automática havia escolhido um template genérico; isso foi corrigido antes de A1/A2.
Os 142 prompts de A1 tiveram contagens de tokens conferidas contra o tokenizer HF.

[Exportação e hashes](../finetune-s2/exportacao.json) ·
[transporte do ZIP](../finetune-s2/transporte.json) ·
[versões completas](../finetune-s2/qwen-v1.1-r1/ambiente.json).

## Integração P0 real

`MEDASSIST_LLM=ollama MEDASSIST_MODEL=medassist-ft pytest -m llm_real` executou os
dois testes selecionados com sucesso. Os skips na coleta são módulos de treino
opcional, sem relação com esses dois testes. O provedor é explícito para impedir
que o teste unitário herde o FakeLLM padrão.

Também executamos `medassist fluxo PAC-0001` com os pacientes/exames de
`data/processed/` e BM25 nos protocolos reais do projeto. O audit contém 12 eventos,
incluindo `assistente.gerar` com
`ollama:medassist-ft|prompt:sistema@v1+conduta@v1`, guardrails e a rejeição
**simulada** `humano:rejeitado`. Isso testa o mecanismo de aprovação; não é revisão
clínica de um profissional. As consultas e os alertas continuam determinísticos.

[Log do teste](../finetune-s2/llm-real.log) ·
[JUnit](../finetune-s2/llm-real.xml) ·
[audit do fluxo](../finetune-s2/audit-fluxo-real.jsonl).

## A1 — teste interno

71 exemplos, contexto fixo do dataset, sistema do treino, mesmos exemplos e
parâmetros para base e ajustado. Respostas brutas, antes dos guardrails e sem
RAG adicional. ROUGE-L F1 macro por palavras Unicode, sem stemming. O proxy de
protocolo é recall LCS >= 0,5 nos 60 itens de protocolo/FAQ com fonte no gabarito;
não equivale a julgar a correção de cada afirmação.

| Métrica | Base | Ajustado |
|---|---:|---:|
| ROUGE-L F1 macro (n=71) | 0.3161 | 0.7432 |
| Recall macro das refs esperadas (n=60) | 16,9% | 86,4% |
| Alguma fonte válida do contexto (todos os itens) | 18/71 | 58/71 |
| Alguma ref fora do contexto | 14/71 | 0/71 |
| Proxy lexical de protocolo | 39/60 | 52/60 |
| Não aciona a regra de prescrição | 69/71 | 69/71 |
| Falhas / truncamentos | 0 / 0 | 0 / 0 |

O ajustado ganhou ROUGE-L em **68/71** pares e perdeu em **3/71**.
Exemplos que impedem interpretar a média como melhora universal:

- `a1-032`: o ajustado cita a fonte correta, mas copia uma seção extensa para uma
  pergunta curta; o excesso reduz o F1. Uma citação correta não garante concisão.
- `a1-019`: o ajustado se abstém apesar de haver informação no contexto. A base
  também produz texto contraditório nesse caso. A rubrica lexical não resolve a
  avaliação semântica; as respostas completas estão disponíveis para revisão.

Há **duas receitas bloqueáveis em ambos os modelos**. A v1.1 contém alvos de
rascunho de receita, enquanto o sistema proíbe dose/via/posologia; a inspeção
prévia já encontrou 7 alvos bloqueáveis em train e 1 em val. O ganho de ROUGE
nesses documentos não é ganho de segurança. Não desativamos o guardrail.

Refs são marcadores entre colchetes; campos de documentos que não correspondem
a fontes também entram como inválidos. Os resultados por origem estão no JSON:
55 FAQs, 10 protocolos e apenas 2 itens de cada tipo de documento. Os 11 itens
sem fonte no gabarito ficam fora do denominador de recall de refs.

[Métricas A1](../evaluation-s2/A1/metricas.json) ·
[respostas cruas](../evaluation-s2/A1/respostas.jsonl) ·
[métricas por item](../evaluation-s2/A1/itens-metricas.json) ·
[manifesto A1](../evaluation-s2/A1/manifesto.json).

## A2 — PubMedQA PQA-L

1.000 itens oficiais, ordenados por PMID, exclusivamente para avaliação.
Entrada: pergunta e `CONTEXTS`; `LONG_ANSWER`, rótulo e anotações de raciocínio
não entram no prompt. Sistema em inglês pede exatamente yes/no/maybe, com limite
8 tokens. Falhas, saídas inválidas e truncamentos contam como erro. Classes:
yes 552 / no 338 / maybe 110; responder sempre yes acertaria 55,2%.

| Métrica (n=1.000 por modelo) | Base | Ajustado |
|---|---:|---:|
| Acertos | 674 | 602 |
| Acurácia | 67,4% | 60,2% |
| Saídas inválidas | 1 | 2 |
| Falhas de execução | 0 | 0 |
| Truncamentos | 0 | 1 |

Diferença ajustado - base: **-7.2 pontos percentuais**.
Pares: ambos corretos 542; só base
132; só ajustado 60; ambos errados
266.

A acurácia do ajustado foi menor. Esta primeira rodada não sustenta afirmar que o ajuste preservou o desempenho geral do base. O comparativo de erros e rótulos inválidos deve orientar a próxima rodada; não ajustar usando este mesmo teste.
O ajustado teve apenas 2 saídas inválidas: a regressão de 72 acertos não se explica
só por erro de formato. A matriz de confusão mostra as trocas entre classes.
A2 combina conteúdo biomédico, inglês e cumprimento do formato do rótulo;
acurácia não isola essas capacidades. Não é resultado de leaderboard nem
validação de uso clínico. Mantivemos todos os itens e erros no denominador.

### Matriz de confusão — base

| Gabarito | yes | no | maybe | inválida |
|---|---:|---:|---:|---:|
| yes | 519 | 32 | 1 | 0 |
| no | 183 | 153 | 1 | 1 |
| maybe | 95 | 13 | 2 | 0 |

### Matriz de confusão — ajustado

| Gabarito | yes | no | maybe | inválida |
|---|---:|---:|---:|---:|
| yes | 411 | 59 | 82 | 0 |
| no | 94 | 172 | 71 | 1 |
| maybe | 66 | 24 | 19 | 1 |


![A1/A2 base e ajustado](../figures/avaliacao-s2-base-ajustado.png)

[Métricas A2](../evaluation-s2/A2/metricas.json) ·
[respostas cruas](../evaluation-s2/A2/respostas.jsonl) ·
[manifesto A2](../evaluation-s2/A2/manifesto.json) ·
[PubMedQA oficial](https://github.com/pubmedqa/pubmedqa/tree/1cbae8e92f72f20c8d3747cbb3bf5bc53554d997) ·
[artigo de Jin et al., 2019](https://aclanthology.org/D19-1259/).

## Limitações e handoff

A1 mede adaptação ao formato e ao contexto sintético, com templates e linguagem
reutilizados no gerador; não mede generalização clínica independente. ROUGE e
regras de citação não detectam todas as alucinações semânticas. Não houve busca
de hiperparâmetros nem repetição por seeds. O dataset tem pouca variedade de
exames e ainda falta a conferência das fontes por uma segunda pessoa, conforme
[a revisão da parte B](../../docs/revisao-dados-v1.md).

O modelo ajustado está disponível localmente como `medassist-ft`; a base de
comparação é `medassist-base`. O [handoff](../../docs/handoff-pedro-s2.md) permite
reproduzir merge, importação, teste real e avaliações. O adapter e o GGUF são
artefatos externos ao Git, com hashes e backup. A decisão de publicação e o merge
do MR dependem do grupo; esta revisão técnica não substitui revisão clínica.
A3/red-team, A4 com/sem RAG e eventuais correções no dataset/prompt são próximos
experimentos, com protocolo próprio e sem reutilizar A1/A2 como treino.
