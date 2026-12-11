# Evidências brutas do piloto de 11/12

A primeira rodada válida do Qwen é `Qwen2.5-1.5B-Instruct-final`, executada em `a4ca712`.
Os manifestos originais não foram reescritos. Os JSON de revisão na raiz
invalidam a rodada inicial por NaN e a comparação textual da rodada intermediária
por preparação numérica assimétrica. Não usar essas rodadas como resultados finais.

`Llama-3.2-3B-Instruct` e `Llama-3.2-3B-Instruct-final` deste backup são tentativas
anteriores à liberação do acesso; não representam o resultado da execução
iniciada depois da aprovação. O par final recuperado aparece abaixo, em
diretórios distintos. Acesso negado não mede qualidade.

O [relatório](../secoes/pedro-finetuning-s1.md) interpreta as medidas e contém
os limites. Logs/ambientes são evidências técnicas; adapters/checkpoints estão
fora do git, no ZIP baixado do Colab. Os hashes do manifesto final cobrem os
arquivos leves da rodada, não os pesos. A fixture é congelada e sintética.

## Par final, mesma sessão T4

`Qwen2.5-1.5B-Instruct-comparativo` e `Llama-3.2-3B-Instruct-recuperado` são os
dois pilotos concluídos do runtime recuperado, com receita `a4ca712`. Os nomes
foram mantidos distintos das tentativas anteriores, sem sobrescrever manifestos.
O ZIP `medassist-s1-1112-comparativo-t4.zip` inclui os dois adapters e foi baixado.
`backup-comparativo.json` registra hashes do ZIP e dos pesos; `comparativo-t4.json`
resume a comparação técnica. A proposta de Qwen aguarda revisão do grupo.
