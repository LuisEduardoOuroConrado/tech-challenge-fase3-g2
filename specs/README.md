# Specs

Uma spec curta por módulo, aprovada antes do código. Ela é o contrato entre as partes: o que o módulo recebe,
o que devolve e como saber que está pronto. Copie [`_modelo.md`](_modelo.md).

| # | Spec | Parte | Responsável | Situação |
|---|------|-------|-------------|----------|
| 01 | Dados: pipeline e base de prontuários | B | Beatriz | a escrever · PR até 10/12 |
| 02 | Fine-tuning QLoRA e avaliação | C | Pedro | a escrever · PR até 10/12 |
| 03 | [LangChain, RAG, guardrails e audit log](03-assistente-rag-seguranca.md) | D | Rodrigo | aprovada (PR #2) · decisões pendentes fechadas em 08/12 |
| 04 | [Contratos, fluxos LangGraph e app](04-contratos-fluxos-app.md) | A | Conrado | contratos em revisão (S0) · fluxos escritos (08/12), aguardam revisão · app a escrever |

Fluxo: PR com a spec → revisão de pelo menos uma pessoa de outra parte → merge = aprovada.
