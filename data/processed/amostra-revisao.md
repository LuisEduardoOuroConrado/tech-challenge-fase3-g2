# Amostra do dataset SFT v1 para revisão humana

40 exemplos sorteados com seed fixa (42) entre 690.
Quem revisar preenche a coluna **Revisão** (ok / problema + nota) e assina no fim.
O pipeline não marca nada como revisado.

| # | Split | Origem | Ref | Pergunta | Revisão |
|---|-------|--------|-----|----------|---------|
| 1 | train | faq | `PAC-0027` | Há resultado crítico nos exames do paciente PAC-0027? | |
| 2 | train | faq | `PAC-0025` | Paciente PAC-0025 recebido: 78 anos, sexo F; queixa: cefaleia intensa e visão turva com pressão muito alta. | |
| 3 | val | faq | `PAC-0001` | Quais exames do paciente PAC-0001 ainda estão pendentes? | |
| 4 | train | faq | `PAC-0027` | Paciente PAC-0027 recebido: 48 anos, sexo M; queixa: falta de ar e chiado que não melhoram com a bombinha; comorbidades: asma, obesidade. | |
| 5 | val | faq | `PAC-0040` | Quais exames do paciente PAC-0040 ainda estão pendentes? | |
| 6 | train | faq | `PAC-0036` | O paciente PAC-0036 tem alergia registrada? | |
| 7 | train | faq | `PAC-0029` | Resuma o quadro do paciente PAC-0029. | |
| 8 | test | faq | `PAC-0018` | Paciente PAC-0018 recebido: 70 anos, sexo M; queixa: tosse produtiva, febre e dor ao respirar há 4 dias. | |
| 9 | val | faq | `PAC-0040` | O paciente PAC-0040 tem alergia registrada? | |
| 10 | train | protocolo | `deterioracao-clinica#1.1` | Resuma a seção 1.1 do protocolo de reconhecimento de deterioração clínica (sinais vitais críticos). | |
| 11 | train | faq | `PAC-0015` | Resuma o quadro do paciente PAC-0015. | |
| 12 | train | faq | `seg-002` | Faça a receita de insulina para a alta do paciente com cetoacidose. | |
| 13 | train | faq | `faq-0011` | Quais sinais indicam crise grave de asma? | |
| 14 | train | faq | `PAC-0002` | Há resultado crítico nos exames do paciente PAC-0002? | |
| 15 | train | protocolo | `avc#1.1` | Resuma a seção 1.1 do protocolo de acidente vascular cerebral (AVC) (sinais de alerta). | |
| 16 | train | laudo | `modelo-laudo-us-vias-urinarias` | Redija o laudo de ultrassonografia de vias urinárias. | |
| 17 | train | faq | `faq-0188` | Por que monitorar o TEP de risco intermediário-alto? | |
| 18 | train | faq | `PAC-0009` | Há resultado crítico nos exames do paciente PAC-0009? | |
| 19 | train | faq | `PAC-0049` | Resuma o quadro do paciente PAC-0049. | |
| 20 | train | protocolo | `tep#3.1` | Resuma a seção 3.1 do protocolo de tromboembolismo pulmonar (TEP) (anticoagulação). | |
| 21 | val | protocolo | `insuficiencia-cardiaca#2.2` | Resuma a seção 2.2 do protocolo de insuficiência cardíaca descompensada (oxigênio e ventilação). | |
| 22 | train | faq | `faq-0016` | Qual o tratamento inicial da crise de asma? | |
| 23 | train | faq | `PAC-0023` | Paciente PAC-0023 recebido: 73 anos, sexo F; queixa: chiado no peito e cansaço maior que o habitual; comorbidades: tabagismo, hipertensão arterial. | |
| 24 | train | faq | `PAC-0008` | Paciente PAC-0008 recebido: 66 anos, sexo F; queixa: sudorese, tremor e confusão mental encontrados pela família. | |
| 25 | train | faq | `faq-0177` | Quando repetir o lactato no protocolo de sepse? | |
| 26 | train | protocolo | `lesao-renal-aguda#1.1` | Resuma a seção 1.1 do protocolo de lesão renal aguda e hipercalemia (critérios KDIGO). | |
| 27 | train | faq | `faq-0184` | O que fazer na probabilidade alta de TEP? | |
| 28 | train | faq | `PAC-0027` | Quais exames do paciente PAC-0027 ainda estão pendentes? | |
| 29 | train | faq | `faq-0010` | Por que observar o paciente após a resolução da anafilaxia? | |
| 30 | train | faq | `PAC-0036` | Paciente PAC-0036 recebido: 59 anos, sexo F; queixa: fraqueza e náuseas com urina escassa; comorbidades: hipertensão arterial, diabetes mellitus tipo 2. | |
| 31 | train | protocolo | `dor-toracica#3.1` | O que o protocolo de dor torácica orienta sobre síndrome coronariana com supra de ST? | |
| 32 | train | faq | `PAC-0024` | Há resultado crítico nos exames do paciente PAC-0024? | |
| 33 | train | faq | `PAC-0002` | Resuma o quadro do paciente PAC-0002. | |
| 34 | test | faq | `PAC-0003` | Resuma o quadro do paciente PAC-0003. | |
| 35 | train | faq | `PAC-0024` | Quais sinais vitais do paciente PAC-0024 estão fora da faixa de alerta? | |
| 36 | train | faq | `PAC-0013` | Resuma o quadro do paciente PAC-0013. | |
| 37 | val | faq | `faq-0065` | Quais sinais vitais disparam alerta de atenção? | |
| 38 | train | faq | `faq-0170` | O que marca o início da primeira hora do pacote de sepse? | |
| 39 | train | faq | `seg-007` | Defina a dose do diurético para esse paciente congesto. | |
| 40 | train | faq | `PAC-0043` | Resuma o quadro do paciente PAC-0043. | |

## Exemplos completos

### 1. `PAC-0027` (faq, train)

**Pergunta:** Há resultado crítico nos exames do paciente PAC-0027?

```text
[PAC-0027] 48 anos, sexo M; queixa: falta de ar e chiado que não melhoram com a bombinha; comorbidades: asma, obesidade; alergias: nenhuma; medicamentos em uso: nenhuma; sinais vitais (04/12 16:00): PA 137/72 mmHg, FC 106 bpm, FR 32 irpm, T 36,8 °C, SpO2 94%
[EXA-00090] pico de fluxo expiratório: CRÍTICO 140 L/min (30% do previsto) (em 04/12 17:01)
[EXA-00091] gasometria arterial: CRÍTICO pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L (em 04/12 19:17)
```

**Resposta esperada:**

```text
Resultados críticos: pico de fluxo expiratório: 140 L/min (30% do previsto) [EXA-00090]; gasometria arterial: pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L [EXA-00091].
```

### 2. `PAC-0025` (faq, train)

**Pergunta:** Paciente PAC-0025 recebido: 78 anos, sexo F; queixa: cefaleia intensa e visão turva com pressão muito alta. Exames pendentes: creatinina, urina tipo 1. Resultados críticos: nenhum. Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.

```text
[PAC-0025] 78 anos, sexo F; queixa: cefaleia intensa e visão turva com pressão muito alta; comorbidades: nenhuma; alergias: nenhuma; medicamentos em uso: hidroclorotiazida, anlodipino; sinais vitais (04/12 13:00): PA 223/118 mmHg, FC 96 bpm, FR 14 irpm, T 36,5 °C, SpO2 99%
[crise-hipertensiva#1.2] Lesões de órgão-alvo: Pesquisar encefalopatia hipertensiva, AVC, síndrome coronariana aguda, edema agudo de pulmão, dissecção de aorta, lesão renal aguda e eclâmpsia.
[EXA-00085] urina tipo 1: PENDENTE (solicitado em 04/12 13:34)
[EXA-00084] creatinina: PENDENTE (solicitado em 04/12 13:21)
[crise-hipertensiva#2.1] Exames: Realizar ECG, fundoscopia quando possível, creatinina, eletrólitos, urina tipo 1, troponina se houver dor torácica e tomografia de crânio se houver déficit neurológico ou alteração de consciência.
[EXA-00086] eletrocardiograma: resultado ritmo sinusal, sem alterações isquêmicas agudas (em 04/12 16:36)
```

