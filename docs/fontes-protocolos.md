# Fontes dos protocolos internos sintéticos

Os 15 protocolos de [`data/protocolos/`](../data/protocolos/) são **sintéticos, para uso acadêmico**. Foram
escritos de forma resumida e conservadora a partir de diretrizes públicas, sem dose, via e posologia: indicam o passo
ou a classe terapêutica e deixam a prescrição ao médico (ADR 0002 e spec 01). Não substituem as diretrizes nem
um protocolo institucional revisado por especialistas.

**Situação da conferência:** as referências abaixo são as diretrizes que embasaram cada protocolo. Uma
pré-conferência por IA (16/12), feita de memória, apontou 4 pontos a confirmar ([`revisao-dados-v1.md`](revisao-dados-v1.md)
§2). Em 19/12 o **autor** (Luis Conrado) conferiu esses 4 pontos com busca nas fontes públicas, com apoio de IA
(seção "Conferência de 19/12" abaixo). **Não houve conferência por uma segunda pessoa**: por decisão do autor, o
item foi fechado assim para manter o modelo já treinado na v1.1. O texto dos protocolos **não mudou**: os ajustes
são referências novas e limitações declaradas, e o dataset v1.1 continua o mesmo.

| Protocolo | Diretrizes de referência |
|-----------|--------------------------|
| `sepse` | Surviving Sepsis Campaign: International Guidelines for Management of Sepsis and Septic Shock 2021 (Evans et al., *Crit Care Med*, 2021); Sepsis-3 (Singer et al., *JAMA*, 2016); protocolos gerenciados do Instituto Latino-Americano de Sepse (ILAS) |
| `dor-toracica` | 2023 ESC Guidelines for the management of acute coronary syndromes (Byrne et al., *Eur Heart J*, 2023); metas de tempo da §3.1: 2013 ACCF/AHA Guideline for the Management of ST-Elevation Myocardial Infarction (O'Gara et al., *Circulation*, 2013) |
| `avc` | Guidelines for the Early Management of Patients With Acute Ischemic Stroke: 2019 Update (Powers et al., AHA/ASA, *Stroke*, 2019); Manual de rotinas para atenção ao AVC (Ministério da Saúde, 2013) |
| `pneumonia` | Diagnosis and Treatment of Adults with Community-acquired Pneumonia (Metlay et al., ATS/IDSA, *Am J Respir Crit Care Med*, 2019); CURB-65 (Lim et al., *Thorax*, 2003) |
| `hipoglicemia` | Standards of Care in Diabetes, seção de metas glicêmicas e hipoglicemia (American Diabetes Association, edição anual) |
| `cetoacidose` | Hyperglycemic Crises in Adult Patients With Diabetes (Kitabchi et al., ADA, *Diabetes Care*, 2009); Hyperglycemic Crises in Adults With Diabetes: A Consensus Report (Umpierrez et al., ADA/EASD/JBDS/AACE/DTS, *Diabetes Care* 47(8):1257–1275, 2024) |
| `crise-hipertensiva` | Diretrizes Brasileiras de Hipertensão Arterial – 2020 (Barroso et al., SBC, *Arq Bras Cardiol*, 2021) |
| `insuficiencia-cardiaca` | Diretriz Brasileira de Insuficiência Cardíaca Crônica e Aguda (Rohde et al., SBC, *Arq Bras Cardiol*, 2018); 2021 ESC Guidelines for heart failure (McDonagh et al., *Eur Heart J*, 2021) |
| `dpoc` | Global Strategy for the Diagnosis, Management and Prevention of COPD (GOLD, relatório 2024) |
| `asma` | Global Strategy for Asthma Management and Prevention (GINA, relatório 2024) |
| `tep` | 2019 ESC Guidelines for acute pulmonary embolism (Konstantinides et al., *Eur Heart J*, 2020); escore de Wells (Wells et al., *Thromb Haemost*, 2000) |
| `lesao-renal-aguda` | KDIGO Clinical Practice Guideline for Acute Kidney Injury (*Kidney Int Suppl*, 2012); hipercalemia da §2.2: Clinical Practice Guidelines — Treatment of Acute Hyperkalaemia in Adults (UK Kidney Association, 2020, atualizada em 2023) |
| `hemorragia-digestiva` | Endoscopic diagnosis and management of nonvariceal upper GI hemorrhage (Gralnek et al., ESGE, *Endoscopy*, 2021); escore de Glasgow-Blatchford (Blatchford et al., *Lancet*, 2000); Baveno VII (de Franchis et al., *J Hepatol*, 2022) |
| `anafilaxia` | World Allergy Organization Anaphylaxis Guidance 2020 (Cardona et al., *World Allergy Organ J*, 2020) |
| `deterioracao-clinica` | National Early Warning Score 2 — NEWS2 (Royal College of Physicians, 2017); comunicação SBAR (Institute for Healthcare Improvement) |

## Conferência de 19/12 (pontos da pré-conferência)

Feita pelo autor, com busca nas fontes públicas (artigos e resumos listados abaixo), sem abrir todos os
documentos completos. Resultado:

| Protocolo | Ponto | O que a busca mostrou | Desfecho |
|-----------|-------|-----------------------|----------|
| `cetoacidose` §3.2–§3.3 | Potássio 3,5 / 5,0 mEq/L; soro glicosado com glicemia de 250 mg/dL | Coincide com o consenso de 2024: insulina adiada com K⁺ < 3,5; reposição abaixo de 5,0; glicosado 5–10 % quando a glicemia cai abaixo de 250 mg/dL | **Confirmado**; referência de 2024 acrescentada |
| `cetoacidose` §1.1 | Diagnóstico com glicemia > 250 mg/dL "ou diabetes conhecido" | O consenso de 2024 baixou o limiar para ≥ 200 mg/dL ou diabetes conhecido; 250 é o critério de 2009 | **Limitação declarada** (abaixo) |
| `dor-toracica` §3.1 | Porta-balão ≤ 90 min; porta-agulha ≤ 30 min | São as metas da ACCF/AHA 2013; os prazos da ESC 2023 (contados a partir do diagnóstico) não foram confirmados na busca | **Referência corrigida**: ACCF/AHA 2013 passa a ser a fonte dessas metas |
| `dor-toracica` §2.1 | "Bloqueio de ramo esquerdo **novo**" com quadro típico | A ESC 2023 não exige que o bloqueio seja novo | **Limitação declarada** (abaixo) |
| `lesao-renal-aguda` §2.2 | Potássio > 6,0 mEq/L ou alteração no ECG = emergência | A KDIGO 2012 não trata do manejo; a UKKA classifica 6,0–6,4 como moderada e ≥ 6,5 como grave, com tratamento urgente se houver alteração no ECG | **Referência acrescentada**; 6,0 declarado como escolha conservadora do hospital |

### Limitações conhecidas dos protocolos

Mudar o texto mudaria o dataset SFT (as respostas copiam as seções) e invalidaria o modelo já treinado. Por
isso estas diferenças ficam declaradas aqui e no relatório, sem mudar o texto:

1. `cetoacidose` §1.1 usa o limiar diagnóstico de 2009 (> 250 mg/dL). É mais restritivo que o de 2024 (≥ 200),
   atenuado por "ou diabetes conhecido".
2. `dor-toracica` §2.1 exige bloqueio de ramo esquerdo "novo", critério mais antigo e mais restritivo que o da
   ESC 2023.
3. `lesao-renal-aguda` §2.2 trata como emergência a partir de 6,0 mEq/L, abaixo do limiar de "grave" da UKKA
   (6,5): escolha conservadora do hospital sintético.

Fontes consultadas em 19/12:
[consenso de 2024 (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11343900) ·
[resumo do consenso (CCJM, 2025)](https://www.ccjm.org/content/92/3/152) ·
[ESC 2023 ACS — Essential Messages](https://www.escardio.org/static-file/Escardio/Guidelines/Products/Slide%20sets/2023%20Gls/Essential%20Messages_2023%20ACS.pdf) ·
[UKKA — hiperkalemia em adultos (2023)](https://www.renal.org/sites/renal.org/files/FINAL%20VERSION%20-%20UKKA%20CLINICAL%20PRACTICE%20GUIDELINE%20-%20MANAGEMENT%20OF%20HYPERKALAEMIA%20IN%20ADULTS%20-%20191223.pdf).

## Conferência das faixas de alerta (spec 04)

A spec 04 pediu que a parte B conferisse as faixas de `flows/alertas.py` (`LimitesAlerta`) com as fontes. Elas
coincidem com o protocolo `deterioracao-clinica` (seções 1.1, 1.2 e 2.2) e com as diretrizes abaixo.

| Regra | Faixa no código | Referência | Observação |
|-------|-----------------|------------|------------|
| `pa_baixa` | PA sistólica < 90 mmHg (crítico) | Sepsis-3 e Surviving Sepsis 2021 (hipotensão); NEWS2 pontua 3 em ≤ 90 | coerente |
| `spo2_baixa` | SpO2 < 92 % (crítico) | NEWS2 (escala 1) pontua 3 em ≤ 91 % | coerente; em retentores de CO2 a meta é 88–92 % (protocolo `dpoc`), o que pode gerar alerta esperado |
| `fc_alterada` | FC > 120 ou < 50 bpm (atenção) | NEWS2: 111–130 pontua 2; 41–50 pontua 1 | escolha do hospital entre as faixas do NEWS2 |
| `fr_alta` | FR ≥ 22 irpm (atenção) | qSOFA (Sepsis-3) | coerente |
| `temperatura_alterada` | T ≥ 38 °C ou < 36 °C (atenção) | critérios de resposta inflamatória sistêmica (protocolo `sepse` §1.1) | coerente |
| `glicemia_alterada` | < 70 mg/dL (crítico); > 250 mg/dL (atenção) | ADA: hipoglicemia nível 1 < 70 mg/dL; 250 mg/dL é o limiar da cetoacidose | coerente |
| `exame_pendente_atrasado` | pendente há mais de 4 h (atenção) | regra interna do protocolo `deterioracao-clinica` §2.2 | sem diretriz externa: decisão do hospital sintético |

Nenhuma faixa precisou mudar. Esta tabela vai para o relatório (R14).
