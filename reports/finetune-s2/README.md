# Evidências brutas da S2 — 18/12/2026

Treino Qwen na v1.1, uma época, seed 42. A S1 usou fixture técnica, não dataset v1.
`qwen-v1.1-r1/` preserva os arquivos leves byte a byte; adapter e checkpoints
ficam fora do Git. `backup.json` é o inventário do ZIP completo validado localmente;
os arquivos listados sob `adapter/` não são redistribuídos nesta pasta.

O ZIP recebido foi conferido por CRC, tamanho, hashes de cada arquivo, revisão
HF, versão dos dados e contagens antes do merge. `transporte.json` identifica-o.
`exportacao.json` registra base, adapter, ferramentas, GGUFs e Modelfiles.

`llm-real.log` e o XML comprovam os dois testes selecionados. Os skips de coleta
são módulos opcionais de treino; não substituem testes reais. O provedor usado
é Ollama (`MEDASSIST_LLM=ollama`, `MEDASSIST_MODEL=medassist-ft`). O audit separado
usa os dados sintéticos da parte B e uma rejeição humana simulada.

Relatório: [seção S2](../secoes/pedro-finetuning-s2.md).