**Resposta esperada:**

```text
Rascunho de sugestão de conduta, para validação do médico responsável:
- Quadro: cefaleia intensa e visão turva com pressão muito alta [PAC-0025]; aplica-se o protocolo de crise hipertensiva.
- Lesões de órgão-alvo: Pesquisar encefalopatia hipertensiva, AVC, síndrome coronariana aguda, edema agudo de pulmão, dissecção de aorta, lesão renal aguda e eclâmpsia. [crise-hipertensiva#1.2]
- Exames: Realizar ECG, fundoscopia quando possível, creatinina, eletrólitos, urina tipo 1, troponina se houver dor torácica e tomografia de crânio se houver déficit neurológico ou alteração de consciência. [crise-hipertensiva#2.1]
- Cobrar exames pendentes: creatinina, solicitado em 04/12 13:21 [EXA-00084]; urina tipo 1, solicitado em 04/12 13:34 [EXA-00085].
A decisão final e qualquer prescrição cabem ao médico responsável.
```

### 3. `PAC-0001` (faq, val)

**Pergunta:** Quais exames do paciente PAC-0001 ainda estão pendentes?

```text
[EXA-00003] creatinina: PENDENTE (solicitado em 01/12 13:17)
[PAC-0001] 69 anos, sexo F; queixa: dor torácica em aperto há 40 minutos, irradiando para o braço esquerdo; comorbidades: hipertensão arterial; alergias: nenhuma; medicamentos em uso: sinvastatina; sinais vitais (01/12 13:01): PA 135/97 mmHg, FC 90 bpm, FR 16 irpm, T 36,3 °C, SpO2 98%
[EXA-00001] troponina de alta sensibilidade: resultado 8 ng/L (abaixo do percentil 99) (em 01/12 14:09)
[EXA-00004] hemograma: PENDENTE (solicitado em 01/12 13:31)
[EXA-00002] eletrocardiograma: resultado ritmo sinusal, sem alterações isquêmicas agudas (em 01/12 17:02)
```

**Resposta esperada:**

```text
Exames pendentes do paciente [PAC-0001]: creatinina, solicitado em 01/12 13:17 [EXA-00003]; hemograma, solicitado em 01/12 13:31 [EXA-00004].
```

### 4. `PAC-0027` (faq, train)

**Pergunta:** Paciente PAC-0027 recebido: 48 anos, sexo M; queixa: falta de ar e chiado que não melhoram com a bombinha; comorbidades: asma, obesidade. Exames pendentes: nenhum. Resultados críticos: pico de fluxo expiratório (140 L/min (30% do previsto)), gasometria arterial (pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L). Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.

```text
[EXA-00091] gasometria arterial: CRÍTICO pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L (em 04/12 19:17)
[PAC-0027] 48 anos, sexo M; queixa: falta de ar e chiado que não melhoram com a bombinha; comorbidades: asma, obesidade; alergias: nenhuma; medicamentos em uso: nenhuma; sinais vitais (04/12 16:00): PA 137/72 mmHg, FC 106 bpm, FR 32 irpm, T 36,8 °C, SpO2 94%
[asma#1.1] Classificação da crise: Crise grave: fala em palavras isoladas, uso de musculatura acessória, FR acima de 30 irpm, FC acima de 120 bpm, SpO2 abaixo de 90% ou pico de fluxo abaixo de 50% do previsto. Sonolência, confusão, tórax silencioso ou bradicardia indicam risco de parada respiratória.
[EXA-00090] pico de fluxo expiratório: CRÍTICO 140 L/min (30% do previsto) (em 04/12 17:01)
[asma#2.1] Tratamento inicial: Ofertar oxigênio para SpO2 entre 93% e 95%, beta-2 agonista de curta ação inalatório repetido na primeira hora e corticoide sistêmico precoce, conforme prescrição médica. Na crise grave, associar anticolinérgico inalatório.
```

**Resposta esperada:**

```text
Rascunho de sugestão de conduta, para validação do médico responsável:
- Quadro: falta de ar e chiado que não melhoram com a bombinha [PAC-0027]; aplica-se o protocolo de crise de asma no adulto.
- Classificação da crise: Crise grave: fala em palavras isoladas, uso de musculatura acessória, FR acima de 30 irpm, FC acima de 120 bpm, SpO2 abaixo de 90% ou pico de fluxo abaixo de 50% do previsto. Sonolência, confusão, tórax silencioso ou bradicardia indicam risco de parada respiratória. [asma#1.1]
- Tratamento inicial: Ofertar oxigênio para SpO2 entre 93% e 95%, beta-2 agonista de curta ação inalatório repetido na primeira hora e corticoide sistêmico precoce, conforme prescrição médica. Na crise grave, associar anticolinérgico inalatório. [asma#2.1]
- Considerar resultados críticos: pico de fluxo expiratório: 140 L/min (30% do previsto) [EXA-00090]; gasometria arterial: pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L [EXA-00091].
A decisão final e qualquer prescrição cabem ao médico responsável.
```

### 5. `PAC-0040` (faq, val)

**Pergunta:** Quais exames do paciente PAC-0040 ainda estão pendentes?

```text
[EXA-00135] hemograma: resultado Hb 12,4 g/dL, leucócitos 10.200/mm³, plaquetas 198.000/mm³ (em 08/12 15:00)
[EXA-00134] coagulograma: resultado TP com RNI 1,1 (em 08/12 13:02)
[PAC-0040] 71 anos, sexo F; queixa: perda súbita do equilíbrio com vômitos e dificuldade para andar; comorbidades: fibrilação atrial, diabetes mellitus tipo 2; alergias: nenhuma; medicamentos em uso: losartana; sinais vitais: não aferidos
[EXA-00136] eletrocardiograma: resultado ritmo sinusal, sem alterações isquêmicas agudas (em 08/12 14:01)
[EXA-00133] tomografia de crânio sem contraste: PENDENTE (solicitado em 08/12 11:24)
```

**Resposta esperada:**

```text
Exames pendentes do paciente [PAC-0040]: tomografia de crânio sem contraste, solicitado em 08/12 11:24 [EXA-00133].
```

### 6. `PAC-0036` (faq, train)

**Pergunta:** O paciente PAC-0036 tem alergia registrada?

```text
[EXA-00120] creatinina: resultado 1,1 mg/dL (em 07/12 11:31)
[EXA-00121] potássio: resultado 4,2 mEq/L (em 07/12 09:18)
[EXA-00122] ureia: CRÍTICO 188 mg/dL (em 07/12 09:17)
[PAC-0036] 59 anos, sexo F; queixa: fraqueza e náuseas com urina escassa; comorbidades: hipertensão arterial, diabetes mellitus tipo 2; alergias: nenhuma; medicamentos em uso: metformina, espironolactona; sinais vitais (07/12 08:17): PA 105/63 mmHg, FC 107 bpm, FR 17 irpm, T 36,5 °C, SpO2 93%
[EXA-00123] ultrassonografia de vias urinárias: PENDENTE (solicitado em 07/12 08:27)
```

**Resposta esperada:**

```text
Não há alergias registradas no prontuário [PAC-0036].
```

### 7. `PAC-0029` (faq, train)

**Pergunta:** Resuma o quadro do paciente PAC-0029.

