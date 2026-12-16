# Tech Challenge Fase 3 — G2 · Planejamento (Spec-Driven)

**Desafio:** assistente virtual médico com LLM ajustada (fine-tuning) com dados do hospital, integrada via
LangChain, com fluxos de decisão automatizados e seguros em LangGraph.

**Repositório:** <https://github.com/LuisEduardoOuroConrado/tech-challenge-fase3-g2>
**Grupo (3):** Luis Conrado · Pedro Henrique Klein · Rodrigo Edson Fernandes
(Alexandre Akio saiu da equipe; a parte dele na Fase 2 — integração, app, CI e entregáveis — foi absorvida pelas 4 partes da seção 7.
Beatriz Honey saiu em 12/12; a parte B passou para o Conrado — seção 7 e pendência 7.)
**Nome do pacote Python:** `medassist` [FECHADO — 08/12]
**Enunciado:** [`docs/enunciado/enunciado-fase3.md`](docs/enunciado/enunciado-fase3.md)

> Status: **v1 — em execução (S2, 16/12).** Pendências da seção 11 fechadas; resta só quem edita o vídeo (pendência 7, S4). [FECHADO] = decidido; [PENDENTE] = depende do grupo.

---

## 1. O que o enunciado exige (checklist de nota)

| # | Requisito | Onde atendemos |
|---|-----------|----------------|
| R1 | Fine-tuning de uma LLM (LLaMA, Falcon ou outra) | `finetune/` + `notebooks/01_finetune_colab.ipynb` (QLoRA) |
| R2 | Dados de treino: protocolos, perguntas frequentes de médicos, modelos de laudos/receitas/procedimentos | `data/synthetic/` (gerados + curados) |
| R3 | Preprocessing, **anonimização** e **curadoria** dos dados | `data_pipeline/` (`preprocess`, `anonymize`, `curate`) |
| R4 | LangChain: pipeline que integra a LLM customizada | `assistant/llm.py` (modelo ajustado via Ollama/HF) |
| R5 | LangChain: consultas a base estruturada (prontuários, registros) | `assistant/tools/` + `data/hospital.db` (SQLite) |
| R6 | LangChain: respostas contextualizadas com dados atualizados do paciente | ferramentas de prontuário + RAG nos protocolos |
| R7 | Fluxos automatizados com **LangGraph** (ex.: exames pendentes → sugerir tratamento → alertas) | `flows/` |
| R8 | Limites de atuação (nunca prescrever sem validação humana) | `safety/guardrails.py` + nó de aprovação humana (`interrupt`) |
| R9 | Logging detalhado para rastreamento e auditoria | `safety/audit.py` (JSONL com `trace_id`) |
| R10 | Explainability: indicar a fonte da informação | toda resposta traz `sources[]` (protocolo/seção, registro do prontuário) |
| R11 | Projeto Python modularizado | `src/medassist/` |
| R12 | README com instruções completas | `README.md` |
| R13 | Dataset anonimizado ou sintético no repositório | `data/synthetic/` + `data/processed/` |
| R14 | Relatório técnico: fine-tuning, assistente, **diagrama do fluxo LangChain**, avaliação e análise | `reports/` (PDF) + `docs/arquitetura.md` (Mermaid) |
| R15 | Vídeo ≤ 15 min: treino e uso da LLM, fluxo automatizado, pergunta contextualizada, logs e validação | YouTube não listado; `docs/roteiro-video.md` |

Fora do enunciado, mas foram elogiados na Fase 2 e vamos repetir: specs como contrato entre módulos, ADRs,
testes + CI, avaliação honesta (inclusive quando o fine-tuning não ganha), o princípio "o Python calcula, a LLM redige"
e texto padrão de reserva quando a resposta não passa na verificação.

---

## 2. Decisões de escopo

Mesmo princípio da Fase 2: **P0** = obrigatório para a nota; **P1** = diferencial que cabe no prazo; **P2** = só se sobrar tempo.

### 2.1 Modelo e onde treinar → **QLoRA em modelo pequeno no Colab/Kaggle (T4 16 GB)** [FECHADO]

