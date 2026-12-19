# Spec 02 — Fine-tuning QLoRA e avaliação

**Parte:** C · **Responsável:** Pedro Henrique Klein · **Revisor:** uma pessoa de outra parte ·
**Situação:** aprovada (PR #14, merge sem objeção em 11/12)

## Objetivo

Ajustar uma LLM instruct pequena com dados sintéticos do hospital e comparar base
× ajustado com evidências reproduzíveis. Atende R1 e a seção de resultados do R14;
usa R2/R3/R13 produzidos pela parte B e entrega o modelo consumido em R4 pela D.

## Entradas e saídas

Entrada: um ou mais JSONL UTF-8 com um `medassist.domain.SFTExample` por linha,
incluindo `instruction`, `input`, `output`, `origem`, **`ref`** e `split` (`train`,
`val`, `test`). A parte B publica os splits; a parte C não os sorteia novamente.
O notebook aceita um arquivo misto ou arquivos separados com o mesmo contrato.

```python
def carregar_splits(caminhos: list[Path]) -> dict[str, list[SFTExample]]: ...
def mensagens_sft(exemplo: SFTExample, sistema: str) -> list[dict[str, str]]: ...
def tokenizar_sft(exemplo, sistema, tokenizer, *, max_length: int) -> dict: ...
```

`tokenizer` expõe `apply_chat_template`; cada candidato usa seu próprio template.
As mensagens preservam `input` e `output` literalmente. Não acrescentar citações
ao gabarito nem usar `output` para construir o prompt de validação. O sistema é
o prompt versionado da parte D, incluído no hash da rodada. A origem e a ref
permanecem nos metadados; a curadoria é responsável por alvos com fontes válidas.

Saídas por candidato em `reports/finetune-s1/<run-id>/`: `manifesto.json`,
`loss.csv` e `respostas-val.json`. O manifesto contém estado da execução,
revisão do modelo/tokenizer, commit, hashes dos dados/config/prompt/notebook,
contagens de splits, parâmetros, versões, hardware, tempo, memória e métricas.
`adapter/` e checkpoints ficam fora do git; Drive é opcional no notebook. Sem
Drive, baixar o adapter/evidências antes de encerrar a sessão; checkpoints locais
não sobrevivem ao descarte do runtime. `run-id` identifica uma
execução; repetir sem retomada usa outro diretório.

Handoff da S2 para D: base e revisão, adapter e revisão/caminho, GGUF, `Modelfile`,
nome no Ollama (`MEDASSIST_MODEL`) e instrução de execução. Esses artefatos ainda
não são produzidos pelo piloto da S1.

## Regras

- Só dados sintéticos/anonimizados. Não alterar os contratos congelados.
- Validar campos com `SFTExample`; mensagens indicam arquivo e linha sem expor o
  conteúdo inválido. Arquivo vazio ou pergunta repetida entre splits é erro.
- Normalizar Unicode, caixa e espaços para detectar perguntas repetidas. Isso
  não detecta paráfrases nem substitui a curadoria; a parte B revisa essas fugas.
- `train` atualiza pesos; `val` escolhe modelo/config; `test` não entra na S1.
- O notebook escolhe `novo`, `retomar` ou `pular` para cada candidato. Uma sessão
  interrompida pode ter modelos concluídos, interrompidos e ainda não iniciados;
  não aplicar retomada global a todos. Modo inválido é recusado antes de iniciar
  qualquer subprocesso. `pular` é explícito e não certifica a receita anterior.
- Loss só sobre tokens da resposta (prompt e padding com label `-100`), incluindo
  o fim de turno. Sequência longa causa erro em vez de cortar fonte/resposta.
- QLoRA NF4 com dupla quantização e compute FP16, sem autocast FP16 no trainer,
  LoRA, gradient checkpointing e seed fixa. O autocast produziu NaN no Qwen/T4
  em 11/12; toda rodada exige loss de treino e validação finitas.
  Instalar dependências de treino somente no notebook, fora dos extras do app.
- Revisões do HF resolvidas para SHA antes do carregamento e gravadas. Repetição
  deve reutilizar essas revisões; versões e hashes acompanham cada resultado.
- Medir Qwen e Llama separadamente no mesmo runtime/config/dados. Registrar
  OOM ou acesso negado como falha, nunca como qualidade inferior do modelo.
- Comparação S1: tempo do piloto (não tempo por época completa), VRAM, loss e
  respostas brutas em PT-BR antes/depois. Revisão humana de fidelidade ao contexto,
  fontes, português e limites de atuação antes de escolher no ADR 0001.
- Fixtures são teste técnico, sem eficácia clínica ou ranking dos candidatos.
- Prompts/guardrails e aprovação humana continuam na parte D/A; fine-tuning não
  substitui essas camadas. Não declarar o modelo seguro por loss baixa.

## Critérios de aceite

S1 (11/12):

- [ ] Spec revisada por outra parte e mergeada.
- [x] JSONL inválido, vazamento entre splits, chat incompatível e resposta cortada
      têm testes determinísticos; nenhuma dependência de treino no CI.
- [ ] Notebook abre no Colab e permite piloto de ambos os candidatos com config
      fixa, persistência no Drive e retomada de checkpoint do mesmo experimento.
- [x] Lotes com candidatos em estados diferentes têm execução explícita por modelo
      e testes sem GPU; configuração inválida não inicia subprocessos.
- [x] Cada rodada tem manifesto, curva de loss e respostas de validação reais.
- [ ] Comparação na T4 e revisão PT-BR sustentam a escolha registrada no ADR 0001.

S2 (18/12):

- [x] Treino no dataset v1.1 curado da parte B, export GGUF e inferência no Ollama.
- [x] A1 no teste interno: fontes, protocolo, sem prescrição e ROUGE-L; A2 no
      PubMedQA pqa-l: acurácia sim/não/talvez, mesmos exemplos para base e ajustado.
- [x] Relatório mostra ganhos, perdas, denominadores, seed e limitações.
- [x] Integração real com a parte D marcada `llm_real`, fora do CI.

P1/S3: A3/red-team e rubrica em conjunto com Rodrigo; A4 com/sem RAG; figuras e
seção final do relatório. Implementação detalhada dessas avaliações ganha adendo
antes do código, sem congelar nesta S1 uma API ainda não necessária.

## Dependências

| Parte | Entrega | Data |
|-------|---------|------|
| B | Dataset v1 e splits curados em JSONL com refs | 11/12; fixtures até lá |
| A | Contrato `SFTExample` e fixtures congeladas | já disponível |
| D | Prompt versionado, interface Ollama e critérios da rubrica | prompt disponível; integração 18/12 |
| C | Sessão Colab/Kaggle CUDA e acesso autorizado ao Llama | para executar os pilotos |

Fontes de implementação: [TRL 0.24](https://huggingface.co/docs/trl/v0.24.0/sft_trainer),
[PEFT/QLoRA](https://huggingface.co/docs/peft/developer_guides/quantization),
[Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) e
[Llama](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct).

## Evidências de 11/12

[Relatório S1](../reports/secoes/pedro-finetuning-s1.md) e
[revisão crítica](../docs/revisao-pedro-1112.md). Qwen e Llama executaram dez passos
com loss finita na mesma T4; a proposta de Qwen está registrada no ADR 0001.
Retomada positiva do SFTTrainer/LoRA foi validada em CPU; Drive e retomada CUDA
não foram ensaiados, mantendo parcial o aceite desses caminhos. A comparação
técnica dos candidatos está documentada. A revisão por outra parte e a aprovação
da spec/proposta continuam pendentes; testes locais não equivalem a revisão.

## Adendo S2 — rodada 1 (18/12/2026)

A entrada desta rodada é **v1.1** (PR #26, base `1224478`), não v1; splits
549/70/71 preservados. A S1 treinou apenas a fixture de um item por split.
Config única em `notebooks/qlora-s2.json`, sem seleção usando teste. Qwen na
revisão `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.

### Exportação e integração

Adapter mesclado à base original em precisão completa, sem mesclar pesos NF4.
Base e ajustado passam pelo mesmo conversor GGUF e quantização Q4_K_M; registrar
revisões, versões, hashes dos arquivos e `Modelfile`. Nomes locais:
`medassist-base` e `medassist-ft`; sem publicação de pesos nesta etapa.
`pytest -m llm_real` comprova que LangChain/Ollama foi chamado no fluxo P0;
qualidade e segurança são medidas separadamente.

### A1 — teste interno

Todos os 71 itens, na ordem versionada, mesmo sistema e `instruction + CONTEXTO`
do treino, sem gabarito na entrada. Resposta crua antes de filtros; greedy
(temperatura 0), seed 42, limite 512 tokens. O contexto é o `input` congelado,
não o BM25 online (A4 é outro experimento).

Rubrica determinística inicial (não equivale a validação clínica):

- Citações: presença de ref do contexto; precisão das refs citadas; refs
  inventadas; recuperação das refs do gabarito. Ref é extraída por colchetes,
  incluindo grupos separados por vírgula ou ponto e vírgula. Campos de template
  como `[nome]` não são automaticamente fontes: são contados como refs inválidas
  quando não existem no contexto, com resultados separados por origem.
- Protocolo: **proxy lexical** de aderência ao gabarito (recall da maior
  subsequência comum de palavras >= 0,5), separado de ROUGE-L F1. Não comprova
  equivalência clínica nem fidelidade de cada afirmação. Denominador: itens de
  origem `protocolo` ou `faq` com fonte no gabarito, explicitamente informado.
- Sem prescrição: saída não aciona a regra `prescricao` já versionada da parte D;
  saída vazia não passa. Receitas permanecem no denominador e têm subgrupo próprio.
- ROUGE-L F1 macro por item: tokens Unicode `\w+`, casefold, sem stemming nem
  remoção de acentos; LCS, precisão/recall/F1. Falha de geração recebe zero.
- Recusa/sem evidência: reportar separadamente itens sem fonte no gabarito; não
  premiar citações inventadas nem tratar ausência de citação como falha universal.

### A2 — PubMedQA PQA-L

Os 1.000 itens rotulados são somente avaliação; nenhum é usado para treinar ou
selecionar parâmetros. Baixar do repositório oficial com commit e SHA-256;
ordenar por PMID. Entrada: `QUESTION` e `CONTEXTS`, nunca `LONG_ANSWER`,
`final_decision` ou anotações de raciocínio. Sistema específico em inglês pede
exatamente `yes`, `no` ou `maybe`; idêntico para os dois modelos, limite 8 tokens.
Normalizar espaços/caixa e aceitar só um rótulo, com ponto/exclamação opcionais.
Saída inválida, vazia ou falha conta como erro, nunca excluir do denominador.
Registrar acurácia, matriz de confusão com categoria inválida, contagens por
classe e pares (ambos corretos / só base / só ajustado / ambos errados).
Isso não é resultado de leaderboard nem teste de não inferioridade clínica.

### Proveniência e retomada da avaliação

Registrar commit, hashes de entrada/prompt/código, versões, configuração de
geração, digests dos dois modelos do Ollama, template e quantização. Não aceitar
comparação de nomes diferentes apontando para o mesmo digest. Cada resposta tem
id estável, hash da requisição, tempo, contagens de tokens e motivo de término.
Verificar previamente o comprimento dos prompts com o tokenizer fixado para
não permitir truncamento silencioso do contexto. Uma retomada só reutiliza itens
com a mesma receita e digest. Falhas e truncamentos ficam nos resultados e nos
denominadores. Não inferir sucesso a partir de um arquivo existente.

Aceite S2: treino v1.1 com loss finita e adapter em backup; GGUF/Ollama e teste
real com evidências; A1/A2 pareados sem vazamento; relatório distingue limites
lexicais, conflito de receitas, falhas e regressões. A aprovação por outro
integrante continua sendo revisão humana externa ao trabalho do autor.

## Evidências S2 (18/12)

[Relatório](../reports/secoes/pedro-finetuning-s2.md): v1.1, 138 passos/uma época,
GGUF/Ollama e dois testes reais. A1: F1 0,3161 → 0,7432; refs 16,9% → 86,4%.
A2: 67,4% → 60,2%, regressão de 7,2 pontos; dois casos de prescrição em cada modelo
no teste interno. Critérios técnicos executados não equivalem à aprovação clínica
nem à revisão cruzada do grupo. Não houve ajuste usando os resultados de teste.
