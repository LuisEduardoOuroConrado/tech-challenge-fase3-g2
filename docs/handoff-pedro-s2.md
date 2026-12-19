# Handoff S2 — Qwen v1.1 no Ollama e rodada A1/A2

Receita e aceite: [spec 02](../specs/02-finetuning-avaliacao.md#adendo-s2--rodada-1-18122026)
e [plano](plano-pedro-1812.md). A S1 usou fixture técnica, não dataset v1.
A S2 usa **v1.1**, PR #26, splits 549/70/71, hashes em
[`notebooks/dataset-s2.json`](../notebooks/dataset-s2.json).

## Treinar e transportar

Abra [`02_finetune_s2.ipynb`](../notebooks/02_finetune_s2.ipynb) no Colab T4.
Para repetir uma rodada, substitua `REF` pelo SHA do manifesto original.
A configuração fixa está em `qlora-s2.json`: 138 passos, lote efetivo 4,
rank 8, alpha 16, LR 2e-4, seed 42. O test não entra no treino/validação.
O notebook verifica hashes e produz um ZIP com adapter e evidências, sem checkpoints.
Baixe antes de encerrar a sessão. Extraia em `models/s2/treino/` (fora do Git).

Nenhuma chave OpenAI nem HF_TOKEN é necessária para o Qwen público.
Não usar o adapter S1 para a entrega do treino v1.1.

## Exportar e importar

Ambiente de exportação separado do app: Python 3.12, torch 2.9.1,
transformers 4.57.3, peft 0.18.0, sentencepiece e o conversor oficial llama.cpp.
Baixe os arquivos da base na revisão abaixo em `models/qwen-base/`; os hashes
esperados são os de `notebooks/modelo-s2.json`.

- Base: `Qwen/Qwen2.5-1.5B-Instruct`.
- Revisão HF: `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.
- Conversor: `ggml-org/llama.cpp`, revisão `e922afc6eaafefa3aafe1ef5a806643171b46841`.
- Quantização de ambos: **Q4_K_M**, a partir de GGUF F16.
- Merge do adapter: carregar base FP32 → `safe_merge=True` → salvar F16.
- Template: oficial Qwen2.5 (`notebooks/ollama-qwen2.5.tmpl`), explicitamente
  colocado no Modelfile. A detecção automática usou um template genérico no ensaio.

```sh
python notebooks/exportar_s2.py base
python notebooks/exportar_s2.py ajustado
ollama create medassist-base -f models/s2/exportacao/base/Modelfile
ollama create medassist-ft -f models/s2/exportacao/ajustado/Modelfile
```

O script não sobrescreve uma exportação existente. Use `--out` para outra rodada.
Preserve juntos o GGUF, o Modelfile e o manifesto. Cada integrante importa
localmente; não é necessário publicar pesos no Hub/registro Ollama.
A revisão do conversor e o binário quantizador devem ser iguais para os dois;
ambos são registrados no manifesto.

## Fluxo P0 com o modelo real

Instale o app com `pip install -e '.[dev,ollama]'` e inicie o servidor com a configuração registrada em `notebooks/ollama-s2.json`:

```sh
OLLAMA_MODELS="$PWD/models/ollama" OLLAMA_HOST=127.0.0.1:11434 \
  OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 ollama serve
```

O cache KV usa Q8_0 para ambos os modelos; isso é separado da quantização Q4_K_M
dos pesos. A configuração entra na assinatura da avaliação e deve ser preservada
na retomada. O Ollama é acessado somente em localhost. Sem serviço ou modelo, o comando deve
falhar: um resultado fake/skip não comprova este aceite.

```sh
MEDASSIST_LLM=ollama MEDASSIST_MODEL=medassist-ft python -m pytest -m llm_real -v
MEDASSIST_LLM=ollama MEDASSIST_MODEL=medassist-ft medassist fluxo PAC-0001
```

A CLI continua pedindo aprovação humana. O teste já existente rejeita o rascunho
na etapa de aprovação e confere que o evento `assistente.gerar` veio do Ollama;
isso comprova integração, não qualidade clínica.

## Avaliação pareada

Congele o código em commit e mantenha a árvore limpa antes de iniciar. Saídas
locais em `models/` não entram no Git. Base e ajustado devem ter digests distintos,
mesmo template e quantização; os blobs devem corresponder aos hashes do manifesto.

Baixe o JSON e a licença do repositório oficial
[`pubmedqa/pubmedqa`](https://github.com/pubmedqa/pubmedqa/tree/1cbae8e92f72f20c8d3747cbb3bf5bc53554d997)
para `data/external/pubmedqa/ori_pqal.json` e `LICENSE`.
O executor exige os 1.000 itens e o SHA-256 oficial registrado no plano.

```sh
python -m medassist.evaluation.rodada A1 \
  --dados data/processed/sft/test.jsonl \
  --exportacao models/s2/exportacao/manifesto.json --out models/s2/avaliacao/A1
python -m medassist.evaluation.rodada A2 \
  --dados data/external/pubmedqa/ori_pqal.json \
  --exportacao models/s2/exportacao/manifesto.json --out models/s2/avaliacao/A2
```

Para continuar uma interrupção use os mesmos argumentos com `--resume`, no mesmo
commit, ambiente e modelos. Receita diferente é recusada. O journal faz flush e
fsync por resposta; não reexecuta itens já gravados, inclusive falhas. Para
repetir uma rodada com falha, use outro `--out`; não apague a evidência original.

A1 usa contexto fixo, respostas brutas, limite 512; A2 usa pergunta e resumo em
inglês, limite 8, exatamente yes/no/maybe. Ambos usam seed 42, temperatura 0 e
janela 8192. Todos os prompts são medidos antes da inferência. Falhas e respostas
inválidas continuam no denominador; truncamentos são registrados. Não ajustar
hiperparâmetros usando estes testes. A rubrica é lexical/determinística e não
substitui revisão clínica. Receitas expõem o conflito do dataset com a regra de
prescrição da parte D; não desativar o guardrail para melhorar as notas.

Referências: [importação Ollama](https://docs.ollama.com/import),
[Modelfile](https://docs.ollama.com/modelfile),
[API chat](https://docs.ollama.com/api/chat),
[PubMedQA](https://github.com/pubmedqa/pubmedqa).

## Resultado de 18/12

Treino v1.1 e importação concluídos. Dois testes reais passaram. A1: ROUGE-L
0,3161 → 0,7432; recall de refs 16,9% → 86,4%. A2: 67,4% → 60,2%
(**−7,2 pontos percentuais**). Ambos geraram duas receitas bloqueáveis em A1.
O ajustado não é superior em todas as tarefas; o base continua disponível como
`medassist-base`, conforme o plano B do ADR 0001. A decisão de uso cabe ao grupo.

[Relatório e evidências](../reports/secoes/pedro-finetuning-s2.md). Para reproduzir
as figuras, instale `matplotlib==3.11.2` em um ambiente à parte e execute
`python notebooks/03_graficos_s2.py` na raiz do projeto.