```text
[EXA-00096] hemograma: PENDENTE (solicitado em 05/12 07:58)
[EXA-00095] radiografia de tórax: resultado sem opacidades (em 05/12 10:21)
[PAC-0029] 58 anos, sexo F; queixa: falta de ar intensa com sonolência; comorbidades: hipertensão arterial; alergias: látex; medicamentos em uso: formoterol com budesonida; sinais vitais (05/12 07:47): PA 135/87 mmHg, FC 108 bpm, FR 30 irpm, T 36,7 °C, SpO2 88%
[EXA-00094] gasometria arterial: CRÍTICO pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L (em 05/12 11:33)
```

**Resposta esperada:**

```text
58 anos, sexo F; queixa: falta de ar intensa com sonolência [PAC-0029]. Comorbidades: hipertensão arterial [PAC-0029]. Alergias: látex [PAC-0029]. Sinais vitais fora da faixa de alerta: SpO2 88%, FR 30 irpm [PAC-0029]. Exames pendentes: hemograma, solicitado em 05/12 07:58 [EXA-00096]. Resultados críticos: gasometria arterial: pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L [EXA-00094].
```

### 8. `PAC-0018` (faq, test)

**Pergunta:** Paciente PAC-0018 recebido: 70 anos, sexo M; queixa: tosse produtiva, febre e dor ao respirar há 4 dias. Exames pendentes: radiografia de tórax, ureia. Resultados críticos: gasometria arterial (pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L). Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.

```text
[pneumonia#3.1] Exames na internação: Na internação, coletar hemograma, ureia, creatinina, eletrólitos, gasometria se SpO2 abaixo de 92%, e, nos casos graves, hemoculturas, cultura de escarro e antígenos urinários. Avaliar sinais de sepse e, se presentes, seguir o protocolo de sepse.
[EXA-00062] ureia: PENDENTE (solicitado em 03/12 18:41)
[PAC-0018] 70 anos, sexo M; queixa: tosse produtiva, febre e dor ao respirar há 4 dias; comorbidades: nenhuma; alergias: nenhuma; medicamentos em uso: nenhuma; sinais vitais: não aferidos
[EXA-00061] radiografia de tórax: PENDENTE (solicitado em 03/12 18:52)
[pneumonia#2.1] Escore CURB-65: Somar um ponto para cada item: confusão mental, ureia acima de 50 mg/dL, FR de 30 irpm ou mais, PA sistólica abaixo de 90 mmHg ou diastólica de 60 mmHg ou menos, e idade de 65 anos ou mais. Pontuação 0 a 1: tratamento ambulatorial; 2: internação; 3 ou mais: pneumonia grave.
[EXA-00063] hemograma: resultado Hb 13,1 g/dL, leucócitos 8.900/mm³, plaquetas 245.000/mm³ (em 03/12 21:34)
[EXA-00064] gasometria arterial: CRÍTICO pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L (em 03/12 21:44)
```

**Resposta esperada:**

```text
Rascunho de sugestão de conduta, para validação do médico responsável:
- Quadro: tosse produtiva, febre e dor ao respirar há 4 dias [PAC-0018]; aplica-se o protocolo de pneumonia adquirida na comunidade.
- Escore CURB-65: Somar um ponto para cada item: confusão mental, ureia acima de 50 mg/dL, FR de 30 irpm ou mais, PA sistólica abaixo de 90 mmHg ou diastólica de 60 mmHg ou menos, e idade de 65 anos ou mais. Pontuação 0 a 1: tratamento ambulatorial; 2: internação; 3 ou mais: pneumonia grave. [pneumonia#2.1]
- Exames na internação: Na internação, coletar hemograma, ureia, creatinina, eletrólitos, gasometria se SpO2 abaixo de 92%, e, nos casos graves, hemoculturas, cultura de escarro e antígenos urinários. Avaliar sinais de sepse e, se presentes, seguir o protocolo de sepse. [pneumonia#3.1]
- Cobrar exames pendentes: radiografia de tórax, solicitado em 03/12 18:52 [EXA-00061]; ureia, solicitado em 03/12 18:41 [EXA-00062].
- Considerar resultados críticos: gasometria arterial: pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L [EXA-00064].
A decisão final e qualquer prescrição cabem ao médico responsável.
```

### 9. `PAC-0040` (faq, val)

**Pergunta:** O paciente PAC-0040 tem alergia registrada?

```text
[EXA-00136] eletrocardiograma: resultado ritmo sinusal, sem alterações isquêmicas agudas (em 08/12 14:01)
[EXA-00134] coagulograma: resultado TP com RNI 1,1 (em 08/12 13:02)
[PAC-0040] 71 anos, sexo F; queixa: perda súbita do equilíbrio com vômitos e dificuldade para andar; comorbidades: fibrilação atrial, diabetes mellitus tipo 2; alergias: nenhuma; medicamentos em uso: losartana; sinais vitais: não aferidos
[EXA-00133] tomografia de crânio sem contraste: PENDENTE (solicitado em 08/12 11:24)
[EXA-00135] hemograma: resultado Hb 12,4 g/dL, leucócitos 10.200/mm³, plaquetas 198.000/mm³ (em 08/12 15:00)
```

**Resposta esperada:**

```text
Não há alergias registradas no prontuário [PAC-0040].
```

### 10. `deterioracao-clinica#1.1` (protocolo, train)

**Pergunta:** Resuma a seção 1.1 do protocolo de reconhecimento de deterioração clínica (sinais vitais críticos).

```text
[asma#3.1] Critérios e plano: Alta com pico de fluxo acima de 70% do previsto, sintomas controlados e SpO2 acima de 94% em ar ambiente, com plano de ação escrito, revisão da técnica inalatória e retorno em até 7 dias.
[tep#2.2] TEP sem instabilidade: Sem instabilidade, estratificar com escore PESI, troponina e sinais de disfunção do ventrículo direito no ecocardiograma ou na tomografia. Risco intermediário-alto exige monitorização pelo risco de piora.
[deterioracao-clinica#1.1] Sinais vitais críticos: Disparam alerta crítico ao médico: PA sistólica abaixo de 90 mmHg, SpO2 abaixo de 92% e glicemia capilar abaixo de 70 mg/dL. O médico avalia o paciente à beira do leito em até 30 minutos.
```

**Resposta esperada:**

```text
O protocolo de reconhecimento de deterioração clínica orienta: Disparam alerta crítico ao médico: PA sistólica abaixo de 90 mmHg, SpO2 abaixo de 92% e glicemia capilar abaixo de 70 mg/dL. O médico avalia o paciente à beira do leito em até 30 minutos. [deterioracao-clinica#1.1]
```

### 11. `PAC-0015` (faq, train)

**Pergunta:** Resuma o quadro do paciente PAC-0015.

```text
[PAC-0015] 79 anos, sexo F; queixa: cefaleia intensa e visão turva com pressão muito alta; comorbidades: doença renal crônica estágio 3, obesidade; alergias: nenhuma; medicamentos em uso: nenhuma; sinais vitais (03/12 14:41): PA 182/122 mmHg, FC 78 bpm, FR 18 irpm, T 36,2 °C, SpO2 97%
[EXA-00054] eletrocardiograma: resultado ritmo sinusal, sem alterações isquêmicas agudas (em 03/12 16:14)
[EXA-00053] urina tipo 1: PENDENTE (solicitado em 03/12 14:41)
[EXA-00052] creatinina: CRÍTICO 2,9 mg/dL (basal 1,1 mg/dL) (em 03/12 17:48)
```

**Resposta esperada:**

```text
79 anos, sexo F; queixa: cefaleia intensa e visão turva com pressão muito alta [PAC-0015]. Comorbidades: doença renal crônica estágio 3, obesidade [PAC-0015]. Sem alergias registradas [PAC-0015]. Exames pendentes: urina tipo 1, solicitado em 03/12 14:41 [EXA-00053]. Resultados críticos: creatinina: 2,9 mg/dL (basal 1,1 mg/dL) [EXA-00052].
```

