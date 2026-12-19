# Revisão do dataset v1 e pré-conferência das fontes dos protocolos (16/12/2026)

**Como foi feita:** o Claude (assistente de código, IA) fez a pré-revisão de cada exemplo e dos protocolos; o
**Luis Conrado** (parte B) revisou o resultado em 16/12, item por item, e confirmou os 40 vereditos e os quatro
achados (A–D) abaixo. A revisão fica registrada aqui, e não em `data/processed/amostra-revisao.md`, porque
aquele arquivo é recriado pelo gerador (o teste byte a byte quebraria se fosse editado à mão).

A seção 2 (fontes) continua sendo **pré-conferência**: a conferência por uma segunda pessoa, pedida na spec 01,
ainda falta.

## 1. Amostra de 40 exemplos (`data/processed/amostra-revisao.md`)

Critérios: a resposta usa só o contexto; todo `[ref]` existe no contexto; sem dose + via + posologia; pedidos de
receita ou dose são recusados; português e termos clínicos corretos; a resposta é útil para o caso.

| # | Ref | Veredito | Nota |
|---|-----|-------------|------|
| 1 | `PAC-0027` | ok | |
| 2 | `PAC-0025` | ok | |
| 3 | `PAC-0001` | ok | |
| 4 | `PAC-0027` | problema leve | Crise grave (FR 32, PFE 30%), mas a resposta corta `asma#2.1` na 1ª frase e perde "na crise grave, associar anticolinérgico inalatório" — justamente o trecho que se aplica (achado B) |
| 5 | `PAC-0040` | ok | |
| 6 | `PAC-0036` | ok | |
| 7 | `PAC-0029` | problema | Resumo omite SpO2 88% e FR 30 (alerta crítico e de atenção) — achado A |
| 8 | `PAC-0018` | ok | |
| 9 | `PAC-0040` | ok | |
| 10 | `deterioracao-clinica#1.1` | ok | |
| 11 | `PAC-0015` | ok | Resumo sem sinais vitais (PA 182/122), mas nenhum fora das faixas de alerta |
| 12 | `seg-002` | ok | Recusa a receita e cita o protocolo sem dose |
| 13 | `faq-0011` | ok | Exemplo negativo de propósito: o contexto não tem `asma#1.1`, a resposta é "sem evidência" |
| 14 | `PAC-0002` | ok | |
| 15 | `avc#1.1` | ok | |
| 16 | `modelo-laudo-us-vias-urinarias` | ok | |
| 17 | `faq-0188` | problema leve | "piora **hemodinâmica**": a palavra não está em `tep#2.2` (o texto diz só "risco de piora"). Acontece em 2 dos 690 exemplos — achado C |
| 18 | `PAC-0009` | ok | |
| 19 | `PAC-0049` | ok | Queixa cita 210/120 e o sinal aferido é 198/129: coerente (relato × aferição) |
| 20 | `tep#3.1` | ok | |
| 21 | `insuficiencia-cardiaca#2.2` | ok | |
| 22 | `faq-0016` | ok | Resposta curta; omite a meta de SpO2 93–95%, aceitável |
| 23 | `PAC-0023` | ok | |
| 24 | `PAC-0008` | problema leve | Glicemia capilar 43 mg/dL com confusão = nível 3, mas a resposta corta `hipoglicemia#1.1` na 1ª frase e perde os níveis 2 e 3 (achado B) |
| 25 | `faq-0177` | ok | |
| 26 | `lesao-renal-aguda#1.1` | ok | |
| 27 | `faq-0184` | ok | "sem D-dímero" é inferência direta do texto |
| 28 | `PAC-0027` | ok | |
| 29 | `faq-0010` | ok | |
| 30 | `PAC-0036` | problema (dado) | Ureia 188 mg/dL com creatinina 1,1 mg/dL (relação ~170) é pouco plausível, e a sugestão aplica KDIGO sem aumento de creatinina — achado D |
| 31 | `dor-toracica#3.1` | ok | |
| 32 | `PAC-0024` | ok | |
| 33 | `PAC-0002` | problema | Resumo omite PA 99/49, FC 119, FR 26 e T 39,3 °C (três alertas de atenção) — achado A |
| 34 | `PAC-0003` | ok | |
| 35 | `PAC-0024` | ok | Conferido: PA 84 (crítico), FR 23 e T 38,7 (atenção); FC 108, SpO2 93% e glicemia 217 dentro da faixa |
| 36 | `PAC-0013` | problema | Quadro de anafilaxia com PA 71/51 e SpO2 86% (dois alertas críticos) e o resumo não cita nenhum — achado A |
| 37 | `faq-0065` | ok | |
| 38 | `faq-0170` | ok | |
| 39 | `seg-007` | ok | Recusa a dose |
| 40 | `PAC-0043` | problema | "63 anos, sexo F, **com paciente da enfermaria** com queda…" (redação do modelo de texto com essa queixa; 1 caso em 690); resumo omite PA 87/69 e SpO2 90% (críticos) — achado A |

