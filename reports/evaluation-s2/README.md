# Rodada A1/A2 — base × ajustado — 18/12/2026

A1: 71 itens da v1.1 com contexto fixo. A2: 1.000 itens oficiais PQA-L, somente
pergunta/contexto na entrada. Código/config/modelos congelados nos manifestos.
`respostas.jsonl` é o journal durável, com hash da requisição, saída crua, erro,
latência e contagens de tokens. `itens-metricas.json` preserva a pontuação por item;
`metricas.json` contém o agregado. Todos os itens ficam nos denominadores.

Os manifestos registram hashes, digests, templates, configuração e versões.
A entrada pública externa do PubMedQA fica fora do Git; URL/revisão/SHA-256
estão no código e no relatório. Não usar os itens destes testes para treinamento
ou ajuste posterior de hiperparâmetros.

[Relatório e limitações](../secoes/pedro-finetuning-s2.md).

Respostas e pontuações por item são saídas geradas, identificadas no
`.gitattributes` para recolher diffs extensos no GitHub. Os arquivos continuam
inteiros no Git; agregados, manifestos e o relatório não são recolhidos.