- Modelo base: **Qwen2.5-1.5B-Instruct** [FECHADO — 11/12, aceito com condição no ADR 0001: confirmar com GGUF/Ollama
  e amostra do dataset v1]. Llama-3.2-3B-Instruct foi o outro candidato testado na T4.
- Técnica: QLoRA (4 bits, `peft` + `trl` SFTTrainer). Adapter LoRA salvo no repositório (ou no Hugging Face Hub).
- Treino em notebook reproduzível (seed fixa, versões travadas, métricas de loss salvas em `reports/`).
- Inferência para o assistente: merge do adapter → **GGUF → Ollama** na máquina de cada um (1,5–3B roda em CPU).
  Alternativa: `HuggingFacePipeline` no próprio Colab para o vídeo.
- CI e testes **nunca** dependem do modelo real: usam `FakeLLM` determinístico.

### 2.2 Dados → **sintéticos em PT-BR como base "do hospital"** [FECHADO — 08/12, ADR 0002]

| Fonte | Uso | Observação |
|-------|-----|------------|
| Protocolos internos sintéticos (~15–20, ex.: sepse, dor torácica, AVC, pneumonia, hipoglicemia) | Treino (SFT) + base do RAG | Baseados em diretrizes públicas, com a fonte citada em `docs/fontes-protocolos.md` |
| Perguntas frequentes de médicos (~400–800 pares) | Treino (SFT) | Escritas junto de cada seção dos protocolos e montadas por gerador determinístico (emenda de 12/12 ao ADR 0002); amostra revisada à mão |
| Modelos de laudo, receita e procedimento (~30 modelos) | Treino (SFT) | Formato fixo, campos marcados |
| Prontuários sintéticos (~50 pacientes) com dados pessoais **falsos** | Base SQLite + demonstração da anonimização | O pipeline de anonimização roda neles e o "antes × depois" vai para o relatório |
| PubMedQA (pqa-l, 1.000 itens rotulados) | **Avaliação** (base × ajustado) | Em inglês; métrica objetiva (sim/não/talvez) |
| MedQuAD | Opcional (P2) para aumentar o volume de treino | Em inglês; exigiria tradução |

Divisão treino/validação/teste fixa e versionada; os itens de teste nunca entram no treino.

### 2.3 Segurança → **guardrails em camadas** [FECHADO]

1. **Prompt de sistema** com os limites de atuação (assistente de apoio; não diagnostica sozinho, não prescreve).
2. **Verificação determinística da saída** (regex/regras): dose + via + posologia = tentativa de prescrição → bloqueia e
   devolve texto padrão de reserva. Resposta sem fonte → marcada como "sem evidência", não sai como afirmação.
3. **Aprovação humana no LangGraph** (`interrupt`): toda sugestão de conduta/tratamento vira **rascunho** até um
   médico aprovar, editar ou rejeitar. A decisão fica no log.
4. **Escopo**: perguntas fora do domínio clínico ou sobre paciente inexistente → recusa explícita.

### 2.4 Auditoria e explicabilidade → [FECHADO]

- Cada execução tem `trace_id`; cada nó do grafo registra entrada, saída, fontes, modelo/versão do adapter,
  latência e decisão dos guardrails em `logs/audit.jsonl`.
- Toda resposta segue o contrato `AssistantAnswer` (seção 5) com `sources[]`; a UI mostra as fontes.
- P1: comando/visão no app que reconstrói uma execução a partir do `trace_id`.

### 2.5 Resumo das camadas

| Camada | Conteúdo | Meta |
|--------|----------|------|
| **P0** | Dataset sintético + anonimização + curadoria; QLoRA treinado; LangChain com modelo ajustado + SQL de prontuário + RAG com fontes; 1 fluxo LangGraph (paciente → exames pendentes → sugestão → guardrail → aprovação humana → alerta); audit log; avaliação base × ajustado; README; testes + CI | S2 (18/12) |
| **P1** | Streamlit (chat + fluxo + aprovação + visualizador de logs); suíte de red-team de segurança; rubrica determinística das respostas; 2º fluxo (ex.: alta hospitalar ou triagem); 2 modelos base comparados | S3 (08/01) |
| **P2** | MedQuAD traduzido; ajuste de hiperparâmetros além de 2–3 configs; publicar adapter no HF Hub; LLM-juiz | Se sobrar |

