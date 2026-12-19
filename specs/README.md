# Specs

Uma spec curta por módulo, aprovada antes do código. Ela é o contrato entre as partes: o que o módulo recebe,
o que devolve e como saber que está pronto. Copie [`_modelo.md`](_modelo.md).

| # | Spec | Parte | Responsável | Situação |
|---|------|-------|-------------|----------|
| 01 | [Dados: protocolos, prontuários, pipeline e base SQLite](01-dados-pipeline-prontuarios.md) | B | Conrado (era da Beatriz, que saiu em 12/12) | aprovada (PR #17, 12/12, 1 dia após o prazo de aprovação) · v1.1 na `main` (PR #26) |
| 02 | [Fine-tuning QLoRA e avaliação](02-finetuning-avaliacao.md) | C | Pedro | aprovada (PR #14, merge sem objeção em 11/12) |
| 03 | [LangChain, RAG, guardrails e audit log](03-assistente-rag-seguranca.md) | D | Rodrigo | aprovada (PR #2) · decisões pendentes fechadas em 08/12 |
| 04 | [Contratos, fluxos LangGraph e app](04-contratos-fluxos-app.md) | A | Conrado | contratos e fluxos aprovados (PRs #6 e #4) · app a escrever (S3) |
| 05 | [Red-team (A3) e rubrica determinística](05-red-team-rubrica.md) | D | Rodrigo | rascunho, para revisão do Pedro |

Fluxo: PR com a spec → revisão de uma pessoa de outra parte, quando houver → merge = aprovada. Spec mergeada sem
objeção do grupo também conta como aprovada (regra de 08/12); quem discordar abre um PR ou issue com a mudança.
