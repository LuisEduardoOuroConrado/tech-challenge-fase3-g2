# Specs

Uma spec curta por módulo, aprovada antes do código. Ela é o contrato entre as partes: o que o módulo recebe,
o que devolve e como saber que está pronto. Copie [`_modelo.md`](_modelo.md).

| # | Spec | Parte | Responsável | Situação |
|---|------|-------|-------------|----------|
| 01 | Dados: pipeline e base de prontuários | B | Beatriz | a escrever |
| 02 | Fine-tuning QLoRA e avaliação | C | Pedro | a escrever |
| 03 | [LangChain, RAG, guardrails e audit log](03-assistente-rag-seguranca.md) | D | Rodrigo | rascunho em revisão (PR) |
| 04 | [Contratos, fluxos LangGraph e app](04-contratos-fluxos-app.md) | A | Conrado | contratos em revisão (S0) · fluxos e app a escrever |

Fluxo: PR com a spec → revisão de pelo menos uma pessoa de outra parte → merge = aprovada.