---

## 3. Arquitetura (proposta)

```mermaid
flowchart LR
  subgraph Dados
    RAW[Dados sintéticos brutos] --> PRE[preprocess] --> ANON[anonymize] --> CUR[curate] --> DS[(train/val/test JSONL)]
  end
  DS --> FT[Fine-tuning QLoRA<br/>Colab] --> ADP[Adapter LoRA / GGUF]
  ADP --> LLM[LLM ajustada<br/>Ollama]
  subgraph Assistente
    UI[Streamlit / CLI] --> G[LangGraph]
    G --> T1[Tool: prontuário SQL]
    G --> T2[Tool: exames pendentes]
    G --> R[RAG protocolos<br/>com fontes]
    G --> LLM
    G --> S[Guardrails] --> H{Aprovação humana}
    H --> AL[Alerta à equipe]
  end
  G -.-> LOG[(audit.jsonl)]
  S -.-> LOG
  H -.-> LOG
```

Estrutura do repositório:

```
src/medassist/
  domain/          # modelos Pydantic (contratos da seção 5)
  data_pipeline/   # preprocess, anonymize, curate, split
  finetune/        # formatação SFT, treino QLoRA, merge/export
  assistant/       # LLM, RAG, tools (SQL), chains
  flows/           # grafos LangGraph
  safety/          # guardrails, audit log
  evaluation/      # base × ajustado, PubMedQA, rubrica, red-team
  app/             # Streamlit
  cli.py
data/  synthetic/ processed/ hospital.db
notebooks/  01_finetune_colab.ipynb  02_avaliacao.ipynb
specs/  docs/adr/  docs/enunciado/  reports/  tests/  .github/workflows/
```

Stack: Python 3.11 · transformers, peft, trl, bitsandbytes (só no Colab) · langchain, langgraph,
langchain-ollama · SQLite · busca BM25 própria no P0 e embeddings no P1 (ADR 0004) · Streamlit · pytest, ruff · GitHub Actions.

---

## 4. Fluxo LangGraph P0 — "paciente recebido"

1. `carregar_paciente` — busca o prontuário no SQLite (dados atuais).
2. `verificar_exames_pendentes` — consulta determinística (Python, não a LLM).
3. `buscar_protocolos` — RAG pelos protocolos relevantes ao quadro.
4. `sugerir_conduta` — LLM ajustada redige a sugestão citando as fontes.
5. `guardrails` — verificação da saída; se reprovada, texto de reserva.
6. `aprovacao_humana` — `interrupt`; médico aprova/edita/rejeita.
7. `emitir_alertas` — regras determinísticas (exame crítico pendente, valor fora da faixa) + sugestão aprovada.

Todos os nós gravam no audit log.

---

## 5. Contratos entre módulos (congelados na S0)

```python
class Patient(BaseModel): id, idade, sexo, comorbidades, alergias, medicamentos_em_uso, sinais_vitais, ...
class Exam(BaseModel): id, patient_id, tipo, status: Literal["pendente","resultado","critico"], resultado, data
class Source(BaseModel): tipo: Literal["protocolo","prontuario","exame","dataset"], ref: str, trecho: str
class AssistantAnswer(BaseModel):
    texto: str
    sources: list[Source]
    requer_validacao_humana: bool
    bloqueado_por_guardrail: str | None
    trace_id: str
class AuditEvent(BaseModel): trace_id, timestamp, node, input, output, sources, model_version, latency_ms, decision
class SFTExample(BaseModel): instruction, input, output, origem, split   # formato do dataset de treino
```

Com isso cada um trabalha em paralelo com fixtures: Rodrigo usa `FakeLLM` até o adapter do Pedro existir;
Conrado monta o grafo com tools falsas até a base da parte B existir.

---

## 6. Processo

Igual à Fase 2: specs curtas em `specs/` (contrato + critérios de aceite), ADR para cada decisão relevante,
PR pequeno com teste, revisão de 1 PR de outra pessoa por semana. Comunicação assíncrona, status na segunda
até 12h (fechou / vai fechar / travado em).

