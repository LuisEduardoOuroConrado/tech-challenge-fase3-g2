# MR preparado localmente — entrega S1 de Pedro

**Base:** `main` (`887f610`) · **Head:** `feature/pedro-qlora-s1-1112`.
Documento preparado antes da abertura oficial; não representa aprovação do grupo.

## Título proposto

feat: entrega S1 de fine-tuning QLoRA e proposta de modelo base

## Descrição proposta

A parte C ainda não tinha um caminho de treino executável nem a spec 02. Esta entrega acrescenta a preparação SFT sem vazamento, notebook Colab isolado e piloto QLoRA reproduzível, com manifesto, hashes, loss, respostas antes/depois e backup do adapter fora do git.

Qwen2.5-1.5B-Instruct e Llama-3.2-3B-Instruct concluíram dez passos na mesma T4 e com a mesma receita. A proposta para a S2 é Qwen: neste ensaio treinou em 10,10 s com pico PyTorch alocado de 2,33 GiB; Llama levou 13,86 s e 3,65 GiB. Uma medição por modelo e um exemplo por split demonstram viabilidade técnica. As saídas falham em fontes e fidelidade ao alvo; não há evidência de superioridade clínica. Losses entre tokenizadores não foram usadas para ordenar candidatos.

A revisão crítica corrigiu NaN oculto pelo filtro do trainer, precisão diferente nas gerações base/ajustada, logits inválidos e retomada sem checkpoint. O novo ensaio positivo de retomada usa SFTTrainer/LoRA reais em CPU. Os CSVs preservam os bytes originais para manter os checksums dos manifestos. A simulação do MR encontrou ainda uma falha de retomada em lote: o notebook agora usa `novo`, `retomar` ou `pular` por candidato, com oito testes de regressão, preservando os modelos concluídos e permitindo iniciar os ainda não executados.

Validação:

- 159 testes passaram com a stack opcional; 1 pulado e 2 `llm_real` não selecionados.
- Ambiente local limpo, sem treino: 152 passaram, 4 pulados e 2 não selecionados.
- Ruff, formatação e sintaxe JavaScript do painel passaram.
- CLI com FakeLLM: aprovação e rejeição, 12 eventos e um trace por execução.
- Manifestos, código do commit executado, dados, prompt e artefatos conferidos por SHA-256.

Revisão e evidências: `docs/revisao-pedro-1112.md`, `reports/secoes/pedro-finetuning-s1.md` e `reports/finetune-s1/`. O notebook fixa o commit da receita executada. Contratos de domínio, guardrails e grafo não mudaram.

A spec 02 e a proposta de modelo aguardam revisão de uma pessoa de outra parte. Drive/retomada CUDA e ensaio GGUF continuam pendentes; retomada positiva foi demonstrada apenas no trainer CPU. Dataset v1 curado, export Ollama e A1/A2 são a continuação da S2. As fixtures congeladas não substituem dados com contexto e citações válidas.

## Parecer da simulação

**Um achado P2 confirmado e corrigido; sem achados bloqueantes confirmados após a correção.**
O diff foi revisado contra a main, incluindo código, notebook, testes, evidências,
limites da comparação e fronteiras com as outras partes.

| Achado | Reprodução | Correção | Verificação |
|---|---|---|---|
| [P2] Retomada global falha em lote com estados diferentes | Qwen concluído e Llama não iniciado, com `RETOMAR=True`: ambos retornaram código 1; o segundo não tinha manifesto | Controle explícito `MODOS` por candidato: `novo`, `retomar`, `pular`; configuração inválida é recusada antes de qualquer subprocesso | Oito regressões sem GPU: lotes mistos, candidato pulado, início novo, checkpoint e configuração inválida |

A correção altera somente a orquestração do notebook. O runner do treino e os
resultados históricos executados em `a4ca712` permanecem preservados; nenhuma
métrica foi recalculada a partir de um treino não executado.

Validação após a correção: 159 testes passaram com a stack opcional (1 pulado,
2 não selecionados); 152 passaram no ambiente local sem treino (4 pulados,
2 não selecionados). Ruff e formatação passaram. A execução oficial do GitHub
Actions será conferida depois da abertura do MR.

A inspeção confirmou máscaras de prompt/padding, ausência do gabarito na geração,
splits preservados, perdas finitas, origem das métricas e integridade dos backups.
Não houve mudança em contratos de domínio, guardrails ou aprovação humana.

A revisão técnica não substitui a aprovação da spec 02 e da proposta de Qwen por
uma pessoa de outra parte. Drive/retomada CUDA, ensaio GGUF, dataset v1 e A1/A2
continuam com os limites descritos no relatório. Não há comprovação clínica.
