# Arquitetura do medassist

**Parte:** A · **Responsável:** Luis Conrado · **Atualizado:** 19/12/2026

Diagramas do sistema para o relatório técnico (R14) e para o vídeo (R15). Cada diagrama descreve o código que
está na `main`; os nomes nos quadros são os mesmos dos módulos, dos nós do grafo e dos eventos do audit log.
Contratos em [spec 04 §1](../specs/04-contratos-fluxos-app.md), decisões em [`docs/adr/`](adr/).

## 1. Visão geral

```mermaid
flowchart LR
  subgraph B["Dados · parte B"]
    PR[protocolos<br/>data/protocolos/*.md] --> SFT
    PB[prontuários brutos<br/>dados pessoais falsos] --> AN[anonymize] --> DB[(data/hospital.db)]
    AN --> SFT[preprocess → curate → split]
    SFT --> DS[(SFT train/val/test<br/>549/70/71)]
  end
  subgraph C["Fine-tuning · parte C"]
    DS --> QL[QLoRA no Colab T4<br/>Qwen2.5-1.5B-Instruct] --> GG[merge → GGUF] --> OL[Ollama<br/>medassist-ft]
  end
  subgraph AD["Assistente · partes A e D"]
    UI[CLI medassist fluxo<br/>app Streamlit] --> G[LangGraph<br/>paciente_recebido]
    UI --> R
    G --> R[responder<br/>LangChain]
    R --> T[RepositorioSQLite]
    R --> BM[BM25 protocolos]
    R --> LLM[ChatOllama / FakeLLM]
    R --> GR[guardrails]
    G --> H{{aprovação humana<br/>interrupt}}
    G --> AL[alertas determinísticos]
  end
  DB --> T
  PR --> BM
  OL --> LLM
  G -.-> LOG[(logs/audit.jsonl)]
  R -.-> LOG
```

| Camada | Módulo | Parte | ADR / spec |
|--------|--------|-------|------------|
| Contratos Pydantic congelados | `domain/` | A | spec 04 §1 |
| Geração, anonimização, curadoria, split e `hospital.db` | `data_pipeline/` | B | ADR 0002 · spec 01 |
| QLoRA, export GGUF/Ollama, avaliação A1/A2 | `finetune/`, `evaluation/`, `notebooks/` | C | ADR 0001 · spec 02 |
| LLM, RAG (BM25), tools de prontuário, prompts | `assistant/` | D | ADR 0004 · spec 03 |
| Guardrails e audit log | `safety/` | D | ADR 0003 · spec 03 |
| Grafo LangGraph, aprovação humana, alertas | `flows/` | A | ADR 0003 · spec 04 §2 |
| CLI e app Streamlit | `cli.py`, `app/` | A | spec 04 §3 |

Princípio de todas as camadas: **o Python calcula, a LLM redige**. Quem busca o prontuário, separa exames
pendentes, escolhe protocolos e dispara alertas é código determinístico; a LLM só escreve o texto, e esse texto
passa pelos guardrails e, se for conduta, pela aprovação humana.

## 2. Pipeline LangChain do assistente (`assistant/chain.py::responder`)

Cada passo grava um evento `assistente.<passo>` no audit log com o mesmo `trace_id` de quem chamou (o grafo ou
a aba "Perguntar" do app).

```mermaid
flowchart TD
  Q([pergunta + patient_id opcional]) --> GE{guardrail_entrada<br/>prescrição pedida? injeção?<br/>paciente existe?}
  GE -- bloqueia --> RES[resposta padrão de reserva<br/>bloqueado_por_guardrail = regra]
  GE -- passa --> CP[contexto_paciente<br/>RepositorioSQLite: prontuário + exames<br/>Source PAC-… / EXA-…]
  CP --> BP{"buscar_protocolos<br/>BM25 sobre pergunta + queixa<br/>Source protocolo#35;seção<br/>escopo clínico?"}
  BP -- fora do escopo --> RES
  BP -- passa --> GEN["gerar<br/>prompt versionado + contexto #91;ref#93; trecho<br/>ChatOllama medassist-ft · FakeLLM nos testes"]
  GEN --> GS{guardrail_saida<br/>dose + via + posologia?}
  GS -- bloqueia --> RES
  GS -- passa --> FC[fontes citadas<br/>só refs que aparecem no texto]
  FC --> AA([AssistantAnswer<br/>texto · sources · requer_validacao_humana · trace_id])
```

- **R4** — o LLM vem de `criar_llm()`: `MEDASSIST_LLM=ollama` usa o modelo ajustado servido pelo Ollama
  (`langchain-ollama`); `fake` (padrão) usa um modelo determinístico, para o CI nunca depender de modelo nem GPU.
- **R5/R6** — o contexto do paciente sai de `data/hospital.db` a cada chamada (conexão só leitura, SQL
  parametrizado): a resposta usa os dados atuais do prontuário, não o que o modelo decorou.
- **R10** — `sources` traz só as fontes que o texto cita com `[ref]`; nenhuma citada → `sem_evidencia=True`, e a
  interface avisa que não é afirmação.

## 3. Fluxo LangGraph `paciente_recebido` (`flows/paciente_recebido.py`)

```mermaid
flowchart TD
  I([início: patient_id, trace_id]) --> CP[carregar_paciente<br/>RepositorioSQLite]
  CP -- paciente inexistente --> FIM([fim: encerrado<br/>sem chamar a LLM])
  CP --> EP[verificar_exames_pendentes<br/>Python]
  EP --> BP[buscar_protocolos<br/>BM25: queixa + comorbidades]
  BP --> SC[sugerir_conduta<br/>responder modo=conduta]
  SC --> GR[guardrails<br/>2ª checagem da saída]
  GR -- bloqueada --> EA[emitir_alertas]
  GR -- aprovada --> AH{{aprovacao_humana<br/>interrupt · InMemorySaver}}
  AH -- aprovado / editado / rejeitado<br/>HumanReview --> EA
  EA --> FIM2([fim: concluído<br/>alertas de regra + conduta aprovada])
```

