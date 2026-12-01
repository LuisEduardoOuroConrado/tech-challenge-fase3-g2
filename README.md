# Tech Challenge Fase 3 · G2 — medassist

Assistente virtual médico com LLM ajustada (QLoRA) sobre dados sintéticos do hospital, integrada via LangChain,
com fluxos de decisão em LangGraph, guardrails, aprovação humana, audit log e citação de fontes.

> **Uso acadêmico.** Dados 100% sintéticos. O assistente não substitui avaliação médica e nunca prescreve sem
> validação humana.

**Grupo:** Luis Conrado · Beatriz Honey · Pedro Henrique Klein · Rodrigo Edson Fernandes
**Planejamento:** [`PLANEJAMENTO.md`](PLANEJAMENTO.md) · **Enunciado:** [`docs/enunciado/enunciado-fase3.md`](docs/enunciado/enunciado-fase3.md)
**Status do projeto:** <https://luiseduardoouroconrado.github.io/tech-challenge-fase3-g2/status-projeto.html>
(painel com sprints, entregas e checklist do enunciado, atualizado a cada push na `main`)

> Status: **S0 — esqueleto do repositório.** Este README cresce com cada módulo; a versão final sai na S4.

## Instalação

Requer Python 3.11 ou superior.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux/macOS: source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env   # só se for usar Ollama ou gerar dados
```

Extras opcionais: `.[ollama]` (modelo ajustado servido localmente) e `.[app]` (Streamlit).

## Uso

```bash
medassist --version
medassist info        # módulos e responsáveis
```

## Desenvolvimento

```bash
python -m ruff check .
python -m ruff format .
python -m pytest
```

Os testes nunca usam modelo real nem GPU. Testes que dependem de um modelo de verdade levam a marca
`llm_real` e só rodam com `pytest -m llm_real`. O treino (QLoRA) roda no notebook do Colab, fora do CI.

## Estrutura

```
src/medassist/
  domain/          contratos entre módulos (Pydantic)            A · Conrado
  flows/           fluxos LangGraph + aprovação humana           A · Conrado
  app/             Streamlit                                     A · Conrado
  data_pipeline/   preprocess, anonimização, curadoria, split    B · Beatriz
  finetune/        SFT, QLoRA, export GGUF/Ollama                C · Pedro
  evaluation/      base × ajustado, PubMedQA, red-team           C · Pedro
  assistant/       LLM, RAG, tools de prontuário                 D · Rodrigo
  safety/          guardrails, audit log                         D · Rodrigo
  cli.py
data/  synthetic/ processed/
notebooks/  reports/  specs/  docs/adr/  tests/unit/  tests/integration/
```

Processo: spec em [`specs/`](specs/) antes do código, decisões em [`docs/adr/`](docs/adr/), branch + PR com teste.
Regras para agentes de código em [`AGENTS.md`](AGENTS.md).
