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

- [ ] Treino no dataset v1 curado da parte B, export GGUF e inferência no Ollama.
- [ ] A1 no teste interno: fontes, protocolo, sem prescrição e ROUGE-L; A2 no
      PubMedQA pqa-l: acurácia sim/não/talvez, mesmos exemplos para base e ajustado.
- [ ] Relatório mostra ganhos, perdas, denominadores, seeds e limitações.
- [ ] Integração real com a parte D marcada `llm_real`, fora do CI.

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