- **R7** — o grafo automatiza a sequência do enunciado: paciente → exames pendentes → sugestão → alertas. O
  2º fluxo (`triagem`, seção 3.1) reaproveita os mesmos nós de aprovação e de auditoria.
- **R8** — a conduta só vira alerta depois de um `HumanReview` `aprovado` ou `editado`. O grafo para no
  `interrupt`, o checkpointer guarda o estado (o `thread_id` é o `trace_id`) e `retomar` valida a decisão antes
  de continuar. Sugestão retida pelo guardrail não vai para aprovação; os alertas de regra saem do mesmo jeito,
  porque não dependem da LLM.
- **Alertas** (`flows/alertas.py`) são funções puras: exame crítico, exame pendente há mais de 4 h e sinais vitais
  fora da faixa (PA, SpO₂, FC, FR, temperatura, glicemia), cada um com a fonte que o disparou.

### 3.1 Fluxo `triagem` (NEWS2 + passagem SBAR)

```mermaid
flowchart TD
  I([início: patient_id]) --> CP[carregar_paciente]
  CP -- inexistente / sem sinais vitais --> FIM([fim: encerrado])
  CP --> EP[verificar_exames_pendentes]
  EP --> NW[calcular_news2<br/>Python: FR, SpO2, PA, FC, T]
  NW --> BP[buscar_protocolos<br/>deterioração clínica]
  BP --> SB[redigir_sbar<br/>LLM redige com o escore pronto]
  SB --> GR[guardrails]
  GR -- bloqueada --> EA[emitir_alertas]
  GR -- aprovada --> AH{{aprovacao_humana<br/>interrupt}}
  AH --> EA
  EA --> FIM2([fim: alerta do NEWS2 + SBAR aprovado])
```

O escore e a faixa (≥ 7 time de resposta rápida; ≥ 5 ou 3 num parâmetro, avaliação urgente) saem do Python,
com a fonte `deterioracao-clinica#1.3`; a LLM só redige a passagem de caso, que vira alerta depois da
validação humana. Consciência e O₂ suplementar não estão no prontuário sintético e aparecem como "não
registrados" (escore parcial). Detalhes na [spec 04 §2.1](../specs/04-contratos-fluxos-app.md).

## 4. Aprovação humana na CLI e no app

```mermaid
sequenceDiagram
  actor M as Médico
  participant UI as CLI / app Streamlit
  participant G as LangGraph
  participant A as responder + guardrails
  participant L as audit.jsonl
  M->>UI: escolhe o paciente (PAC-0001)
  UI->>G: iniciar(grafo, patient_id)
  G->>A: sugerir_conduta (trace_id)
  A-->>L: assistente.* (contexto, protocolos, gerar, guardrail)
  A-->>G: AssistantAnswer (rascunho com fontes)
  G-->>L: paciente_recebido.* até guardrails
  G-->>UI: interrupt: sugestão, fontes, exames pendentes, alertas previstos
  UI->>M: mostra o rascunho e pede a decisão
  M->>UI: aprova / edita / rejeita (revisor, texto final)
  UI->>G: retomar(grafo, trace_id, HumanReview)
  G-->>L: aprovacao_humana (humano:decisão) e emitir_alertas
  G-->>UI: alertas emitidos
```

## 5. Auditoria e explicabilidade

Cada linha de `logs/audit.jsonl` é um `AuditEvent`: `trace_id`, `timestamp`, `node`, `input`, `output`,
`sources`, `model_version` (modelo + versão do prompt), `latency_ms` e `decision` (`guardrail:aprovado`,
`guardrail:bloqueado:prescricao`, `humano:editado`, `encerrado:paciente_inexistente`, `erro:<Tipo>`).

Uma execução do fluxo com aprovação gera, na ordem:

| # | Nó | O que fica registrado |
|---|----|------------------------|
| 1 | `paciente_recebido.carregar_paciente` | fonte `PAC-…` |
| 2 | `paciente_recebido.verificar_exames_pendentes` | exames pendentes e críticos |
| 3 | `paciente_recebido.buscar_protocolos` | fontes `protocolo#seção` |
| 4–8 | `assistente.guardrail_entrada` · `contexto_paciente` · `buscar_protocolos` · `gerar` · `guardrail_saida` | decisões dos guardrails, texto gerado, `model_version` |
| 9 | `paciente_recebido.sugerir_conduta` | sugestão e fontes citadas |
| 10 | `paciente_recebido.guardrails` | segunda checagem |
| 11 | `paciente_recebido.aprovacao_humana` | revisor, decisão e texto final |
| 12 | `paciente_recebido.emitir_alertas` | alertas emitidos e as fontes de cada um |

A aba **Audit log** do app e `AuditLogger.eventos(trace_id)` reconstroem qualquer execução a partir do
`trace_id` mostrado na tela (R9).

## 6. Testes e CI

- `pytest` sem modelo real, sem rede e sem GPU: `FakeLLM`, fixtures e relógio fixo. Os testes `llm_real`
  (Ollama) rodam à parte, com `pytest -m llm_real`.
- Integração: CLI de ponta a ponta (`test_cli_fluxo.py`), reconstrução pelo audit log (`test_audit_fluxo.py`) e
  app Streamlit com `AppTest` (`test_streamlit_app.py`).
- GitHub Actions: job `quality` (ruff, formatação, pytest com o extra `[app]`) e job `lock` (instala pelo
  `requirements.lock` e roda os testes), ambos em Python 3.11.
