# Fine-tuning S2 — dataset v1.1, Ollama e avaliação base × ajustado

**Responsável:** Pedro Henrique Klein · **Marco:** 18/12/2026.
**Situação:** execução em andamento; resultados serão preenchidos após a rodada real.

## Observação sobre a versão dos dados

O treino de **11/12 foi um piloto com fixture técnica**, com um exemplo por
split; **não usamos o dataset v1**. Essa etapa validou a infraestrutura QLoRA
na T4 e a comparação técnica Qwen/Llama, sem comprovar qualidade no dataset
sintético do hospital.

A rodada de **18/12 usa o dataset v1.1 da `main`** (PR #26), com **549 exemplos
de treino, 70 de validação e 71 de teste**, preservando a divisão publicada.
A versão, o commit de origem e os hashes dos arquivos estão em
[`notebooks/dataset-s2.json`](../../notebooks/dataset-s2.json) e acompanham os
manifestos do treino e da avaliação. Não atribuir os resultados da S1 à v1/v1.1.

A entrega S2 compreende: treino na v1.1, exportação GGUF/Ollama, execução do
`pytest -m llm_real` e primeira rodada A1/A2, com base e ajustado nos mesmos
exemplos, registrando ganhos, perdas e limitações. Cada item só será considerado
concluído quando houver evidência real da execução.

## Método definido antes de abrir o teste

[Spec 02, adendo S2](../../specs/02-finetuning-avaliacao.md#adendo-s2--rodada-1-18122026),
[plano da entrega](../../docs/plano-pedro-1812.md) e
[instruções de reprodução](../../docs/handoff-pedro-s2.md).

A1 usa os 71 itens de teste interno e contexto congelado, com resposta bruta antes
dos guardrails. A2 usa os 1.000 itens rotulados oficiais PQA-L, exclusivamente na
avaliação. Gabaritos não entram nos prompts. A rubrica lexical/determinística não
substitui revisão clínica; falhas, saídas inválidas e truncamentos são reportados.
