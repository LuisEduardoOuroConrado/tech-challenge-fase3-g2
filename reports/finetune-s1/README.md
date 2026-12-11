# Evidências brutas do piloto de 11/12

A rodada válida do Qwen é `Qwen2.5-1.5B-Instruct-final`, executada em `a4ca712`.
Os manifestos originais não foram reescritos. Os JSON de revisão na raiz
invalidam a rodada inicial por NaN e a comparação textual da rodada intermediária
por preparação numérica assimétrica. Não usar essas rodadas como resultados finais.

`Llama-3.2-3B-Instruct` e `Llama-3.2-3B-Instruct-final` deste backup são tentativas
anteriores à liberação do acesso; não representam o resultado da execução
iniciada depois da aprovação. Esse último resultado ainda precisa ser recuperado
ou repetido na conta correta do Colab. Acesso negado não mede qualidade.

O [relatório](../secoes/pedro-finetuning-s1.md) interpreta as medidas e contém
os limites. Logs/ambientes são evidências técnicas; adapters/checkpoints estão
fora do git, no ZIP baixado do Colab. Os hashes do manifesto final cobrem os
arquivos leves da rodada, não os pesos. A fixture é congelada e sintética.
