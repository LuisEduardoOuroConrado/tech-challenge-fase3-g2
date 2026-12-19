# Spec 04 — Contratos, fluxos LangGraph e app

**Parte:** A · **Responsável:** Luis Conrado · **Revisor:** — (aprovada por merge sem objeção) · **Situação:** §1 contratos **congelados** (PR #6) · §2 fluxos aprovada (PR #4) · §3 app implementada (S3, 19/12)

Esta spec é entregue em duas etapas. A **seção 1 (contratos)** fecha na S0, porque as partes B, C e D dependem
dela. As seções 2 e 3 (fluxos e app) entram na S1.

## 1. Contratos (`medassist.domain`) — S0

### Objetivo

Definir os tipos que circulam entre os módulos, para que as quatro partes trabalhem em paralelo com fixtures.
Atende diretamente R8 (decisão humana), R9 (auditoria), R10 (fontes) e R13 (formato do dataset).

### Modelos

| Modelo | Quem produz | Quem consome | Observações |
|--------|-------------|--------------|-------------|
| `SinaisVitais` | B (base SQLite) | D (tools), A (alertas) | faixas fisiológicas plausíveis; campo ausente = não aferido |
| `Patient` | B | D, A | id pseudônimo `PAC-0000`; **sem** nome, CPF, endereço etc. |
| `Exam` | B | D, A | id `EXA-00000`; `pendente` sem resultado; `resultado`/`critico` exigem resultado e `resultado_em` |
| `Source` | D (RAG, tools) | A, app, audit | `ref` aponta o item exato (`sepse#3.2`, `PAC-0001`, `EXA-00012`, `pubmedqa:123`) |
| `AssistantAnswer` | D / A | app, audit | `sem_evidencia` é calculado: `True` quando não há fontes |
| `HumanReview` | A (nó de aprovação) | A, audit | `editado` exige `texto_final` |
| `Alert` | A | app, audit | `origem="regra"` (Python) ou `"sugestao_aprovada"` |
| `AuditEvent` | todos os nós | D (`audit.jsonl`), app | `input`/`output` só aceitam valores JSON |
| `SFTExample` | B | C | `ref` permite checar vazamento entre splits; `split` ∈ train/val/test |

Diferenças em relação ao rascunho da seção 5 do planejamento:
- `Exam.data` virou `solicitado_em` + `resultado_em`, para calcular há quanto tempo o exame está pendente.
- `SFTExample` ganhou `ref`, o documento de origem, usado para garantir que o mesmo documento não caia em dois splits.
- Novos: `SinaisVitais`, `HumanReview` e `Alert`, exigidos pelo fluxo da seção 4.

Utilitários: `novo_trace_id()` (uuid4 hex, 32 caracteres) e `agora()` (UTC).

### Regras

- Todos os modelos são imutáveis e rejeitam campos desconhecidos.
- Datas sempre com fuso horário (`AwareDatetime`).
- Nenhum identificador pessoal direto em nenhum contrato. A anonimização acontece antes, no `data_pipeline`.

### Fixtures (`tests/fixtures/`)

| Arquivo | Conteúdo |
|---------|----------|
| `pacientes.json` | PAC-0001 (suspeita de sepse, alergia a dipirona, DRC), PAC-0002 (dor torácica), PAC-0003 (sem queixas, sem sinais vitais) |
| `exames.json` | 3 pendentes, 1 com resultado, 1 crítico (creatinina do PAC-0001) |
| `sft_exemplos.jsonl` | 1 exemplo por split: protocolo, FAQ e laudo |
| `domain_schema.json` | snapshot do JSON Schema de todos os contratos |

As fixtures `pacientes`, `exames` e `sft_exemplos` do `tests/conftest.py` já devolvem objetos validados.

### Critérios de aceite

- [x] Modelos da tabela implementados em `src/medassist/domain/models.py`.
- [x] Testes das regras (imutabilidade, campos extras, padrões de id, exame × status, edição humana, fontes).
- [x] Snapshot do schema: qualquer mudança faz `test_contratos_congelados.py` falhar até ser regenerado.
- [x] Aprovado por uma pessoa de outra parte (regra de 08/12, igual à das specs) → contratos **congelados**.
      As partes B e C pedem mudança depois disso pela regra abaixo.

### Mudanças depois de congelado

ADR em `docs/adr/` + aviso ao grupo + snapshot regenerado no mesmo PR (instruções no docstring do teste).

## 2. Fluxos LangGraph — S1

### Objetivo

Automatizar o fluxo P0 "paciente recebido" (planejamento, seção 4): carregar o prontuário, listar exames
pendentes, buscar protocolos, pedir à LLM uma sugestão de conduta com fontes, verificar a sugestão, **parar para
o médico aprovar, editar ou rejeitar** e emitir alertas. Atende R7 (fluxo LangGraph), R8 (camada 3 do ADR 0003:
aprovação humana), R9 (todo nó no audit log) e R10 (fontes na sugestão e nos alertas).

### Grafo `paciente_recebido`

```mermaid
flowchart TD
  I([início: patient_id]) --> CP[carregar_paciente]
  CP -- não existe --> FIM([fim: encerrado])
  CP --> EP[verificar_exames_pendentes]
  EP --> BP[buscar_protocolos]
  BP --> SC[sugerir_conduta<br/>LLM]
  SC --> GR[guardrails]
  GR -- bloqueada --> EA[emitir_alertas]
  GR -- aprovada --> AH{{aprovacao_humana<br/>interrupt}}
  AH -- aprovado / editado / rejeitado --> EA
  EA --> FIM2([fim: concluído])
```

| Nó | O que faz | Determinístico? | Grava no estado |
|----|-----------|-----------------|-----------------|
| `carregar_paciente` | `repo.paciente(patient_id)`; não existe → encerra com motivo `paciente_inexistente`, sem chamar a LLM | sim | `paciente` |
| `verificar_exames_pendentes` | `repo.exames(patient_id)`; separa pendentes e críticos | sim | `exames` |
| `buscar_protocolos` | `buscador.buscar(queixa principal + comorbidades)` | sim (BM25, ADR 0004) | `protocolos` |
| `sugerir_conduta` | `responder(pergunta montada, patient_id, modo="conduta", trace_id=...)` (spec 03) | não (LLM) | `sugestao` |
| `guardrails` | confere `sugestao.bloqueado_por_guardrail` e roda `verificar_saida` de novo sobre o texto (defesa em profundidade, custo zero) | sim | `guardrail` |
| `aprovacao_humana` | `interrupt(payload)`; retoma com um `HumanReview` | — (humano) | `revisao` |
| `emitir_alertas` | regras de alerta (abaixo) + alerta da conduta, se aprovada ou editada | sim | `alertas` |

Sugestão bloqueada pelo guardrail **não** vai para aprovação (não há conduta a aprovar), mas os alertas de regra
são emitidos do mesmo jeito: eles não dependem da LLM.

### Estado do grafo (`flows/estado.py`)

Tipo interno do módulo (não é contrato congelado), montado só com contratos de `domain/`:

```python
class EstadoPacienteRecebido(TypedDict, total=False):
    trace_id: str  # também é o thread_id do checkpointer
    patient_id: str
    paciente: Patient | None
    exames: list[Exam]
    protocolos: list[Source]
    sugestao: AssistantAnswer | None
    guardrail: str  # ResultadoGuardrail.decision, ex.: "guardrail:aprovado"
    revisao: HumanReview | None
    alertas: list[Alert]
    encerrado: str | None  # motivo de fim antecipado, ex.: "paciente_inexistente"
```

### Interface pública (`flows/paciente_recebido.py`)

```python
@dataclass(frozen=True)
class DependenciasFluxo:
    repo: RepositorioProntuario              # spec 03 (RepositorioMemoria nos testes)
    buscador: BuscadorProtocolos             # spec 03
    responder: Callable[..., AssistantAnswer]  # assistant.chain.responder com as deps já aplicadas
    audit: AuditLogger                       # spec 03
    relogio: Callable[[], datetime] = agora  # injetável: testes usam relógio fixo
    limites: LimitesAlerta = LimitesAlerta() # faixas das regras de alerta

def construir_grafo(deps: DependenciasFluxo, checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph

@dataclass(frozen=True)
class ResultadoFluxo:
    trace_id: str
    situacao: Literal["aguardando_revisao", "concluido", "encerrado"]
    sugestao: AssistantAnswer | None
    alertas: list[Alert]
    motivo: str | None                       # quando "encerrado"

def iniciar(grafo, patient_id: str, *, trace_id: str | None = None) -> ResultadoFluxo   # roda até o interrupt ou o fim
def retomar(grafo, trace_id: str, revisao: HumanReview) -> ResultadoFluxo               # Command(resume=revisao)
```

CLI: `medassist fluxo PAC-0001` roda até a aprovação, mostra a sugestão com as fontes e pergunta
aprovar / editar / rejeitar; depois mostra os alertas e o `trace_id`. O app Streamlit (seção 3) usa as mesmas
`iniciar` e `retomar`.

### Aprovação humana (`interrupt`)

- Checkpointer: `InMemorySaver` (testes, CLI e Streamlit, guardado na sessão). `thread_id` = `trace_id`.
  Persistência em disco (`SqliteSaver`, pacote `langgraph-checkpoint-sqlite`) só se o app precisar no P1.
- Payload do `interrupt`: `{"trace_id", "patient_id", "sugestao": AssistantAnswer, "exames_pendentes",
  "alertas_previstos"}` — o médico vê a sugestão, as fontes e o que já vai virar alerta.
- A retomada exige um `HumanReview` válido com o **mesmo** `trace_id`; outro valor → `ValueError`, o grafo
  continua parado.
- `editado` → o `texto_final` do médico substitui a sugestão no alerta. O texto do médico **não** passa pelo
  guardrail de prescrição: prescrever com validação humana é exatamente o permitido (R8). Fica no log.
- `rejeitado` → nenhum alerta de conduta; os alertas de regra saem normalmente.
- O LangGraph **reexecuta o nó do início** ao retomar. Por isso o nó `aprovacao_humana` não tem efeito colateral
  antes do `interrupt`: o evento de auditoria é gravado só depois da decisão (`decision="humano:<decisão>"`,
  `input` com o `revisor`). A espera é registrada pelo nó `guardrails` (`output.proximo="aprovacao_humana"`).

### Regras de alerta (`flows/alertas.py`)

Funções puras: `alertas_de_regra(paciente, exames, agora, limites) -> list[Alert]`. Um alerta por regra e item,
com `origem="regra"` e a fonte que o disparou (`EXA-…` ou `PAC-…` com o trecho do valor).

| Regra | Dispara quando | Nível |
|-------|----------------|-------|
| `exame_critico` | exame com `status="critico"` | `critico` |
| `exame_pendente_atrasado` | exame pendente há mais de `limites.horas_pendente` (padrão 4 h) | `atencao` |
| `pa_baixa` | PA sistólica < 90 mmHg | `critico` |
| `spo2_baixa` | SpO₂ < 92 % | `critico` |
| `fc_alterada` | FC > 120 ou < 50 bpm | `atencao` |
| `fr_alta` | FR ≥ 22 irpm | `atencao` |
| `temperatura_alterada` | T ≥ 38 °C ou < 36 °C | `atencao` |
| `glicemia_alterada` | glicemia capilar < 70 (`critico`) ou > 250 mg/dL (`atencao`) | `critico`/`atencao` |

Faixas iniciais, configuráveis em `LimitesAlerta`; a parte B confere com as fontes públicas de
`docs/fontes-protocolos.md` e a tabela final vai para o relatório. Sinal vital ausente não dispara nada.
Conduta aprovada ou editada vira um alerta extra: `nivel="info"`, `origem="sugestao_aprovada"`,
`motivo` = texto final, `sources` = fontes da sugestão.

Exemplo com as fixtures (relógio fixo em 01/12 14:00 −03:00): PAC-0001 → `exame_critico` (creatinina),
`exame_pendente_atrasado` (lactato e hemoculturas), `pa_baixa`, `spo2_baixa`, `fr_alta`, `temperatura_alterada`;
PAC-0003 (sem sinais vitais nem exames) → nenhum.

### Regras

- Nenhuma conduta sai como alerta sem `HumanReview` com decisão `aprovado` ou `editado`.
- Todo nó grava um `AuditEvent` com o `trace_id` da execução, usando `auditar` (spec 03); erro no nó → evento
  `decision="erro:<Tipo>"` e a exceção segue.
- Consultas, exames pendentes e alertas são calculados em Python; a LLM só redige a sugestão.
- Paciente inexistente encerra o fluxo antes de qualquer chamada à LLM.
- Testes sem rede, Ollama ou GPU: `FakeLLM`, `RepositorioMemoria`, fixtures e relógio fixo.

### Fora do escopo

- `responder`, guardrails, RAG e `AuditLogger` (parte D, spec 03): o fluxo só os chama.
- ~~2º fluxo (alta hospitalar ou triagem): P1, S3, adendo a esta seção.~~ Feito como triagem: seção 2.1.
- Envio real de alertas (e-mail, pager): o alerta é registrado no estado, no log e mostrado na CLI e no app.

### Decisões pendentes (propostas, decisão do grupo)

1. **RAG em dobro:** `responder()` já busca os protocolos por dentro, então o nó `buscar_protocolos` repete a
   busca. Proposta — `responder()` ganha um parâmetro opcional `protocolos: list[Source] | None` (se vier,
   não busca de novo). Alternativa: juntar os nós 3 e 4 num só e o grafo perde um passo visível. Decisão com o
   Rodrigo (spec 03).

### Critérios de aceite

S1 (11/12), com dublês de `responder`, `verificar_saida` e `auditar` nas assinaturas da spec 03:

- [x] `iniciar(grafo, "PAC-0001")` para em `aguardando_revisao` com a sugestão, as fontes e os alertas previstos
      no payload.
- [x] `retomar` com `aprovado` → `concluido`, alertas de regra + 1 alerta `sugestao_aprovada`.
- [x] `retomar` com `editado` → alerta usa o `texto_final`; com `rejeitado` → só alertas de regra.
- [x] `retomar` com `trace_id` diferente → `ValueError`, grafo continua parado.
- [x] `PAC-9999` → `encerrado` com motivo `paciente_inexistente`; o dublê de `responder` não é chamado.
- [x] Sugestão bloqueada → não passa por `aprovacao_humana`; alertas de regra emitidos.
- [x] `alertas_de_regra`: cada regra com um caso que dispara e um que não; o exemplo PAC-0001/PAC-0003 acima.
- [x] Todo nó executado aparece no log com o mesmo `trace_id`; `aprovacao_humana` grava **um** evento, não dois.

Implementado em `flows/` com os dublês em `tests/dubles.py` (`test_fluxo_paciente_recebido.py`,
`test_alertas.py`). Descobertas da implementação:

- Ao restaurar o checkpoint, o LangGraph reconstrói os contratos **sem validar** e os modelos aninhados
  (`sources`, `sinais_vitais`) voltam como `dict`. `flows/estado.py::normalizar` revalida o estado lido.
- Se a retomada falha dentro do nó, o LangGraph guarda o valor inválido e o repete nas tentativas seguintes.
  Por isso `retomar` valida o `HumanReview` (mesmo `trace_id`, execução parada) **antes** de retomar.
- O checkpointer (`novo_checkpointer()`) libera explicitamente os contratos de `domain/` no serializador,
  que avisa que vai bloquear tipos não registrados.

S2 (18/12):

- [x] Mesmos testes com `responder`, `verificar_saida` e `AuditLogger` reais da parte D e `FakeLLM`.
- [x] `medassist fluxo PAC-0001` de ponta a ponta na CLI, com `FakeLLM` (`test_cli_fluxo.py`).
- [ ] Com `MEDASSIST_LLM=ollama`, o mesmo comando roda com o modelo real: teste `llm_real` escrito, falta o
      modelo da parte C no Ollama.
- [x] Teste de integração em `tests/integration/` lendo o `audit.jsonl` e reconstruindo a execução pelo `trace_id`,
      com o `AuditLogger` real (`test_audit_fluxo.py`).

Implementado em 11/12: `flows/montagem.py::montar_dependencias` liga as peças reais ao grafo; nos testes só o LLM
(`FakeLLM`) é falso. Sobram em `tests/dubles.py` o log em memória e `verificar_saida_falso`, que testa a segunda
checagem do nó `guardrails` até a regra `prescricao` real existir. Descobertas:

- O assistente grava os passos `assistente.*` no mesmo log e com o mesmo `trace_id`; eles fecham antes do
  evento `paciente_recebido.sugerir_conduta` que os chamou. O log reconstrói o grafo e o assistente juntos.
- ~~Até a base da parte B existir, `medassist fluxo` lê os pacientes de `tests/fixtures/` e roda sem protocolos
  indexados (`BuscadorFixo` vazio).~~ Desde 16/12, `medassist fluxo` lê por padrão os 50 pacientes de
  `data/processed/` e indexa `data/protocolos/` com o BM25 do PR #22 (`--protocolos` troca a pasta); os testes
  continuam passando as fixtures. `--agora` fixa o relógio dos alertas: os dados são de 01/12/2026 e, com o
  relógio real, todo pendente aparece com centenas de horas de atraso.
- Desde 19/12, `medassist fluxo` lê o prontuário de `data/hospital.db` com o `RepositorioSQLite` da parte D
  (PR #30; `--base` troca o arquivo). `--pacientes` e `--exames` continuam aceitos, juntos, para testes e
  demonstração sem a base. `test_cli_fluxo.py` confere que a base e os JSON da parte B dão o mesmo fluxo
  (mesmos nós, decisões e fontes) e que a falta da base explica como criá-la.
- Com o BM25, a busca do nó `buscar_protocolos` (queixa + comorbidades) acha protocolo para **44 de 50**
  pacientes; PAC-0001 → `dor-toracica#…`. Os 6 sem resultado (ex.: "vômitos com sangue e fezes escuras",
  "falta de ar progressiva com febre") e PAC-0002/0004 (febre + confusão → `pneumonia#1.1`, não `sepse`) são
  limitação léxica do BM25, medida no experimento A4 (spec 02/03). O `FakeLLM` cita as duas primeiras fontes do
  contexto (prontuário e exame), então a demonstração com ele não mostra protocolo citado; com o modelo real,
  as seções entram no contexto da mensagem.
- A busca de protocolos continua em dobro (decisão pendente 1 acima).

### Dependências

| De quem | O quê | Quando |
|---------|-------|--------|
| D · Rodrigo | `responder`, `verificar_saida`, `auditar`/`AuditLogger`, `RepositorioMemoria`, `BuscadorProtocolos` | 11/12 (até lá: dublês com as mesmas assinaturas) |
| D · Rodrigo | Decisão sobre o parâmetro `protocolos` de `responder()` | 11/12 |
| B · Conrado (era Beatriz) | `hospital.db` e conferência das faixas de alerta com as fontes | 11/12 (atrasado) e 18/12 |
| C · Pedro | Modelo no Ollama para o teste `llm_real` | 18/12 |

## 2.1 2º fluxo: `triagem` (NEWS2 + passagem SBAR) — P1

**Escolha (19/12, proposta do Conrado):** triagem, não alta hospitalar. Os dados sintéticos têm sinais vitais e
exames, mas nada de alta (prescrição de alta, orientações, retorno); e o protocolo `deterioracao-clinica` já
define o NEWS2 (§1.3) e a comunicação SBAR (§3.1), então o fluxo tem fonte citável.

```mermaid
flowchart TD
  I([início: patient_id]) --> CP[carregar_paciente]
  CP -- não existe / sem sinais vitais --> FIM([fim: encerrado])
  CP --> EP[verificar_exames_pendentes]
  EP --> NW[calcular_news2<br/>Python]
  NW --> BP[buscar_protocolos<br/>deterioração clínica]
  BP --> SB[redigir_sbar<br/>LLM]
  SB --> GR[guardrails]
  GR -- bloqueada --> EA[emitir_alertas]
  GR -- aprovada --> AH{{aprovacao_humana<br/>interrupt}}
  AH --> EA
  EA --> FIM2([fim: concluído])
```

| Nó | O que faz | Determinístico? |
|----|-----------|-----------------|
| `carregar_paciente` | o mesmo do `paciente_recebido`; paciente sem sinais vitais também encerra (`sem_sinais_vitais`), sem chamar a LLM | sim |
| `verificar_exames_pendentes` | o mesmo do `paciente_recebido` | sim |
| `calcular_news2` | `flows/news2.py`: tabelas do NEWS2 (RCP, 2017; SpO₂ escala 1) sobre FR, SpO₂, PA sistólica, FC e temperatura; `decision="news2:<faixa>"` | sim |
| `buscar_protocolos` | BM25 com consulta fixa sobre NEWS2 e SBAR (traz `deterioracao-clinica#1.3` e `#3.1`) | sim |
| `redigir_sbar` | `responder(modo="conduta")` com o escore já calculado na pergunta; a LLM só redige | não (LLM) |
| `guardrails`, `aprovacao_humana`, `emitir_alertas` | os mesmos do `paciente_recebido`; o alerta de regra é o do NEWS2 e o aprovado sai como "Passagem SBAR …" | sim / humano |

Faixas (protocolo §1.3): **alto** (≥ 7) → `critico`, "acionar o time de resposta rápida"; **urgente** (≥ 5 ou 3
em um parâmetro) → `atencao`, "avaliação médica urgente"; **baixo** → `info`. O alerta cita o prontuário (com
o detalhamento do escore) e `deterioracao-clinica#1.3`.

**Limitação declarada:** o prontuário sintético não registra nível de consciência nem O₂ suplementar. Os dois
entram como 0 ponto e aparecem como "não registrados" no alerta, no log e na tela: o escore é parcial e pode
subestimar o risco. Nos 50 pacientes: 21 alto, 7 urgente, 16 baixo e 6 sem sinais vitais.

Reaproveitamento: `iniciar`, `retomar`, a auditoria por nó e os nós comuns são os do `paciente_recebido`
(parametrizados pelo nome do fluxo e pela função de alertas). O nó de aprovação tem o mesmo nome, então a CLI
(`medassist fluxo PAC-0001 --grafo triagem`) e o app (seletor "Fluxo") tratam os dois fluxos igual.

Critérios de aceite:

- [x] NEWS2 testado nas fronteiras de cada tabela e nas três faixas (`test_news2.py`).
- [x] Grafo com `FakeLLM` e BM25 real: para no `interrupt` com o escore calculado em Python (a LLM recebe o
      escore pronto), aprovado/editado/rejeitado, escore baixo, sem sinais vitais e paciente inexistente sem
      chamar a LLM, SBAR com prescrição retido sem ir para aprovação (`test_fluxo_triagem.py`).
- [x] CLI `--grafo triagem` e app (`test_cli_fluxo.py`, `test_streamlit_app.py`).
- Descoberta: o LangGraph deduz o esquema de entrada do nó pela anotação da função; como o nó envolvido anota
  `EstadoPacienteRecebido`, a chave `news2` sumia. O grafo de triagem passa `input_schema=EstadoTriagem`.

## 3. App Streamlit — S3

### Objetivo

Uma tela para a demonstração e o vídeo (R15) com o que a CLI já faz e o que ela não mostra bem: o fluxo
`paciente_recebido` com a aprovação humana (R7, R8), perguntas ao assistente com as fontes (R6, R10) e a
reconstrução de uma execução pelo `trace_id` a partir do `audit.jsonl` (R9; P1 da seção 2.4 do planejamento).
O app não tem regra de negócio: chama `iniciar`/`retomar`, `responder` e `AuditLogger`, as mesmas peças da CLI.

### Módulos

| Arquivo | Conteúdo |
|---------|----------|
| `app/servicos.py` | Sem Streamlit: `ConfigApp` (caminhos e relógio, lidos do ambiente), `criar_servicos` (repositório SQLite, BM25, audit, grafo e assistente), `perguntar`, `execucoes` e `linha_do_tempo` (leitura do log). Testável com `pytest` puro. |
| `app/streamlit_app.py` | Só a tela: três abas e a barra lateral. |
| `cli.py` | `medassist app` abre o app (`streamlit run`). |

```python
@dataclass(frozen=True)
class ConfigApp:
    base: Path = Path("data/hospital.db")          # MEDASSIST_BASE
    protocolos: Path = Path("data/protocolos")     # MEDASSIST_PROTOCOLOS
    audit: Path = Path("logs/audit.jsonl")         # MEDASSIST_AUDIT
    agora: datetime | None = None                  # MEDASSIST_AGORA (ISO com fuso); None = relógio real
    @classmethod
    def do_ambiente(cls) -> ConfigApp

def criar_servicos(config: ConfigApp, *, llm: BaseChatModel | None = None) -> Servicos
def perguntar(servicos, pergunta: str, patient_id: str | None) -> AssistantAnswer
def execucoes(audit: AuditLogger) -> list[ResumoExecucao]       # mais recente primeiro
def linha_do_tempo(audit: AuditLogger, trace_id: str) -> list[LinhaAudit]
```

### Tela

- **Barra lateral:** aviso de uso acadêmico, modelo em uso (`model_version`), base e quantidade de pacientes,
  relógio da demonstração (o mesmo papel do `--agora` da CLI).
- **Aba "Fluxo do paciente":** escolher o fluxo (`paciente_recebido` ou `triagem`, seção 2.1) e o paciente (código, idade, sexo e queixa; nunca dado pessoal), ver o
  prontuário e os exames, iniciar o fluxo. Parado no `interrupt`: sugestão com as fontes, aviso de "sem evidência"
  quando não há fonte, exames pendentes e alertas previstos; formulário com revisor, decisão (aprovar, editar,
  rejeitar), conduta final (obrigatória ao editar) e comentário. Depois da decisão: alertas emitidos e `trace_id`.
  Sugestão retida pelo guardrail: mostra a regra e os alertas, sem formulário.
- **Aba "Perguntar":** chat com o assistente, com paciente opcional. Cada resposta mostra as fontes, "sem
  evidência", a regra do guardrail que bloqueou e "requer validação humana" (resposta sobre conduta é rascunho:
  quem aprova conduta é o fluxo).
- **Aba "Audit log":** execuções gravadas (mais recente primeiro) e, para a escolhida, a linha do tempo dos nós
  (grafo e assistente) com decisão, latência, fontes e modelo; entrada e saída de cada nó em JSON.

### Regras

- O grafo e o `InMemorySaver` ficam na sessão do Streamlit (`st.session_state`): cada aba do navegador tem as
  suas execuções; o `audit.jsonl` é compartilhado (o `AuditLogger` tem lock entre threads).
- Mudar a configuração (relógio) recria os serviços; execução parada na sessão anterior é descartada, mas o
  log dela continua no arquivo.
- Base inexistente → a tela explica `medassist dados base` e para, sem exceção.
- Testes nunca dependem do modelo real: `MEDASSIST_LLM=fake`.

### Critérios de aceite

- [x] `servicos.py` testado sem Streamlit: configuração do ambiente (relógio sem fuso recusado), pergunta com e
      sem paciente, bloqueio por guardrail, `execucoes` e `linha_do_tempo` de um fluxo real (`test_app_servicos.py`).
- [x] `AppTest` (`tests/integration/test_streamlit_app.py`): o app abre sem erro; fluxo de PAC-0001 até o
      `interrupt` e aprovado, editado e rejeitado pelo formulário, com o evento `humano:<decisão>` no log; editar
      sem conduta final mostra erro e não retoma; pergunta no chat mostra resposta com fontes; aba de log mostra
      os nós da execução; base inexistente mostra a orientação.
- [x] `medassist app` abre o app; o CI instala o extra `[app]` para rodar o `AppTest`.

Implementado em 19/12 (20 testes novos). Descobertas:

- Com o relógio fixo, todos os nós do grafo gravam o mesmo `timestamp`; a lista de execuções é ordenada pela
  posição no arquivo, não pela hora.
- O `responder` do chat é o mesmo `partial` que o fluxo usa (`DependenciasFluxo.responder`): guardrails, fontes
  e audit idênticos nas duas abas.
- `HumanReview` inválido (editar sem conduta final) vira mensagem na tela antes do `retomar`, e o fluxo continua
  parado: a mesma regra da seção 2 (validar antes de retomar).