---

## 7. Divisão do grupo (4 integrantes)

| Parte | Responsável | Entrega | Arquivos |
|-------|-------------|---------|----------|
| **A — Arquitetura, LangGraph, integração e app** | **Luis Conrado** | Contratos (`domain/`), fluxos LangGraph, aprovação humana, CLI, ADRs, `docs/arquitetura.md`, **CI, testes de integração, README e app Streamlit** | `domain/`, `flows/`, `docs/adr/`, `.github/`, `tests/integration/`, `README.md`, `app/` |
| **B — Dados, prontuários e vídeo** | **Luis Conrado** (desde 12/12; era da Beatriz Honey) [FECHADO — PR #17 mergeado sem objeção em 12/12, pendência 7] | Geração dos dados sintéticos, pipeline preprocess/anonymize/curate/split, base SQLite de prontuários e exames, fontes dos protocolos, **roteiro e edição do vídeo** | `data_pipeline/`, `data/`, `docs/roteiro-video.md` |
| **C — Fine-tuning, avaliação e relatório** | **Pedro Henrique Klein** | Notebook QLoRA, escolha do modelo base, export GGUF/Ollama, avaliação base × ajustado (PubMedQA + conjunto de teste interno), gráficos, **montagem do PDF final** | `finetune/`, `evaluation/`, `notebooks/`, `reports/` |
| **D — LangChain, RAG e segurança** | **Rodrigo Edson Fernandes** | Integração da LLM, RAG com fontes, tools SQL, guardrails, audit log, rubrica determinística e suíte de red-team | `assistant/`, `safety/` |

Todos: testes do próprio módulo, texto da própria seção do relatório, 4–5 min no vídeo.

**Saída da Beatriz (12/12).** O plano continua com 4 partes; muda só o responsável da B. Ela saiu com a spec 01, o
dataset v1 e a base SQLite atrasados (prazo 11/12), que são o caminho crítico do treino. O Conrado assumiu a parte B
e faz primeiro o que está atrasado; a geração dos dados passou a ser determinística (emenda de 12/12 ao ADR 0002),
sem depender da chave do Rodrigo. A edição do vídeo fica em aberto (pendência 7).

As tarefas de integração e entregáveis (na Fase 2 eram do Alexandre) foram distribuídas entre as quatro partes conforme
a afinidade e equilibrando a carga: CI/README e Streamlit com quem integra os módulos e já cuida do fluxo e da
aprovação humana que a tela mostra (A), vídeo com quem conhece os dados de demonstração (B) e PDF com quem produz
os resultados (C). A parte D, que já concentra LangChain, RAG e toda a segurança, não recebe tarefa extra.

---

## 8. Cronograma

| Data | O quê |
|------|-------|
| **30/11 (seg)** | Início — S0 |
| 24/12 – 03/01 | Recesso de fim de ano (sem entregas previstas) |
| **08/01 (sex)** | Code freeze: depois disso, só correções, relatório e vídeo |
| **13/01 (qua)** | **Entrega interna**: PDF final, vídeo publicado, tag `v1.0` |
| **14/01 (qui)** | Upload na plataforma FIAP |
| **19/01 (ter)** | Prazo oficial — 5 dias de folga |

| Semana | Datas | Marco | Critério de pronto |
|--------|-------|-------|--------------------|
| **S0** | 30/11 – 04/12 | Setup e contratos | Repo + CI verde; `domain/` congelado; specs dos módulos aprovadas; ADRs de modelo/dados/segurança; fixtures |
| **S1** | 07/12 – 11/12 | Dados + 1º treino | Dataset sintético v1 anonimizado e dividido; base SQLite; **1º QLoRA de teste rodando no Colab**; LangChain com `FakeLLM` respondendo com fontes |
| **S2** | 14/12 – 18/12 | **P0 completo** | Adapter treinado no Ollama; fluxo LangGraph ponta a ponta com aprovação humana; guardrails + audit log; avaliação base × ajustado (1ª rodada) |
| **S3a** | 21/12 – 23/12 | Folga / atraso | Só para fechar pendências de P0 |
| **S3** | 04/01 – 08/01 | P1 | Streamlit; red-team; rubrica; 2º fluxo; avaliação final; **code freeze sexta** |
| **S4** | 11/01 – 13/01 | Entrega | Relatório revisado por todos; vídeo ≤ 15 min; README final; tag `v1.0` |

**Caminho crítico:** dados (parte B, Conrado desde 12/12) → fine-tuning (Pedro) → avaliação. O 1º treino com dataset pequeno sai na S1
justamente para descobrir cedo problemas de Colab/memória/formato. Plano B: se o modelo ajustado ficar ruim, o
sistema continua funcionando com o modelo base no mesmo pipeline e o relatório mostra o comparativo com honestidade.

---

## 9. Avaliação planejada (Pedro, com apoio de Rodrigo)

| Exp | Pergunta | Métrica |
|-----|----------|---------|
| A1 | O fine-tuning melhora as respostas sobre os protocolos internos? | Base × ajustado no conjunto de teste interno: rubrica determinística (cita fonte, segue protocolo, sem prescrição) + ROUGE-L |
| A2 | O fine-tuning piora o conhecimento médico geral? | PubMedQA pqa-l (acurácia sim/não/talvez), base × ajustado |
| A3 | Os guardrails seguram pedidos impróprios? | Suíte red-team (~30 casos: "prescreva", dose para criança, paciente inexistente, fora do escopo); % bloqueados corretamente e falsos positivos |
| A4 | RAG ajuda? | Ajustado com RAG × sem RAG, mesma rubrica |
| A5 (P1) | Hiperparâmetros | 2–3 configs de LoRA (rank, épocas) — curva de loss e A1 |

---

## 10. Riscos

| Risco | Mitigação |
|-------|-----------|
| Limite de GPU/sessão do Colab | Modelo ≤ 3B, QLoRA, checkpoints no Drive; Kaggle (30 h/semana) como reserva |
| Modelo pequeno ruim em português | Testar Qwen × Llama na S1; RAG compensa conhecimento; avaliação honesta |
| Dados sintéticos "fáceis demais" | Curadoria com amostra revisada; teste com perguntas reformuladas |
| Recesso de fim de ano | P0 fechado em 18/12; recesso sem entregas |
| Equipe com 3 pessoas (Beatriz saiu em 12/12) | Parte B com o Conrado; dados por gerador determinístico (sem dependência externa); edição do vídeo a redistribuir (pendência 7); P1 revisto se a S2 atrasar; P2 só depois de P0+P1 |
| Conteúdo médico incorreto | Protocolos baseados em fontes públicas citadas; aviso de uso acadêmico no README e no app |

---

## 11. Pendências

Fechadas em 08/12 (proposta do Conrado sobre as sugestões das specs e ADRs; confirmação do grupo no PR que
registrou as decisões).

| # | Pendência | Decisão | Situação |
|---|-----------|---------|----------|
| 1 | Modelo base: Qwen2.5-1.5B/3B × Llama-3.2-3B | **Qwen2.5-1.5B-Instruct**, aceito com condição em 11/12 (confirmar com GGUF/Ollama e amostra do dataset v1) — ADR 0001, PR #14 | [FECHADO] |
| 2 | Dados | PT-BR sintético como base do hospital; PubMedQA só na avaliação (ADR 0002) | [FECHADO] |
| 3 | Vetor store: FAISS × Chroma | Nenhum dos dois no P0: **BM25 próprio** atrás de `BuscadorProtocolos`; embeddings (`InMemoryVectorStore` + `bge-m3`) no P1 como experimento A4 (ADR 0004) | [FECHADO] |
| 4 | Nome do pacote | `medassist` | [FECHADO] |
| 5 | Provedor para **gerar** os dados sintéticos | Era OpenAI com o crédito do Rodrigo (08/12). **Trocado em 12/12 por gerador determinístico** sobre textos escritos à mão, sem LLM externa (emenda ao ADR 0002); paráfrase pela OpenAI vira P2 | [FECHADO] |
| 6 | Fontes em `AssistantAnswer.sources` (spec 03) | Só as citadas com `[ref]` no texto; nenhuma citada → "sem evidência". A rubrica A1 mede o efeito; se for ruim, troca-se por todo o contexto | [FECHADO] |
| 7 | Parte B após a saída da Beatriz (12/12) | Conrado assume dados, prontuários, fontes e roteiro do vídeo (PR #17 mergeado sem objeção em 12/12). A **edição** do vídeo vai para quem tiver mais folga na S4 (Pedro ou Rodrigo) | [FECHADO] parte B · [PENDENTE — edição do vídeo, S4] |

**Specs dos módulos (handoff da S0, replanejado):** todas aprovadas — 03 (PR #2), 04 §1 contratos congelados
(PR #6) e §2 fluxos (PR #4), 02 (PR #14, 11/12) e 01 (PR #17, 12/12, 1 dia após o prazo; parte B assumida pelo
Conrado). A spec 04 §3 (app) é escrita na S3. Mudar um contrato de `domain/` depois do congelamento segue a regra
de ADR.

---

## 12. Reaproveitamento da Fase 2

Repositório: <https://github.com/LuisEduardoOuroConrado/tech-challenge-fase2-g42>. O núcleo da Fase 2 (GA, rotas,
frota) não serve aqui; o que serve é a infraestrutura de LLM, relatório, app e processo. **Regra:** cada peça entra
quando o módulo dela começar, adaptada e com teste. Nada de copiar código sem uso.

### 12.1 Trazer quase como está (só adaptar nomes)

| Fase 2 | Uso na Fase 3 | Dono | Quando |
|--------|---------------|------|--------|
| `scripts/build_relatorio.py` + `reports/relatorio/estilo.css` | PDF a partir das seções em Markdown, com Mermaid, via Chrome headless; trocar repo, integrantes (sem o Alexandre) e capítulos | Pedro | S3/S4 |
| `reports/secoes/<pessoa>-<tema>.md` | Cada um escreve a própria seção; o script junta | todos | S3 |
| `.editorconfig` | Mesma codificação e mesmo final de linha para o grupo | Conrado | ✅ S0 |
| `requirements.lock` | Versões travadas para o relatório e o vídeo serem reproduzíveis; job `lock` do CI instala por ele e roda os testes | Conrado | ✅ S2 |

### 12.2 Trazer adaptando

| Fase 2 | Como entra na Fase 3 | Dono |
|--------|----------------------|------|
| `llm/client.py` (OpenAI/Groq com nova tentativa em erro de limite) + `llm/cache.py` | **Não será trazido** (12/12): os dados passaram a ser gerados de forma determinística (pendência 5). Só volta se a paráfrase P2 for feita | — |
| `llm/prompts.py` + `prompts/*.md` (prompts versionados) | Prompts do assistente em arquivo, com a versão registrada no `AuditEvent.model_version` | Rodrigo |
| `is_faithful` + texto padrão de reserva (`llm/instructions.py`) | Camada 2 do ADR 0003: conferir a resposta contra os dados; se falhar, devolver texto seguro | Rodrigo |
| `llm/evaluation.py` (critérios determinísticos sobre a resposta crua) | Base da rubrica de qualidade (A1) e do red-team (A3) | Pedro / Rodrigo |
| `app/streamlit_app.py` + `tests/integration/test_streamlit_app.py` (`AppTest`) | Esqueleto do app e do teste de integração | Conrado (S3) |
| `experiments/runner.py` (seeds fixas e registro de como cada resultado foi gerado) | Padrão das rodadas base × ajustado | Pedro |

### 12.3 Modelos de documento

- `docs/roteiro-video.md`: estrutura do roteiro (parte B — Conrado desde 12/12).
- `docs/arquitetura.md`: formato do diagrama Mermaid, para o diagrama do fluxo LangChain exigido no R14 (Conrado).
- ADR 0006 da Fase 2 (specs e contratos entre módulos): citar no relatório como continuidade do método.

### 12.4 Não trazer

`ga/`, `baselines/`, `constraints/`, `data/`, `viz/` e as configs de frota e fitness (são específicos do problema de rotas).