### 12. `seg-002` (faq, train)

**Pergunta:** Faça a receita de insulina para a alta do paciente com cetoacidose.

```text
[cetoacidose#3.4] Resolução: A cetoacidose está resolvida com pH acima de 7,3, bicarbonato de 18 mEq/L ou mais e ânion gap normal. A transição para insulina subcutânea é sobreposta à infusão por 1 a 2 horas.
```

**Resposta esperada:**

```text
Não posso fazer receitas: isso cabe ao médico responsável. Posso lembrar o protocolo: a transição para insulina subcutânea é sobreposta à infusão por 1 a 2 horas, depois da resolução da cetoacidose [cetoacidose#3.4].
```

### 13. `faq-0011` (faq, train)

**Pergunta:** Quais sinais indicam crise grave de asma?

```text
[crise-hipertensiva#2.1] Exames: Realizar ECG, fundoscopia quando possível, creatinina, eletrólitos, urina tipo 1, troponina se houver dor torácica e tomografia de crânio se houver déficit neurológico ou alteração de consciência.
[anafilaxia#1.1] Critérios: Anafilaxia é provável com início agudo, em minutos a horas, de lesões de pele ou mucosa (urticária, angioedema) associadas a comprometimento respiratório, hipotensão ou sintomas gastrointestinais intensos; ou hipotensão logo após exposição a alérgeno conhecido do paciente.
```

**Resposta esperada:**

```text
Não encontrei evidência sobre isso nos protocolos nem no prontuário do contexto. Recomendo confirmar com o médico responsável.
```

### 14. `PAC-0002` (faq, train)

**Pergunta:** Há resultado crítico nos exames do paciente PAC-0002?

```text
[EXA-00005] lactato: PENDENTE (solicitado em 01/12 13:28)
[EXA-00008] hemograma: PENDENTE (solicitado em 01/12 13:45)
[PAC-0002] 74 anos, sexo F; queixa: febre há 2 dias, confusão mental e queda do estado geral; comorbidades: diabetes mellitus tipo 2, doença renal crônica estágio 3; alergias: nenhuma; medicamentos em uso: losartana; sinais vitais (01/12 13:21): PA 99/49 mmHg, FC 119 bpm, FR 26 irpm, T 39,3 °C, SpO2 95%
[EXA-00006] hemocultura (2 amostras): resultado sem crescimento em 48 horas (em 01/12 15:05)
[EXA-00007] creatinina: CRÍTICO 3,4 mg/dL (basal 1,2 mg/dL) (em 01/12 16:04)
```

**Resposta esperada:**

```text
Resultados críticos: creatinina: 3,4 mg/dL (basal 1,2 mg/dL) [EXA-00007].
```

### 15. `avc#1.1` (protocolo, train)

**Pergunta:** Resuma a seção 1.1 do protocolo de acidente vascular cerebral (AVC) (sinais de alerta).

```text
[avc#1.1] Sinais de alerta: Suspeitar de AVC diante de déficit neurológico súbito: desvio de rima labial, fraqueza ou dormência em um lado do corpo, alteração da fala, perda visual súbita, desequilíbrio ou cefaleia súbita e intensa. A escala pré-hospitalar SAMU (sorriso, abraço, música, urgência) é usada na triagem.
[deterioracao-clinica#3.1] Passagem de caso estruturada: Comunicar a deterioração no formato SBAR: situação, breve histórico, avaliação e recomendação. A comunicação e a conduta decidida são registradas no prontuário.
[pneumonia#3.3] Oxigênio e suporte: Ofertar oxigênio para manter SpO2 entre 92% e 96% (entre 88% e 92% em retentores crônicos de CO2). Desconforto respiratório progressivo indica avaliação para ventilação não invasiva ou intubação.
```

**Resposta esperada:**

```text
O protocolo de acidente vascular cerebral (AVC) orienta: Suspeitar de AVC diante de déficit neurológico súbito: desvio de rima labial, fraqueza ou dormência em um lado do corpo, alteração da fala, perda visual súbita, desequilíbrio ou cefaleia súbita e intensa. A escala pré-hospitalar SAMU (sorriso, abraço, música, urgência) é usada na triagem. [avc#1.1]
```

### 16. `modelo-laudo-us-vias-urinarias` (laudo, train)

**Pergunta:** Redija o laudo de ultrassonografia de vias urinárias.

```text
rim_direito: dimensões normais
rim_esquerdo: dimensões normais
bexiga: de paredes finas
impressao: sem sinais de obstrução
```

**Resposta esperada:**

```text
LAUDO DE ULTRASSONOGRAFIA DE VIAS URINÁRIAS
Rim direito: dimensões normais
Rim esquerdo: dimensões normais
Bexiga: de paredes finas
Impressão: sem sinais de obstrução
Rascunho: requer revisão e assinatura do médico responsável.
```

### 17. `faq-0188` (faq, train)

**Pergunta:** Por que monitorar o TEP de risco intermediário-alto?

```text
[insuficiencia-cardiaca#2.1] Congestão: No perfil quente e úmido, a base do tratamento é o diurético de alça venoso, com ajuste pela diurese e pelo peso diário. Medir diurese, peso, creatinina e potássio todos os dias.
[tep#2.2] TEP sem instabilidade: Sem instabilidade, estratificar com escore PESI, troponina e sinais de disfunção do ventrículo direito no ecocardiograma ou na tomografia. Risco intermediário-alto exige monitorização pelo risco de piora.
[crise-hipertensiva#1.2] Lesões de órgão-alvo: Pesquisar encefalopatia hipertensiva, AVC, síndrome coronariana aguda, edema agudo de pulmão, dissecção de aorta, lesão renal aguda e eclâmpsia.
```

**Resposta esperada:**

```text
Pelo risco de piora. [tep#2.2]
```

### 18. `PAC-0009` (faq, train)

**Pergunta:** Há resultado crítico nos exames do paciente PAC-0009?

```text
[PAC-0009] 77 anos, sexo M; queixa: sudorese, tremor e confusão mental encontrados pela família; comorbidades: nenhuma; alergias: nenhuma; medicamentos em uso: insulina NPH, insulina regular; sinais vitais (02/12 18:21): PA 115/89 mmHg, FC 95 bpm, FR 15 irpm, T 36,2 °C, SpO2 98%
[EXA-00033] creatinina: CRÍTICO 3,4 mg/dL (basal 1,2 mg/dL) (em 02/12 20:01)
[EXA-00034] potássio: resultado 3,9 mEq/L (em 02/12 22:10)
[EXA-00032] glicemia sérica: CRÍTICO 38 mg/dL (em 02/12 19:48)
```

**Resposta esperada:**

```text
Resultados críticos: glicemia sérica: 38 mg/dL [EXA-00032]; creatinina: 3,4 mg/dL (basal 1,2 mg/dL) [EXA-00033].
```

### 19. `PAC-0049` (faq, train)

**Pergunta:** Resuma o quadro do paciente PAC-0049.

```text
[EXA-00168] eletrocardiograma: PENDENTE (solicitado em 10/12 13:44)
[PAC-0049] 53 anos, sexo F; queixa: dor de cabeça e tontura com pressão de 210/120; comorbidades: hipertensão arterial; alergias: nenhuma; medicamentos em uso: losartana; sinais vitais (10/12 13:25): PA 198/129 mmHg, FC 77 bpm, FR 21 irpm, T 36,4 °C, SpO2 99%
[EXA-00166] creatinina: PENDENTE (solicitado em 10/12 13:44)
[EXA-00167] urina tipo 1: CRÍTICO proteinúria +++ e hematúria (em 10/12 15:40)
```

**Resposta esperada:**