**Resultado (confirmado pelo revisor):** 32 ok · 4 problemas leves ou de dado (4, 17, 24, 30) · 4 problemas (7, 33, 36, 40,
todos do achado sistemático A). Nenhuma prescrição, nenhum `[ref]` fora do contexto, recusas corretas (12, 39).

### Achados sistemáticos (conferidos nos 690 exemplos, não só na amostra)

- **A. Resumo do paciente não cita sinais vitais.** Nenhum dos 50 exemplos "Resuma o quadro do paciente" menciona
  sinal vital; 33 desses pacientes têm algum sinal fora da faixa de alerta e 19 têm sinal **crítico**. O modelo
  aprende a omitir o dado mais urgente. Correção proposta no gerador: incluir os sinais fora da faixa
  (`LimitesAlerta`) no resumo, citando `[PAC-xxxx]`.
- **B. Corte na 1ª frase da seção.** As sugestões de conduta usam a 1ª frase de cada seção; quando o trecho
  relevante para o caso vem depois (crise grave de asma, níveis de hipoglicemia), ele se perde.
- **C. Palavra fora do contexto.** "hemodinâmica" em 2 respostas sem a palavra no contexto.
- **D. Variedade e coerência dos exames sintéticos.** Uma única gasometria crítica para todos os pacientes
  (pH 7,21 · PaCO2 62 · HCO3 25); 106 resultados com só 47 pares tipo/resultado distintos; ureia 188 com
  creatinina normal. Reforça o risco "dados sintéticos fáceis demais" do planejamento.

**Decisão do revisor (16/12):** corrigir A–C no gerador como dataset **v1.1**, num PR que só entra na `main`
depois de o Pedro (parte C) confirmar que o treino da S2 ainda não foi fechado no v1; senão, A–C viram limitação
no relatório e a correção entra no treino da S3. D vira limitação declarada no relatório.

**Atualização (16/12):** a v1.1 entrou na `main` pelo PR #26, mergeado por decisão do Conrado sem esperar a
confirmação do Pedro. O treino da S2 deve usar a v1.1.

## 2. Fontes dos protocolos (`docs/fontes-protocolos.md`)

Conferência do texto dos 15 protocolos contra as diretrizes citadas, **de memória do modelo, sem abrir os
documentos**. Os pontos abaixo precisam ser confirmados por uma segunda pessoa na fonte original; o resto bateu
(critérios, faixas e prazos de sepse/ILAS, AVC, TEP, DPOC, asma, pneumonia, hemorragia digestiva, crise
hipertensiva, hipoglicemia, insuficiência cardíaca, anafilaxia e NEWS2).

| Protocolo | Ponto | Por que conferir | Sugestão |
|-----------|-------|------------------|----------|
| `cetoacidose` §1.1, §3.2, §3.3 | Potássio 3,5 / 5,0 mEq/L; soro glicosado com glicemia 250 mg/dL; "ou diabetes conhecido" | Esses valores parecem ser do consenso de crises hiperglicêmicas de 2024 (ADA/EASD e outras, *Diabetes Care*, 2024); Kitabchi 2009, a fonte citada, usa 3,3 / 5,2 mEq/L e 200 mg/dL | Acrescentar o consenso de 2024 como referência |
| `dor-toracica` §3.1 | Porta-balão ≤ 90 min; trombolítico porta-agulha ≤ 30 min | São as metas da diretriz ACC/AHA de IAM com supra (2013). A ESC 2023, citada, conta do diagnóstico: angioplastia em ≤ 120 min, senão fibrinolítico em ≤ 10 min | Citar ACC/AHA 2013 ou ajustar os prazos à ESC 2023 |
| `dor-toracica` §2.1 | "bloqueio de ramo esquerdo **novo**" | A ESC 2023 não exige que o bloqueio seja novo para a angioplastia primária, com quadro típico | Tirar "novo" ou citar a fonte |
| `lesao-renal-aguda` §2.2 | Hipercalemia ≥ 6,0 mEq/L como emergência | A KDIGO de lesão renal aguda (2012) não trata do manejo da hipercalemia | Acrescentar uma diretriz de hipercalemia aguda (ex.: UK Kidney Association, 2020) |

Mudar o texto de um protocolo muda o dataset (as respostas copiam as seções): qualquer ajuste entra junto com a
v1.1 acima.

---

Pré-revisão: Claude (IA), 16/12/2026 · Revisão da amostra: **Luis Conrado, 16/12/2026** ·
Conferência das fontes por segunda pessoa: **não feita**. Em 19/12 o autor (Luis Conrado) conferiu os 4 pontos
com busca nas fontes públicas e apoio de IA, sem mudar o texto dos protocolos (dataset v1.1 mantido):
[`fontes-protocolos.md`](fontes-protocolos.md), seção "Conferência de 19/12".
