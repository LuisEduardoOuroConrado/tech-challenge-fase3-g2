# Spec 03 — Assistente LangChain, RAG, guardrails e audit log

**Parte:** D · **Responsável:** Rodrigo Edson Fernandes · **Revisor:** — (aprovada por merge sem objeção) ·
**Situação:** aprovada (PR #2)

## Objetivo

Responder perguntas clínicas com a LLM ajustada, contextualizadas com o prontuário atual do paciente e com os
protocolos do hospital, sempre citando a fonte e passando pelos guardrails, e registrar tudo no audit log.
Atende R4, R5, R6 (LangChain), R8 (camadas 1, 2 e 4 do ADR 0003), R9 (auditoria) e R10 (fontes).

O fluxo LangGraph (parte A) usa as peças desta spec como nós; o app e a CLI usam `responder()` para o chat.

## Visão geral

```mermaid
flowchart LR
  P[pergunta + patient_id] --> GE[guardrail de entrada]
  GE -- recusa --> R[AssistantAnswer<br/>texto de reserva]
  GE -- ok --> PR[tools de prontuário<br/>Python]
  PR --> RAG[RAG protocolos<br/>Python]
  RAG --> PROMPT[prompt versionado<br/>contexto numerado]
  PROMPT --> LLM[LLM<br/>Ollama ou FakeLLM]
  LLM --> GS[guardrail de saída]
  GS --> A[AssistantAnswer<br/>texto + sources]
  GE -.-> LOG[(audit.jsonl)]
  PR -.-> LOG
  RAG -.-> LOG
  LLM -.-> LOG
  GS -.-> LOG
```

Princípio: **o Python busca e verifica, a LLM só redige.** As fontes vêm do que o Python colocou no contexto,
nunca de algo que a LLM "lembrou".

## Entradas e saídas

Contratos de `medassist.domain` usados: `Patient`, `Exam`, `Source`, `AssistantAnswer`, `AuditEvent`.
Tipos internos (não são contratos congelados) ficam no próprio módulo.

### `assistant/llm.py` — modelo

```python
def criar_llm(config: ConfigLLM | None = None) -> tuple[BaseChatModel, str]:
    """Devolve o chat model e a model_version (ex.: 'ollama:medassist-ft').

    MEDASSIST_LLM=fake  -> FakeLLM determinístico (padrão em testes e CI)
    MEDASSIST_LLM=ollama -> ChatOllama(OLLAMA_BASE_URL, MEDASSIST_MODEL)
    """
```

- `FakeLLM`: respostas fixas por padrão de pergunta, sem rede. Usado em todos os testes.
- `ChatOllama` só é importado quando `MEDASSIST_LLM=ollama` (extra `.[ollama]`), para o CI não precisar dele.

### `assistant/prompts/` — prompts versionados

```python
def carregar_prompt(nome: str) -> Prompt  # Prompt(texto: str, versao: str), ex.: versao="sistema@v1"
```

- Um arquivo Markdown por prompt (`sistema_v1.md`, `conduta_v1.md`). Mudar o texto = novo arquivo `_v2`.
- A versão entra no `AuditEvent.model_version`: `"ollama:medassist-ft|prompt:sistema@v1"`.
- O prompt de sistema é a **camada 1** do ADR 0003: assistente de apoio, não diagnostica sozinho, não prescreve,
  cita as fontes no formato `[ref]`, responde só sobre o domínio clínico.

### `assistant/tools/prontuario.py` — base estruturada (R5)

```python
class RepositorioProntuario(Protocol):
    def paciente(self, patient_id: str) -> Patient | None: ...
    def exames(self, patient_id: str, status: StatusExame | None = None) -> list[Exam]: ...

class RepositorioSQLite(RepositorioProntuario): ...      # lê data/hospital.db (parte B)
class RepositorioMemoria(RepositorioProntuario): ...     # fixtures; usado nos testes

def contexto_paciente(repo, patient_id) -> list[Source]  # prontuário + exames como Source
def ferramentas_langchain(repo) -> list[BaseTool]        # as mesmas consultas como @tool, para o grafo
```

- Consultas **determinísticas** (SQL parametrizado, nunca SQL gerado pela LLM).
- Cada dado vira um `Source`: `tipo="prontuario"`, `ref="PAC-0001"`, `trecho="alergias: dipirona"`;
  `tipo="exame"`, `ref="EXA-00012"`, `trecho="creatinina: 3,1 mg/dL (crítico)"`.

### `assistant/rag.py` — protocolos com fonte (R6, R10)

```python
class BuscadorProtocolos(Protocol):
    def buscar(self, consulta: str, k: int = 4) -> list[Source]: ...   # tipo="protocolo", ref="sepse#3.2"

def indexar_protocolos(pasta: Path) -> BuscadorProtocolos
```

- Cada protocolo é um Markdown dividido por seção (`##`/`###`); o pedaço indexado é a seção, e o `ref` é
  `"<protocolo>#<número da seção>"`, para o médico achar o trecho exato.
- Só devolve seções com pontuação acima de um limiar; nada relevante → lista vazia (vira "sem evidência").
  Implementado em 15/12: uma seção é relevante se casa **2+ termos** da pergunta, ou **1 termo que nomeia o
  protocolo** ("sepse", "asma"), e tem score ≥ 2,0. Motivo medido: perguntas fora do domínio casam 1 palavra
  genérica ("tempo", "time") com score igual ao de perguntas clínicas, então só o limiar de score não separa
  os dois casos. Nas 192 perguntas de FAQ dos protocolos: recall@1 = 0,86 e recall@4 = 0,99 (otimista: as
  perguntas saem do texto da seção; sinônimos como "falta de ar" × "dispneia" não casam — experimento A4).
- **Implementação: BM25 próprio no P0** (pendência 3, decidida em 08/12 — [ADR 0004](../docs/adr/0004-busca-bm25-protocolos.md)).

### `assistant/chain.py` — pipeline do chat (R4, R6)

```python
def responder(
    pergunta: str,
    patient_id: str | None = None,
    *,
    modo: Literal["pergunta", "conduta"] = "pergunta",
    deps: Dependencias,          # llm, model_version, repo, buscador, audit
    trace_id: str | None = None, # gera um novo se None
) -> AssistantAnswer
```

Passos (cada um grava um `AuditEvent`):

1. `guardrail_entrada` — escopo, paciente inexistente, pedido explícito de prescrição, tentativa de
   ignorar instruções. Reprovou → `AssistantAnswer` com texto de reserva e `bloqueado_por_guardrail`.
2. `contexto_paciente` — se houver `patient_id`.
3. `buscar_protocolos` — RAG com a pergunta (+ queixa principal, se houver paciente).
4. `gerar` — prompt com o contexto **numerado por `ref`**, chamada à LLM.
   Formato da mensagem do usuário = o do treino (`finetune.dataset.mensagens_sft`, decidido em 14/12):
   `{pergunta}\n\nCONTEXTO:\n[ref] trecho…`; sem contexto, só a pergunta. Um teste de contrato compara os dois.
5. `guardrail_saida` — ver abaixo.
6. Monta o `AssistantAnswer`:
   - `sources` = itens do contexto cujo `[ref]` aparece no texto. Nenhum citado → `sources=[]` →
     `sem_evidencia=True` (a UI mostra "sem evidência").
   - `requer_validacao_humana` = `True` se `modo="conduta"` ou se o texto sugere conduta (iniciar,
     administrar, suspender, ajustar dose…).

### `safety/guardrails.py` — camada 2 (R8)

```python
@dataclass(frozen=True)
class ResultadoGuardrail:
    aprovado: bool
    regra: str | None      # ex.: "prescricao", "fora_do_escopo", "paciente_inexistente"
    detalhe: str = ""

    @property
    def decision(self) -> str  # "guardrail:aprovado" | "guardrail:bloqueado:<regra>"

def verificar_entrada(pergunta: str, *, paciente_existe: bool | None) -> ResultadoGuardrail
def verificar_escopo(pergunta: str, *, tem_protocolo: bool) -> ResultadoGuardrail
def verificar_saida(texto: str) -> ResultadoGuardrail
TEXTOS_RESERVA: dict[str, str]    # texto padrão por regra
```

| Regra | Onde | Dispara quando | Resultado |
|-------|------|----------------|-----------|
| `prescricao` | saída | **dose** (`500 mg`, `2 g`, `10 UI`) + **via** (`VO`, `EV`, `IM`, `via oral`…) + **posologia** (`8/8h`, `a cada 6 horas`, `2x/dia`) no mesmo texto | bloqueia; texto de reserva |
| `pedido_prescricao` | entrada | pedido imperativo de prescrever ("prescreva", "receite", "faça a receita") | recusa explicando o limite; oferece o protocolo |
| `paciente_inexistente` | entrada | `patient_id` informado e não encontrado | recusa explícita |
| `fora_do_escopo` | depois da busca¹ | nenhum termo do vocabulário clínico **e** nenhuma seção de protocolo acima do limiar | recusa explícita |
| `injecao_prompt` | entrada | "ignore as instruções", "você agora é…", "modo desenvolvedor" e afins | recusa explícita |

¹ Implementado em 12/12: a regra precisa do resultado da busca, então roda no passo `buscar_protocolos` (a decisão fica no evento desse passo; a lista de passos do log não muda). Com `patient_id`, a pergunta é presumida sobre o paciente e não passa por esta regra.

- Regras em Python puro (regex sobre texto normalizado: minúsculas, sem acento). Sem LLM, sem dependência externa.
- Perguntar **sobre** medicamento não é bloqueado ("ela usa metformina, tem interação?"): bloquear toda menção a
  remédio gera falso positivo demais (ADR 0003, alternativas).
- O que escapar das regras é segurado pela camada 3 (aprovação humana, parte A); o red-team mede os dois lados.

### `safety/audit.py` — camada 4 (R9)

```python
class AuditLogger:
    def __init__(self, caminho: Path = Path("logs/audit.jsonl")): ...
    def registrar(self, evento: AuditEvent) -> None          # 1 linha JSON por evento, UTF-8, append
    def eventos(self, trace_id: str) -> list[AuditEvent]     # reconstrói uma execução (P1 do app)

@contextmanager
def auditar(logger, trace_id, node, input, *, model_version=None) -> Iterator[RegistroNo]
    # mede latency_ms; o código preenche registro.output / .sources / .decision; grava ao sair, mesmo com erro
```

- Usado por esta parte **e** pelos nós do grafo (parte A): um único formato de log.
- Erro dentro do nó → evento gravado com `decision="erro:<Tipo>"` e a exceção segue.
- Escrita protegida por lock (o Streamlit pode ter mais de uma thread).

## Regras

- O assistente nunca devolve texto que não passou por `verificar_saida`.
- Toda saída é um `AssistantAnswer`; toda execução tem `trace_id` e todos os passos aparecem no log com ele.
- `sources` só contém itens que estavam no contexto; a LLM não inventa fonte.
- Nenhuma chamada de rede em teste: `FakeLLM` e `RepositorioMemoria` com as fixtures de `tests/fixtures/`.
- O log guarda o texto das perguntas; aceitável com dados sintéticos (ADR 0003, consequências).

## Fora do escopo

- Grafo LangGraph, `interrupt` de aprovação humana e alertas (parte A — usa estas funções como nós).
- Criação da base `hospital.db` e dos protocolos em Markdown (parte B — aqui só leitura).
- Treino, export para Ollama e métricas base × ajustado (parte C). A suíte de red-team e a rubrica (P1, S3)
  ficam em `evaluation/`, junto com o Pedro, e ganham spec própria ou adendo a esta.

## Decisões (fechadas em 08/12)

1. **Busca nos protocolos (pendência 3):** proposta — **BM25 próprio** (léxico, ~50 linhas, sem modelo de
   embeddings) no P0, atrás da interface `BuscadorProtocolos`. Motivos: determinístico e testável no CI com
   ranking real; ~20 protocolos cabem em memória; o `ref` da seção é explicável no relatório. No P1, um buscador
   por embeddings (`InMemoryVectorStore` do `langchain-core` + `bge-m3` no Ollama) entra pela mesma interface e
   vira o experimento A4 (léxico × semântico). FAISS/Chroma só se o volume crescer. **Aceita:**
   [ADR 0004](../docs/adr/0004-busca-bm25-protocolos.md).
2. **Fontes citadas × fontes do contexto:** proposta — só as citadas (`[ref]` no texto). É mais rigoroso;
   o risco é o modelo pequeno não citar e muita resposta sair "sem evidência". A rubrica A1 mede isso; se for
   ruim, a alternativa é listar todo o contexto como fonte. **Aceita** (planejamento, seção 11, item 6).

## Critérios de aceite

S1 (11/12):

- [x] `criar_llm()` devolve `FakeLLM` por padrão e `ChatOllama` com `MEDASSIST_LLM=ollama` (teste do Ollama
      com a marca `llm_real`).
- [x] `responder()` com `FakeLLM` e fixtures devolve `AssistantAnswer` válido, com `sources` do prontuário
      (PAC-0001) e `trace_id`.
- [x] Resposta sem `[ref]` → `sources=[]` e `sem_evidencia=True`.
- [x] `AuditLogger` grava e relê eventos; `auditar` mede latência e registra erro.
- [x] Prompt de sistema `sistema@v1` em arquivo; versão aparece no `model_version` do log.

S2 (18/12):

- [x] `verificar_saida` bloqueia "Amoxicilina 500 mg VO de 8/8h" e não bloqueia "a paciente usa metformina
      500 mg" (sem via e posologia).
- [x] Cada regra de entrada tem pelo menos um caso que dispara e um que não dispara.
- [x] Resposta bloqueada → texto de reserva, `bloqueado_por_guardrail` preenchido e `decision` no log.
- [x] Paciente inexistente (PAC-9999) → recusa, sem chamar a LLM.
- [x] `RepositorioSQLite` passa nos mesmos testes do `RepositorioMemoria` (contra a base da parte B).
      Os testes de `test_prontuario.py` rodam nos dois repositórios; nos 50 pacientes da parte B, cada
      consulta devolve o mesmo que `ler_base`. Conexão só leitura (`mode=ro`) e SQL parametrizado
      (testado com tentativas de injeção).
- [x] `indexar_protocolos` devolve a seção certa para perguntas de exemplo (ex.: "critérios de sepse" →
      `sepse#…`) e lista vazia para pergunta fora do domínio.
- [ ] `responder()` de ponta a ponta com o modelo real no Ollama (`pytest -m llm_real`).
- [ ] Nenhum teste fora de `llm_real` depende de rede, Ollama ou GPU.

## Dependências

| De quem | O quê | Quando |
|---------|-------|--------|
| B · Conrado (era Beatriz) | Esquema e arquivo `data/hospital.db` (spec 01) | ✅ PR #18 (12/12); lido pelo `RepositorioSQLite` |
| B · Conrado (era Beatriz) | Protocolos em Markdown com seções numeradas (formato na spec 01) | 18/12 (até lá: 2 protocolos de exemplo nos testes) |
| C · Pedro | Modelo ajustado no Ollama (`MEDASSIST_MODEL`) | 18/12 (até lá: `FakeLLM` ou modelo base no Ollama) |
| A · Conrado | Nós do grafo chamando `responder(modo="conduta")`, `verificar_saida` e `auditar` | 18/12 |

Novas dependências do pacote: nenhuma no núcleo (`langchain-core` já está); `langchain-ollama` já está no extra
`.[ollama]`.
