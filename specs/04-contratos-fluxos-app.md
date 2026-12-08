# Spec 04 — Contratos, fluxos LangGraph e app

**Parte:** A · **Responsável:** Luis Conrado · **Revisor:** a definir (1 pessoa de outra parte) · **Situação:** rascunho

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
- [ ] Aprovado por uma pessoa de outra parte (regra de 08/12, igual à das specs) → contratos **congelados**.
      As partes B e C pedem mudança depois disso pela regra abaixo.

### Mudanças depois de congelado

ADR em `docs/adr/` + aviso ao grupo + snapshot regenerado no mesmo PR (instruções no docstring do teste).

## 2. Fluxos LangGraph — S1

A escrever: estado do grafo, nós da seção 4 do planejamento, `interrupt` de aprovação humana, regras de alerta.

## 3. App Streamlit — S3

A escrever.
