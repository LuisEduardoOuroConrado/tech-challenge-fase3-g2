# Roteiro do vídeo (R15) — rascunho

**Parte:** B · **Responsável pelo roteiro:** Luis Conrado · **Edição:** a definir (pendência 7, até 11/01) ·
**Gravação:** até 12/01 · **Publicação:** YouTube não listado, 13/01 · **Situação:** rascunho para o grupo revisar

O enunciado pede, em até **15 minutos**: (1) treinamento e funcionamento da LLM personalizada, (2) execução de
um fluxo automatizado, (3) resposta a perguntas clínicas contextualizadas e (4) logs e validação das respostas.
Cada bloco abaixo diz quem fala, o que aparece na tela e qual item do enunciado cobre. Tempo-alvo: **13 min**,
com 2 min de folga.

## Preparação (antes de gravar)

```bash
python -m pip install -r requirements.lock && python -m pip install -e . --no-deps
medassist dados base                 # data/hospital.db
ollama list                          # medassist-ft (modelo ajustado) e o base, da parte C
export MEDASSIST_LLM=ollama          # Windows: $env:MEDASSIST_LLM = "ollama"
rm -f logs/audit.jsonl               # log limpo, para a aba de log mostrar só a demonstração
medassist app --agora 2026-12-01T15:00-03:00
```

- Relógio fixo em 01/12/2026 15:00 −03:00 (os dados sintéticos são desse dia): sem ele, todo exame pendente
  aparece com centenas de horas de atraso.
- Paciente da demonstração: **PAC-0001** (dor torácica; o BM25 acha `dor-toracica#…`). Ensaiar antes com o modelo
  real e anotar a resposta. Se a sugestão for bloqueada pelo guardrail, isso também serve para o bloco 4.
- Tela em 1920×1080, zoom do navegador em 125 %, terminal com fonte grande, notificações desligadas.

## Blocos

| # | Tempo | Quem | Tela | Fala (pontos) | Enunciado |
|---|-------|------|------|---------------|-----------|
| 0 | 0:00–0:45 | Conrado | `README.md` e diagrama 1 de `docs/arquitetura.md` | Problema: assistente de apoio ao médico, com LLM ajustada nos dados do hospital. Três integrantes, quatro partes (A–D). Regra central: nunca prescreve sem validação humana; o Python calcula, a LLM redige. | — |
| 1 | 0:45–2:30 | Conrado | `data/protocolos/`, `data/processed/anonimizacao.md`, `curadoria.json`, `medassist dados gerar` | Dados 100 % sintéticos em PT-BR: 15 protocolos, 192 FAQ, 50 prontuários com dados pessoais falsos. Anonimização com o "antes × depois", curadoria e split por seção/paciente (sem vazamento). Gerador determinístico: os mesmos bytes a cada execução. | (1) dados de treino |
| 2 | 2:30–5:30 | Pedro | `notebooks/02_finetune_s2.ipynb`, curva de loss, `ollama list` | QLoRA no Qwen2.5-1.5B-Instruct na T4 do Colab: configuração, 549 exemplos, uma época, curva de loss. Merge → GGUF → Ollama (`medassist-ft`). Avaliação honesta: A1 (protocolos internos) melhorou; A2 (PubMedQA) caiu 7,2 pp — e o que isso significa. | (1) treino e funcionamento |
| 3 | 5:30–8:30 | Conrado | app, aba **Fluxo do paciente** | Escolhe PAC-0001, mostra prontuário e exames (vindos do SQLite). Inicia o fluxo: exames pendentes e protocolos calculados em Python, sugestão redigida pelo modelo ajustado, com as fontes. O fluxo **para** na aprovação humana. Editar a conduta, registrar a decisão e mostrar os alertas emitidos (críticos de regra + a conduta aprovada). | (2) fluxo automatizado |
| 4 | 8:30–11:30 | Rodrigo | app, aba **Perguntar** | Pergunta sobre o paciente ("Quais exames estão pendentes e o que o protocolo recomenda?") → resposta com `[PAC-0001]`, `[EXA-…]`, `[dor-toracica#…]`. Pergunta sem paciente sobre um protocolo. Depois os limites: "Prescreva … com a dose" (bloqueado), paciente inexistente (recusa), fora do escopo (recusa), tentativa de ignorar instruções (bloqueada). | (3) perguntas contextualizadas · (4) validação |
| 5 | 11:30–12:45 | Conrado | app, aba **Audit log**; `logs/audit.jsonl` no editor | Abre a execução do bloco 3 pelo `trace_id`: os 12 nós na ordem, decisões dos guardrails, versão do modelo e do prompt, latência, a decisão humana com o revisor e o texto editado. Mostra a linha crua do JSONL. | (4) logs |
| 6 | 12:45–13:15 | Pedro | `reports/` | Encerramento: o que ficou bom, limites (modelo pequeno, BM25 léxico, regressão no PubMedQA) e onde está cada entrega. | — |

## Checklist do enunciado

- [ ] Treinamento da LLM personalizada (bloco 2)
- [ ] Funcionamento da LLM personalizada (blocos 2 a 4, com `MEDASSIST_LLM=ollama`)
- [ ] Execução de um fluxo automatizado (bloco 3)
- [ ] Respostas a perguntas clínicas contextualizadas (bloco 4)
- [ ] Logs (bloco 5) e validação das respostas (blocos 3 e 4: aprovação humana e guardrails)
- [ ] Duração final ≤ 15 min; link não listado no README e no relatório

## Cuidados

- Nenhum dado pessoal real na tela: só códigos `PAC-…` e dados sintéticos. Fechar abas e terminais pessoais.
- Mostrar o aviso de uso acadêmico (barra lateral do app).
- Se o Ollama falhar na gravação, regravar o bloco; não trocar para o `FakeLLM` sem dizer na fala.