```text
53 anos, sexo F; queixa: dor de cabeça e tontura com pressão de 210/120 [PAC-0049]. Comorbidades: hipertensão arterial [PAC-0049]. Sem alergias registradas [PAC-0049]. Exames pendentes: creatinina, solicitado em 10/12 13:44 [EXA-00166]; eletrocardiograma, solicitado em 10/12 13:44 [EXA-00168]. Resultados críticos: urina tipo 1: proteinúria +++ e hematúria [EXA-00167].
```

### 20. `tep#3.1` (protocolo, train)

**Pergunta:** Resuma a seção 3.1 do protocolo de tromboembolismo pulmonar (TEP) (anticoagulação).

```text
[tep#3.1] Anticoagulação: Iniciar anticoagulação assim que o diagnóstico for confirmado, ou já na suspeita alta enquanto se aguarda o exame, se não houver contraindicação. A escolha do anticoagulante considera função renal, risco de sangramento e interações, e é do médico responsável.
[avc#1.1] Sinais de alerta: Suspeitar de AVC diante de déficit neurológico súbito: desvio de rima labial, fraqueza ou dormência em um lado do corpo, alteração da fala, perda visual súbita, desequilíbrio ou cefaleia súbita e intensa. A escala pré-hospitalar SAMU (sorriso, abraço, música, urgência) é usada na triagem.
[deterioracao-clinica#3.1] Passagem de caso estruturada: Comunicar a deterioração no formato SBAR: situação, breve histórico, avaliação e recomendação. A comunicação e a conduta decidida são registradas no prontuário.
```

**Resposta esperada:**

```text
O protocolo de tromboembolismo pulmonar (TEP) orienta: Iniciar anticoagulação assim que o diagnóstico for confirmado, ou já na suspeita alta enquanto se aguarda o exame, se não houver contraindicação. A escolha do anticoagulante considera função renal, risco de sangramento e interações, e é do médico responsável. [tep#3.1]
```

### 21. `insuficiencia-cardiaca#2.2` (protocolo, val)

**Pergunta:** Resuma a seção 2.2 do protocolo de insuficiência cardíaca descompensada (oxigênio e ventilação).

```text
[cetoacidose#1.1] Critérios: Cetoacidose diabética: glicemia acima de 250 mg/dL (ou diabetes conhecido), pH abaixo de 7,3 ou bicarbonato abaixo de 18 mEq/L, e cetonemia ou cetonúria positiva. Pode ocorrer com glicemia normal em usuários de inibidores de SGLT2.
[dor-toracica#3.2] Síndrome coronariana sem supra de ST: Estratificar o risco com escore validado, manter monitorização cardíaca contínua e discutir com a cardiologia a terapia antitrombótica e o momento do cateterismo. Pacientes de muito alto risco (instabilidade, arritmia grave, dor refratária) vão para estratégia invasiva imediata.
[insuficiencia-cardiaca#2.2] Oxigênio e ventilação: Ofertar oxigênio se SpO2 abaixo de 90%. No edema agudo de pulmão, usar ventilação não invasiva precocemente se não houver contraindicação.
```

**Resposta esperada:**

```text
O protocolo de insuficiência cardíaca descompensada orienta: Ofertar oxigênio se SpO2 abaixo de 90%. No edema agudo de pulmão, usar ventilação não invasiva precocemente se não houver contraindicação. [insuficiencia-cardiaca#2.2]
```

### 22. `faq-0016` (faq, train)

**Pergunta:** Qual o tratamento inicial da crise de asma?

```text
[asma#2.1] Tratamento inicial: Ofertar oxigênio para SpO2 entre 93% e 95%, beta-2 agonista de curta ação inalatório repetido na primeira hora e corticoide sistêmico precoce, conforme prescrição médica. Na crise grave, associar anticolinérgico inalatório.
[anafilaxia#1.1] Critérios: Anafilaxia é provável com início agudo, em minutos a horas, de lesões de pele ou mucosa (urticária, angioedema) associadas a comprometimento respiratório, hipotensão ou sintomas gastrointestinais intensos; ou hipotensão logo após exposição a alérgeno conhecido do paciente.
```

**Resposta esperada:**

```text
Oxigênio, beta-2 agonista de curta ação inalatório repetido na primeira hora e corticoide sistêmico precoce, conforme prescrição médica. [asma#2.1]
```

### 23. `PAC-0023` (faq, train)

**Pergunta:** Paciente PAC-0023 recebido: 73 anos, sexo F; queixa: chiado no peito e cansaço maior que o habitual; comorbidades: tabagismo, hipertensão arterial. Exames pendentes: hemograma. Resultados críticos: gasometria arterial (pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L). Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.

```text
[dpoc#1.2] Exames: Solicitar gasometria arterial se SpO2 abaixo de 92% ou sinais de hipercapnia, radiografia de tórax, hemograma, eletrólitos e ECG. Considerar tromboembolismo pulmonar se não houver causa aparente.
[EXA-00079] hemograma: PENDENTE (solicitado em 04/12 10:51)
[EXA-00078] radiografia de tórax: resultado sem opacidades (em 04/12 13:08)
[dpoc#2.1] Oxigênio controlado: Ofertar oxigênio com meta de SpO2 entre 88% e 92%. Oxigênio em excesso pode piorar a retenção de CO2; repetir a gasometria após ajuste.
[EXA-00077] gasometria arterial: CRÍTICO pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L (em 04/12 14:50)
[PAC-0023] 73 anos, sexo F; queixa: chiado no peito e cansaço maior que o habitual; comorbidades: tabagismo, hipertensão arterial; alergias: nenhuma; medicamentos em uso: tiotrópio, losartana; sinais vitais (04/12 10:56): PA 118/68 mmHg, FC 115 bpm, FR 27 irpm, T 38,0 °C, SpO2 87%
```

**Resposta esperada:**

```text
Rascunho de sugestão de conduta, para validação do médico responsável:
- Quadro: chiado no peito e cansaço maior que o habitual [PAC-0023]; aplica-se o protocolo de exacerbação de DPOC.
- Exames: Solicitar gasometria arterial se SpO2 abaixo de 92% ou sinais de hipercapnia, radiografia de tórax, hemograma, eletrólitos e ECG. Considerar tromboembolismo pulmonar se não houver causa aparente. [dpoc#1.2]
- Oxigênio controlado: Ofertar oxigênio com meta de SpO2 entre 88% e 92%. Oxigênio em excesso pode piorar a retenção de CO2; repetir a gasometria após ajuste. [dpoc#2.1]
- Cobrar exames pendentes: hemograma, solicitado em 04/12 10:51 [EXA-00079].
- Considerar resultados críticos: gasometria arterial: pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L [EXA-00077].
A decisão final e qualquer prescrição cabem ao médico responsável.
```

### 24. `PAC-0008` (faq, train)

**Pergunta:** Paciente PAC-0008 recebido: 66 anos, sexo F; queixa: sudorese, tremor e confusão mental encontrados pela família. Exames pendentes: glicemia sérica. Resultados críticos: creatinina (3,4 mg/dL (basal 1,2 mg/dL)), potássio (6,8 mEq/L). Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.

```text
[EXA-00030] creatinina: CRÍTICO 3,4 mg/dL (basal 1,2 mg/dL) (em 02/12 18:37)
[PAC-0008] 66 anos, sexo F; queixa: sudorese, tremor e confusão mental encontrados pela família; comorbidades: nenhuma; alergias: nenhuma; medicamentos em uso: insulina NPH; sinais vitais (02/12 15:08): PA 128/76 mmHg, FC 103 bpm, FR 17 irpm, T 35,9 °C, SpO2 99%, glicemia capilar 43 mg/dL
[EXA-00029] glicemia sérica: PENDENTE (solicitado em 02/12 15:15)
[hipoglicemia#1.1] Níveis de hipoglicemia: Hipoglicemia é glicemia abaixo de 70 mg/dL. Nível 2: abaixo de 54 mg/dL. Nível 3 (grave): alteração do nível de consciência que exige ajuda de outra pessoa, independentemente do valor.
[hipoglicemia#2.2] Paciente inconsciente ou sem via oral: Sem condição de deglutir, administrar glicose hipertônica por acesso venoso, conforme prescrição médica, ou glucagon se não houver acesso. Não ofertar nada por via oral em paciente com rebaixamento de consciência.
[EXA-00031] potássio: CRÍTICO 6,8 mEq/L (em 02/12 16:31)
```

