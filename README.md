# Tech Challenge Fase 3 · G2 — medassist

Assistente virtual médico com LLM ajustada (QLoRA) sobre dados sintéticos do hospital, integrada via LangChain,
com fluxos de decisão em LangGraph, guardrails, aprovação humana, audit log e citação de fontes.

> **Uso acadêmico.** Dados 100% sintéticos. O assistente não substitui avaliação médica e nunca prescreve sem
> validação humana.

**Grupo:** Luis Conrado · Pedro Henrique Klein · Rodrigo Edson Fernandes
**Planejamento:** [`PLANEJAMENTO.md`](PLANEJAMENTO.md) · **Enunciado:** [`docs/enunciado/enunciado-fase3.md`](docs/enunciado/enunciado-fase3.md) ·
**Arquitetura:** [`docs/arquitetura.md`](docs/arquitetura.md) (diagramas do pipeline LangChain e do fluxo LangGraph) ·
**Vídeo:** [`docs/roteiro-video.md`](docs/roteiro-video.md) (roteiro em rascunho)
**Status do projeto:** <https://luiseduardoouroconrado.github.io/tech-challenge-fase3-g2/status-projeto.html>
(painel com sprints, entregas e checklist do enunciado, atualizado a cada push na `main`)

> Status: **S2 — P0 completo (19/12).** Specs A–D aprovadas; dataset v1.1; modelo Qwen2.5-1.5B ajustado (QLoRA) no Ollama com avaliação A1/A2 (PR #29); fluxo `paciente_recebido` lendo `data/hospital.db` (`RepositorioSQLite`), com BM25, guardrails, aprovação humana e audit log. App Streamlit (`medassist app`) e 2º fluxo `triagem` (NEWS2 + SBAR) prontos em 19/12; red-team na S3; versão final na S4.

## Instalação

Requer Python 3.11 ou superior.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux/macOS: source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env   # só se for usar Ollama ou gerar dados
```

Extras opcionais: `.[ollama]` (modelo ajustado servido localmente) e `.[app]` (Streamlit).

Para reproduzir exatamente o ambiente do relatório e do vídeo (Python 3.11), use as versões travadas:
`python -m pip install -r requirements.lock` e depois `python -m pip install -e . --no-deps`. O CI confere
esse caminho a cada push.

## Uso

```bash
medassist --version
medassist info        # módulos e responsáveis
medassist fluxo PAC-0001                                     # fluxo paciente_recebido; pede a decisão
medassist fluxo PAC-0001 --decisao aprovado --revisor "Dra. Demo"   # sem perguntar
medassist fluxo PAC-0001 --agora 2026-12-01T15:00-03:00      # relógio fixo, para a demonstração
medassist fluxo PAC-0001 --grafo triagem                     # 2º fluxo: NEWS2 + passagem SBAR
```

`medassist fluxo` roda o grafo LangGraph de ponta a ponta: sugestão com fontes, aprovação humana no terminal e
alertas. O LLM vem de `MEDASSIST_LLM` (`fake` por padrão; `ollama` usa o modelo ajustado) e cada passo vai para
`logs/audit.jsonl` com o `trace_id` mostrado na tela. Por padrão o fluxo lê o prontuário de `data/hospital.db`
(50 pacientes sintéticos da parte B, conexão só leitura) e busca nos protocolos de `data/protocolos/` com BM25
(ADR 0004). A base é gerada e fica fora do git: num clone novo, rode antes `medassist dados base`. `--base` troca a
base, `--pacientes` e `--exames` (juntos) usam arquivos JSON no lugar dela e `--protocolos` troca a pasta.
`--grafo triagem` roda o 2º fluxo: NEWS2 calculado em Python (protocolo `deterioracao-clinica#1.3`), passagem de
caso SBAR redigida pela LLM e aprovada pelo humano, e o alerta do escore (spec 04 §2.1). Os dados são de dezembro/2026: sem `--agora`, os alertas de
exame pendente contam o atraso até o relógio atual.

## App Streamlit ([spec 04 §3](specs/04-contratos-fluxos-app.md))

```bash
python -m pip install -e ".[app]"
medassist dados base                          # se data/hospital.db ainda não existir
medassist app --agora 2026-12-01T15:00-03:00  # abre http://localhost:8501
```

Três abas: **Fluxo do paciente** (prontuário e exames, sugestão com as fontes parada na aprovação humana,
formulário para aprovar, editar ou rejeitar e os alertas emitidos), **Perguntar** (chat com o assistente, com
paciente opcional, fontes, "sem evidência" e bloqueios do guardrail) e **Audit log** (execuções gravadas e a
linha do tempo de cada uma pelo `trace_id`, com entrada e saída de cada nó). O modelo vem de `MEDASSIST_LLM`,
como na CLI; `MEDASSIST_BASE`, `MEDASSIST_PROTOCOLOS` e `MEDASSIST_AUDIT` trocam os caminhos.

## Dados sintéticos (parte B · [spec 01](specs/01-dados-pipeline-prontuarios.md))

```bash
medassist dados gerar   # protocolos + prontuários → anonimização → curadoria → split; recria data/hospital.db
medassist dados base    # só recria data/hospital.db a partir de data/processed/
```

Tudo é sintético e determinístico (seed fixa, sem LLM externa — emenda de 12/12 ao ADR 0002): rodar de novo gera
os mesmos bytes, e um teste confere que os arquivos versionados batem com o gerador.

| Caminho | Conteúdo |
|---------|----------|
| `data/protocolos/` | 15 protocolos internos em Markdown (fonte do RAG e do treino); fontes em [`docs/fontes-protocolos.md`](docs/fontes-protocolos.md) |
| `data/synthetic/` | prontuários brutos com dados pessoais **falsos**, casos de segurança e modelos de laudo, receita e procedimento |
| `data/processed/pacientes.json`, `exames.json` | prontuários anonimizados (contratos `Patient` e `Exam`) |
| `data/processed/sft/{train,val,test}.jsonl` | dataset SFT v1 (`SFTExample`), split por seção, paciente e modelo |
| `data/processed/curadoria.json`, `anonimizacao.md`, `amostra-revisao.md` | evidências de curadoria e anonimização (R3) |
| `data/hospital.db` | SQLite de prontuários e exames (gerado, fora do git) |

> Conteúdo médico **para uso acadêmico**: os protocolos resumem diretrizes públicas e não substituem um protocolo
> institucional nem a avaliação médica.

## Piloto QLoRA da S1

O [notebook de treino](notebooks/01_finetune_colab.ipynb) usa ambiente isolado no
Colab T4, versões fixas e a receita executada em `a4ca712`. O
[relatório de 11/12](reports/secoes/pedro-finetuning-s1.md) reúne métricas reais,
curvas de loss, respostas, proposta de Qwen para a S2 e limitações; a [revisão crítica](docs/revisao-pedro-1112.md)
registra os problemas corrigidos. O piloto usa três fixtures congeladas (um item
por split), sem avaliar qualidade clínica. O dataset v1 da parte B, GGUF/Ollama e
A1/A2 permanecem para a S2.

Abra o notebook, selecione T4 e execute as células em ordem. Qwen é público; para
Llama, configure `HF_TOKEN` nos Secrets após obter acesso ao modelo no Hugging Face.
Nenhuma chave OpenAI é usada no treino. Mantenha `USAR_FIXTURES=True` para reproduzir
apenas o ensaio técnico. Drive é opcional; sem ele, baixe o ZIP antes de encerrar
o runtime. Pesos não entram no git. O último passo de cada rodada gera o backup. Em `MODOS`, selecione `novo`,
`retomar` ou `pular` para cada candidato ao recuperar uma sessão interrompida.

A [spec 02](specs/02-finetuning-avaliacao.md) foi aprovada no PR #14; o adendo S2 está no MR #29.
Os auxiliares de SFT e os controles de receita têm testes sem GPU. Com a stack
opcional do notebook instalada, os testes adicionais usam apenas um modelo
aleatório minúsculo em CPU, sem baixar pesos; incluem retomada real de checkpoint.

## Entrega S2 — v1.1, Ollama e primeira avaliação (18/12)

O piloto de 11/12 usou **fixture técnica**, não o dataset v1. A S2 treinou
Qwen2.5-1.5B na **v1.1** da parte B (549/70/71), por uma época, com hashes e
revisões fixadas. O adapter foi mesclado e convertido para GGUF Q4_K_M, importado
como `medassist-ft`; a comparação é `medassist-base`. Pesos ficam fora do Git.

[Notebook S2](notebooks/02_finetune_s2.ipynb) ·
[instalar/exportar e executar](docs/handoff-pedro-s2.md) ·
[relatório, gráficos e evidências](reports/secoes/pedro-finetuning-s2.md).

Os dois testes `llm_real` passaram com o Ollama e o fluxo executou nos dados da
parte B, com rejeição simulada e audit log. Use **as duas variáveis**:

```sh
MEDASSIST_LLM=ollama MEDASSIST_MODEL=medassist-ft python -m pytest -m llm_real -v
```

A1 (71 itens): ROUGE-L 0,3161 → 0,7432; recall de refs 16,9% → 86,4%.
A2 (1.000 itens PQA-L): **67,4% → 60,2% (−7,2 pontos percentuais)**.
Ambos geram duas receitas bloqueáveis em A1. A avaliação é lexical/determinística,
não validação clínica; guardrails e aprovação humana continuam necessários.
O base permanece como plano B e a revisão do grupo está pendente.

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
  data_pipeline/   preprocess, anonimização, curadoria, split    B · Conrado
  finetune/        SFT, QLoRA, export GGUF/Ollama                C · Pedro
  evaluation/      base × ajustado, PubMedQA, red-team           C · Pedro
  assistant/       LLM, RAG, tools de prontuário                 D · Rodrigo
  safety/          guardrails, audit log                         D · Rodrigo
  cli.py
data/  protocolos/ synthetic/ processed/ hospital.db
notebooks/  reports/  specs/  docs/adr/  tests/unit/  tests/integration/
```

Processo: spec em [`specs/`](specs/) antes do código, decisões em [`docs/adr/`](docs/adr/), branch + PR com teste.
Regras para agentes de código em [`AGENTS.md`](AGENTS.md).
