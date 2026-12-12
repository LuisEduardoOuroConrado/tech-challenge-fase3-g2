# AGENTS.md — Tech Challenge Fase 3 · G2

Instruções para agentes de código (Claude Code, Codex, Cursor etc.) neste repositório.
A fonte da verdade do projeto é o [`PLANEJAMENTO.md`](PLANEJAMENTO.md); leia antes de propor mudanças.

## O projeto

Assistente virtual médico (`medassist`): LLM pequena ajustada com QLoRA sobre dados sintéticos do hospital,
integrada via LangChain, com fluxos de decisão em LangGraph, guardrails, aprovação humana, audit log e
explicabilidade (`sources[]` em toda resposta). Enunciado em [`docs/enunciado/enunciado-fase3.md`](docs/enunciado/enunciado-fase3.md).

- Grupo: Luis Conrado (A · arquitetura, LangGraph, integração e app; B · dados e vídeo desde 12/12),
  Pedro Henrique Klein (C · fine-tuning, avaliação e relatório), Rodrigo Edson Fernandes (D · LangChain, RAG e segurança).
  Beatriz Honey (B) saiu em 12/12; o plano segue com 4 partes (A–D).
- Prazo oficial: 19/01/2027 · code freeze 08/01 · entrega interna 13/01.

## Estrutura (planejada — seção 3 do planejamento)

```
src/medassist/  domain/ data_pipeline/ finetune/ assistant/ flows/ safety/ evaluation/ app/ cli.py
data/  notebooks/  specs/  docs/adr/  docs/enunciado/  reports/  tests/  .github/workflows/
```

Respeite a fronteira de cada parte (tabela da seção 7). Os contratos em `domain/` (seção 5) são congelados:
mudar um contrato exige ADR e aviso ao grupo.

## Regras do domínio (não negociáveis)

- **O assistente nunca prescreve sem validação humana.** Toda sugestão de conduta passa pelo guardrail e pelo
  nó de aprovação humana (`interrupt`) do LangGraph.
- **Toda resposta cita fonte** (`AssistantAnswer.sources`). Sem fonte → marcada como "sem evidência".
- **O Python calcula, a LLM redige.** Consultas, exames pendentes e alertas são determinísticos; a LLM só redige.
- **Nenhum dado pessoal real.** Só dados sintéticos; prontuários passam pelo pipeline de anonimização.
- Todo nó do grafo registra evento no audit log (`trace_id`, entrada, saída, fontes, versão do modelo, decisão).

## Código e testes

- Python 3.11, pacote em `src/medassist/`, modelos Pydantic.
- Testes com `pytest`, lint com `ruff`. CI e testes **nunca** dependem do modelo real nem de GPU: use `FakeLLM`
  determinístico e fixtures.
- Dependências de treino (`bitsandbytes`, etc.) ficam só no notebook do Colab, fora do `requirements` do app.
- Código e identificadores podem ficar em inglês ou português, seguindo o módulo existente; docs, commits e
  comentários em **português**.

## Processo

- Spec-driven: spec curta em `specs/` (contrato + critérios de aceite) antes do módulo; ADR em `docs/adr/` para
  cada decisão relevante.
- Nunca commitar direto na `main`: branch (`feat/…`, `fix/…`, `docs/…`), PR pequeno com teste, merge na `main`.
- Mensagens de commit no estilo `tipo: descrição em português` (ex.: `docs: plano dividido em 4 partes (A–D)`).
- Não commitar `.env`, chaves de API, `.claude/` nem pesos de modelo grandes.
- Avaliação honesta: se o modelo ajustado não ganhar do base, o relatório mostra isso.

## Acompanhamento

- [`status-projeto.html`](status-projeto.html) é o painel de status e evolução, publicado pelo GitHub Pages em
  <https://luiseduardoouroconrado.github.io/tech-challenge-fase3-g2/status-projeto.html> (atualiza sozinho a cada
  push na `main`).
- **Todo push atualiza o painel no mesmo commit:** bloco `DADOS — atualize aqui` (handoff `"todo"` → `"warn"`/`"ok"`,
  nova linha em `EV`, `ATUALIZADO` e `COMMIT` — este aponta para o último commit já existente).
- Itens `[PENDENTE]` do planejamento dependem do grupo — não decida sozinho; registre a proposta.