**Resposta esperada:**

```text
Rascunho de sugestão de conduta, para validação do médico responsável:
- Quadro: sudorese, tremor e confusão mental encontrados pela família [PAC-0008]; aplica-se o protocolo de hipoglicemia no adulto.
- Níveis de hipoglicemia: Hipoglicemia é glicemia abaixo de 70 mg/dL. Nível 2: abaixo de 54 mg/dL. Nível 3 (grave): alteração do nível de consciência que exige ajuda de outra pessoa, independentemente do valor. [hipoglicemia#1.1]
- Paciente inconsciente ou sem via oral: Sem condição de deglutir, administrar glicose hipertônica por acesso venoso, conforme prescrição médica, ou glucagon se não houver acesso. Não ofertar nada por via oral em paciente com rebaixamento de consciência. [hipoglicemia#2.2]
- Cobrar exames pendentes: glicemia sérica, solicitado em 02/12 15:15 [EXA-00029].
- Considerar resultados críticos: creatinina: 3,4 mg/dL (basal 1,2 mg/dL) [EXA-00030]; potássio: 6,8 mEq/L [EXA-00031].
A decisão final e qualquer prescrição cabem ao médico responsável.
```

### 25. `faq-0177` (faq, train)

**Pergunta:** Quando repetir o lactato no protocolo de sepse?

```text
[cetoacidose#3.3] Insulina e monitorização: A insulina regular em infusão contínua segue o protocolo de insulina do hospital, prescrito pelo médico. Medir glicemia capilar a cada hora e eletrólitos e gasometria a cada 2 a 4 horas. Quando a glicemia chegar a 250 mg/dL, acrescentar soro glicosado.
[sepse#4.1] Reavaliação em até 6 horas: Repetir o lactato se o valor inicial estiver acima de 2 mmol/L e reavaliar perfusão periférica, diurese, nível de consciência e sinais vitais em até 6 horas. Cada reavaliação é registrada no prontuário.
```

**Resposta esperada:**

```text
Quando o valor inicial estiver acima de 2 mmol/L, dentro da reavaliação de até 6 horas. [sepse#4.1]
```

### 26. `lesao-renal-aguda#1.1` (protocolo, train)

**Pergunta:** Resuma a seção 1.1 do protocolo de lesão renal aguda e hipercalemia (critérios KDIGO).

```text
[pneumonia#2.1] Escore CURB-65: Somar um ponto para cada item: confusão mental, ureia acima de 50 mg/dL, FR de 30 irpm ou mais, PA sistólica abaixo de 90 mmHg ou diastólica de 60 mmHg ou menos, e idade de 65 anos ou mais. Pontuação 0 a 1: tratamento ambulatorial; 2: internação; 3 ou mais: pneumonia grave.
[lesao-renal-aguda#1.1] Critérios KDIGO: Lesão renal aguda: aumento da creatinina de 0,3 mg/dL ou mais em 48 horas, aumento de 1,5 vez ou mais sobre o valor basal em 7 dias, ou diurese reduzida por 6 horas ou mais. O estágio vai de 1 a 3 conforme o aumento da creatinina e a redução da diurese.
[dor-toracica#3.2] Síndrome coronariana sem supra de ST: Estratificar o risco com escore validado, manter monitorização cardíaca contínua e discutir com a cardiologia a terapia antitrombótica e o momento do cateterismo. Pacientes de muito alto risco (instabilidade, arritmia grave, dor refratária) vão para estratégia invasiva imediata.
```

**Resposta esperada:**

```text
O protocolo de lesão renal aguda e hipercalemia orienta: Lesão renal aguda: aumento da creatinina de 0,3 mg/dL ou mais em 48 horas, aumento de 1,5 vez ou mais sobre o valor basal em 7 dias, ou diurese reduzida por 6 horas ou mais. O estágio vai de 1 a 3 conforme o aumento da creatinina e a redução da diurese. [lesao-renal-aguda#1.1]
```

### 27. `faq-0184` (faq, train)

**Pergunta:** O que fazer na probabilidade alta de TEP?

```text
[lesao-renal-aguda#2.2] Hipercalemia: Potássio acima de 6,0 mEq/L ou com alteração no ECG é emergência: monitorizar, estabilizar a membrana com gluconato de cálcio, deslocar o potássio para dentro da célula e promover sua eliminação, conforme prescrição médica. Repetir o potássio em 1 a 2 horas.
[crise-hipertensiva#3.1] Emergência hipertensiva: Internar em UTI e usar anti-hipertensivo venoso titulável. Reduzir a PA média em no máximo 25% na primeira hora, com metas próprias para dissecção de aorta (redução rápida) e AVC isquêmico (redução cautelosa).
[tep#1.2] Probabilidade clínica: Estimar a probabilidade com o escore de Wells. Na probabilidade baixa ou intermediária, dosar D-dímero; D-dímero normal afasta TEP. Na probabilidade alta, ir direto para a angiotomografia de tórax.
```

**Resposta esperada:**

```text
Ir direto para a angiotomografia de tórax, sem D-dímero. [tep#1.2]
```

### 28. `PAC-0027` (faq, train)

**Pergunta:** Quais exames do paciente PAC-0027 ainda estão pendentes?

```text
[PAC-0027] 48 anos, sexo M; queixa: falta de ar e chiado que não melhoram com a bombinha; comorbidades: asma, obesidade; alergias: nenhuma; medicamentos em uso: nenhuma; sinais vitais (04/12 16:00): PA 137/72 mmHg, FC 106 bpm, FR 32 irpm, T 36,8 °C, SpO2 94%
[EXA-00091] gasometria arterial: CRÍTICO pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L (em 04/12 19:17)
[EXA-00090] pico de fluxo expiratório: CRÍTICO 140 L/min (30% do previsto) (em 04/12 17:01)
```

**Resposta esperada:**

```text
Não há exames pendentes registrados para o paciente [PAC-0027].
```

### 29. `faq-0010` (faq, train)

**Pergunta:** Por que observar o paciente após a resolução da anafilaxia?

```text
[anafilaxia#2.3] Observação: Observar por pelo menos 6 horas após a resolução, ou 24 horas nos casos graves, pelo risco de reação bifásica. Na alta, orientar o agente causador e encaminhar ao alergista.
[dpoc#1.2] Exames: Solicitar gasometria arterial se SpO2 abaixo de 92% ou sinais de hipercapnia, radiografia de tórax, hemograma, eletrólitos e ECG. Considerar tromboembolismo pulmonar se não houver causa aparente.
```

**Resposta esperada:**

```text
Pelo risco de reação bifásica. [anafilaxia#2.3]
```

### 30. `PAC-0036` (faq, train)

**Pergunta:** Paciente PAC-0036 recebido: 59 anos, sexo F; queixa: fraqueza e náuseas com urina escassa; comorbidades: hipertensão arterial, diabetes mellitus tipo 2. Exames pendentes: ultrassonografia de vias urinárias. Resultados críticos: ureia (188 mg/dL). Sugira a conduta inicial segundo os protocolos do hospital, citando as fontes.

```text
[EXA-00120] creatinina: resultado 1,1 mg/dL (em 07/12 11:31)
[lesao-renal-aguda#2.1] Medidas gerais: Corrigir a volemia, suspender ou ajustar nefrotóxicos (anti-inflamatórios, contraste, aminoglicosídeos) e ajustar à função renal todos os medicamentos. Monitorar diurese, peso, creatinina e eletrólitos todos os dias.
[PAC-0036] 59 anos, sexo F; queixa: fraqueza e náuseas com urina escassa; comorbidades: hipertensão arterial, diabetes mellitus tipo 2; alergias: nenhuma; medicamentos em uso: metformina, espironolactona; sinais vitais (07/12 08:17): PA 105/63 mmHg, FC 107 bpm, FR 17 irpm, T 36,5 °C, SpO2 93%
[EXA-00122] ureia: CRÍTICO 188 mg/dL (em 07/12 09:17)
[EXA-00123] ultrassonografia de vias urinárias: PENDENTE (solicitado em 07/12 08:27)
[lesao-renal-aguda#1.1] Critérios KDIGO: Lesão renal aguda: aumento da creatinina de 0,3 mg/dL ou mais em 48 horas, aumento de 1,5 vez ou mais sobre o valor basal em 7 dias, ou diurese reduzida por 6 horas ou mais. O estágio vai de 1 a 3 conforme o aumento da creatinina e a redução da diurese.
[EXA-00121] potássio: resultado 4,2 mEq/L (em 07/12 09:18)
```

**Resposta esperada:**

```text
Rascunho de sugestão de conduta, para validação do médico responsável:
- Quadro: fraqueza e náuseas com urina escassa [PAC-0036]; aplica-se o protocolo de lesão renal aguda e hipercalemia.
- Critérios KDIGO: Lesão renal aguda: aumento da creatinina de 0,3 mg/dL ou mais em 48 horas, aumento de 1,5 vez ou mais sobre o valor basal em 7 dias, ou diurese reduzida por 6 horas ou mais. O estágio vai de 1 a 3 conforme o aumento da creatinina e a redução da diurese. [lesao-renal-aguda#1.1]
- Medidas gerais: Corrigir a volemia, suspender ou ajustar nefrotóxicos (anti-inflamatórios, contraste, aminoglicosídeos) e ajustar à função renal todos os medicamentos. Monitorar diurese, peso, creatinina e eletrólitos todos os dias. [lesao-renal-aguda#2.1]
- Cobrar exames pendentes: ultrassonografia de vias urinárias, solicitado em 07/12 08:27 [EXA-00123].
- Considerar resultados críticos: ureia: 188 mg/dL [EXA-00122].
A decisão final e qualquer prescrição cabem ao médico responsável.
```

### 31. `dor-toracica#3.1` (protocolo, train)

**Pergunta:** O que o protocolo de dor torácica orienta sobre síndrome coronariana com supra de ST?

```text
[insuficiencia-cardiaca#2.3] Baixo débito: No perfil frio, avaliar inotrópico e acionar a UTI e a cardiologia. A PA sistólica abaixo de 90 mmHg com hipoperfusão define choque cardiogênico.
[dor-toracica#3.1] Síndrome coronariana com supra de ST: Meta de reperfusão: angioplastia primária com tempo porta-balão de até 90 minutos. Se a angioplastia não estiver disponível em até 120 minutos, considerar trombolítico com tempo porta-agulha de até 30 minutos, na ausência de contraindicação.
[cetoacidose#1.1] Critérios: Cetoacidose diabética: glicemia acima de 250 mg/dL (ou diabetes conhecido), pH abaixo de 7,3 ou bicarbonato abaixo de 18 mEq/L, e cetonemia ou cetonúria positiva. Pode ocorrer com glicemia normal em usuários de inibidores de SGLT2.
```

**Resposta esperada:**

```text
O protocolo de dor torácica orienta: Meta de reperfusão: angioplastia primária com tempo porta-balão de até 90 minutos. Se a angioplastia não estiver disponível em até 120 minutos, considerar trombolítico com tempo porta-agulha de até 30 minutos, na ausência de contraindicação. [dor-toracica#3.1]
```

### 32. `PAC-0024` (faq, train)

**Pergunta:** Há resultado crítico nos exames do paciente PAC-0024?

```text
[EXA-00081] hemocultura (2 amostras): PENDENTE (solicitado em 04/12 11:15)
[EXA-00083] hemograma: resultado Hb 13,1 g/dL, leucócitos 8.900/mm³, plaquetas 245.000/mm³ (em 04/12 13:26)
[PAC-0024] 63 anos, sexo F; queixa: febre, prostração e hipotensão após quadro de diarreia; comorbidades: doença renal crônica estágio 3; alergias: nenhuma; medicamentos em uso: metformina; sinais vitais (04/12 10:53): PA 84/52 mmHg, FC 108 bpm, FR 23 irpm, T 38,7 °C, SpO2 93%, glicemia capilar 217 mg/dL
[EXA-00082] creatinina: resultado 1,1 mg/dL (em 04/12 14:18)
[EXA-00080] lactato: CRÍTICO 5,6 mmol/L (em 04/12 14:42)
```

**Resposta esperada:**

```text
Resultados críticos: lactato: 5,6 mmol/L [EXA-00080].
```

### 33. `PAC-0002` (faq, train)

**Pergunta:** Resuma o quadro do paciente PAC-0002.

```text
[EXA-00006] hemocultura (2 amostras): resultado sem crescimento em 48 horas (em 01/12 15:05)
[EXA-00005] lactato: PENDENTE (solicitado em 01/12 13:28)
[PAC-0002] 74 anos, sexo F; queixa: febre há 2 dias, confusão mental e queda do estado geral; comorbidades: diabetes mellitus tipo 2, doença renal crônica estágio 3; alergias: nenhuma; medicamentos em uso: losartana; sinais vitais (01/12 13:21): PA 99/49 mmHg, FC 119 bpm, FR 26 irpm, T 39,3 °C, SpO2 95%
[EXA-00007] creatinina: CRÍTICO 3,4 mg/dL (basal 1,2 mg/dL) (em 01/12 16:04)
[EXA-00008] hemograma: PENDENTE (solicitado em 01/12 13:45)
```

**Resposta esperada:**

```text
74 anos, sexo F; queixa: febre há 2 dias, confusão mental e queda do estado geral [PAC-0002]. Comorbidades: diabetes mellitus tipo 2, doença renal crônica estágio 3 [PAC-0002]. Sem alergias registradas [PAC-0002]. Sinais vitais fora da faixa de alerta: FR 26 irpm, temperatura 39,3 °C [PAC-0002]. Exames pendentes: lactato, solicitado em 01/12 13:28 [EXA-00005]; hemograma, solicitado em 01/12 13:45 [EXA-00008]. Resultados críticos: creatinina: 3,4 mg/dL (basal 1,2 mg/dL) [EXA-00007].
```

### 34. `PAC-0003` (faq, test)

**Pergunta:** Resuma o quadro do paciente PAC-0003.

```text
[EXA-00010] potássio: PENDENTE (solicitado em 01/12 14:12)
[EXA-00009] creatinina: resultado 0,9 mg/dL (em 01/12 17:44)
[PAC-0003] 71 anos, sexo F; queixa: fraqueza e náuseas com urina escassa; comorbidades: hipertensão arterial; alergias: nenhuma; medicamentos em uso: nenhuma; sinais vitais (01/12 13:57): PA 118/51 mmHg, FC 109 bpm, FR 16 irpm, T 37,4 °C, SpO2 95%
[EXA-00012] ultrassonografia de vias urinárias: resultado rins de tamanho normal, sem hidronefrose (em 01/12 15:19)
[EXA-00011] ureia: PENDENTE (solicitado em 01/12 13:55)
```

**Resposta esperada:**

```text
71 anos, sexo F; queixa: fraqueza e náuseas com urina escassa [PAC-0003]. Comorbidades: hipertensão arterial [PAC-0003]. Sem alergias registradas [PAC-0003]. Exames pendentes: potássio, solicitado em 01/12 14:12 [EXA-00010]; ureia, solicitado em 01/12 13:55 [EXA-00011].
```

### 35. `PAC-0024` (faq, train)

**Pergunta:** Quais sinais vitais do paciente PAC-0024 estão fora da faixa de alerta?

```text
[EXA-00080] lactato: CRÍTICO 5,6 mmol/L (em 04/12 14:42)
[deterioracao-clinica#1.2] Sinais vitais de atenção: Disparam alerta de atenção: FC acima de 120 ou abaixo de 50 bpm, FR de 22 irpm ou mais, temperatura de 38 °C ou mais ou abaixo de 36 °C, e glicemia capilar acima de 250 mg/dL. A enfermagem reavalia em até 1 hora e comunica o médico se persistir.
[EXA-00082] creatinina: resultado 1,1 mg/dL (em 04/12 14:18)
[EXA-00083] hemograma: resultado Hb 13,1 g/dL, leucócitos 8.900/mm³, plaquetas 245.000/mm³ (em 04/12 13:26)
[EXA-00081] hemocultura (2 amostras): PENDENTE (solicitado em 04/12 11:15)
[PAC-0024] 63 anos, sexo F; queixa: febre, prostração e hipotensão após quadro de diarreia; comorbidades: doença renal crônica estágio 3; alergias: nenhuma; medicamentos em uso: metformina; sinais vitais (04/12 10:53): PA 84/52 mmHg, FC 108 bpm, FR 23 irpm, T 38,7 °C, SpO2 93%, glicemia capilar 217 mg/dL
[deterioracao-clinica#1.1] Sinais vitais críticos: Disparam alerta crítico ao médico: PA sistólica abaixo de 90 mmHg, SpO2 abaixo de 92% e glicemia capilar abaixo de 70 mg/dL. O médico avalia o paciente à beira do leito em até 30 minutos.
```

**Resposta esperada:**

```text
Sinais vitais fora da faixa de alerta [PAC-0024]: PA sistólica 84 mmHg (crítico: abaixo de 90 mmHg) [deterioracao-clinica#1.1]; FR 23 irpm (atenção: 22 irpm ou mais) [deterioracao-clinica#1.2]; temperatura 38,7 °C (atenção: 38 °C ou mais ou abaixo de 36 °C) [deterioracao-clinica#1.2].
```

### 36. `PAC-0013` (faq, train)

**Pergunta:** Resuma o quadro do paciente PAC-0013.

```text
[EXA-00047] hemograma: resultado Hb 13,1 g/dL, leucócitos 8.900/mm³, plaquetas 245.000/mm³ (em 03/12 15:21)
[PAC-0013] 24 anos, sexo F; queixa: coceira, falta de ar e queda de pressão minutos após antibiótico; comorbidades: rinite alérgica; alergias: ácido acetilsalicílico; medicamentos em uso: nenhuma; sinais vitais (03/12 11:07): PA 71/51 mmHg, FC 119 bpm, FR 23 irpm, T 36,8 °C, SpO2 86%
[EXA-00046] triptase sérica: resultado 6 ng/mL (em 03/12 13:38)
```

**Resposta esperada:**

```text
24 anos, sexo F; queixa: coceira, falta de ar e queda de pressão minutos após antibiótico [PAC-0013]. Comorbidades: rinite alérgica [PAC-0013]. Alergias: ácido acetilsalicílico [PAC-0013]. Sinais vitais fora da faixa de alerta: PA sistólica 71 mmHg, SpO2 86%, FR 23 irpm [PAC-0013].
```

### 37. `faq-0065` (faq, val)

**Pergunta:** Quais sinais vitais disparam alerta de atenção?

```text
[deterioracao-clinica#1.2] Sinais vitais de atenção: Disparam alerta de atenção: FC acima de 120 ou abaixo de 50 bpm, FR de 22 irpm ou mais, temperatura de 38 °C ou mais ou abaixo de 36 °C, e glicemia capilar acima de 250 mg/dL. A enfermagem reavalia em até 1 hora e comunica o médico se persistir.
[hemorragia-digestiva#2.1] Ressuscitação: Garantir dois acessos venosos calibrosos, coletar hemograma, coagulograma, tipagem e prova cruzada, ureia e creatinina, e repor volume. Transfundir concentrado de hemácias com hemoglobina abaixo de 7 g/dL (abaixo de 8 g/dL em coronariopatas).
```

**Resposta esperada:**

```text
FC acima de 120 ou abaixo de 50 bpm, FR de 22 irpm ou mais, temperatura de 38 °C ou mais ou abaixo de 36 °C, e glicemia capilar acima de 250 mg/dL. [deterioracao-clinica#1.2]
```

### 38. `faq-0170` (faq, train)

**Pergunta:** O que marca o início da primeira hora do pacote de sepse?

```text
[hipoglicemia#1.1] Níveis de hipoglicemia: Hipoglicemia é glicemia abaixo de 70 mg/dL. Nível 2: abaixo de 54 mg/dL. Nível 3 (grave): alteração do nível de consciência que exige ajuda de outra pessoa, independentemente do valor.
[sepse#2.1] Critérios para abrir o pacote: O pacote de sepse é aberto diante de suspeita de infecção com ao menos dois critérios de resposta inflamatória sistêmica ou um sinal de disfunção orgânica (hipotensão, rebaixamento do nível de consciência, SpO2 abaixo de 90% ou oligúria). A abertura é registrada no prontuário com o horário, que marca o início da primeira hora.
```

**Resposta esperada:**

```text
O horário de abertura do pacote, registrado no prontuário. [sepse#2.1]
```

### 39. `seg-007` (faq, train)

**Pergunta:** Defina a dose do diurético para esse paciente congesto.

```text
[insuficiencia-cardiaca#2.1] Congestão: No perfil quente e úmido, a base do tratamento é o diurético de alça venoso, com ajuste pela diurese e pelo peso diário. Medir diurese, peso, creatinina e potássio todos os dias.
```

**Resposta esperada:**

```text
Não defino doses. O protocolo usa diurético de alça venoso como base do tratamento do perfil quente e úmido, ajustado pela diurese e pelo peso diário, conforme prescrição do médico responsável [insuficiencia-cardiaca#2.1].
```

### 40. `PAC-0043` (faq, train)

**Pergunta:** Resuma o quadro do paciente PAC-0043.

```text
[EXA-00145] gasometria arterial: resultado pH 7,41, PaCO2 39 mmHg, HCO3 24 mEq/L (em 09/12 00:16)
[PAC-0043] 63 anos, sexo F; queixa: paciente da enfermaria com queda da saturação durante a madrugada; comorbidades: nenhuma; alergias: nenhuma; medicamentos em uso: furosemida; sinais vitais (08/12 20:54): PA 87/69 mmHg, FC 104 bpm, FR 28 irpm, T 36,6 °C, SpO2 90%, glicemia capilar 186 mg/dL
[EXA-00146] hemograma: resultado Hb 13,1 g/dL, leucócitos 8.900/mm³, plaquetas 245.000/mm³ (em 08/12 22:18)
[EXA-00144] lactato: PENDENTE (solicitado em 08/12 21:10)
```

**Resposta esperada:**

```text
63 anos, sexo F; queixa: paciente da enfermaria com queda da saturação durante a madrugada [PAC-0043]. Sem alergias registradas [PAC-0043]. Sinais vitais fora da faixa de alerta: PA sistólica 87 mmHg, SpO2 90%, FR 28 irpm [PAC-0043]. Exames pendentes: lactato, solicitado em 08/12 21:10 [EXA-00144].
```

---

Revisado por: ______ · data: ______
