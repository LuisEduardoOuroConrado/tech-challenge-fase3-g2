# Entrega S2 — Pedro — 18/12/2026

Base inicial: `12244781baa190bbb88fde075be822cc72130a34` (`main`, PR #28).
A entrega S1 (PR #14) usou apenas fixtures: 1 treino / 1 validação / 1 teste,
com teste não utilizado. Não houve treino no dataset v1.

## Escopo e ordem

1. Treinar Qwen2.5-1.5B-Instruct na **v1.1** da parte B (PR #26):
   549 treino / 70 validação / 71 teste. Preservar os splits e registrar SHA-256.
2. Configuração inicial única, definida antes de abrir o teste: seed 42,
   138 passos (uma passagem pelos 549 exemplos, lote efetivo 4), rank 8,
   alpha 16, dropout 0,05, LR 2e-4, sem autocast, limite 1536 tokens.
   Reusar o runner validado da S1. Nenhuma busca de hiperparâmetro nesta rodada.
3. Salvar adapter, loss, respostas de validação, manifesto e ambiente. Pesos
   ficam fora do Git. Backup antes de encerrar o Colab.
4. Carregar a revisão original em precisão completa, aplicar o adapter,
   `merge_and_unload(safe_merge=True)`, converter para GGUF e quantizar Q4_K_M.
   Exportar também a base com a mesma revisão, conversor e quantização.
5. Importar os dois no Ollama. Executar o teste existente `pytest -m llm_real`
   com `MEDASSIST_MODEL=medassist-ft`. O teste comprova integração, não qualidade.
6. A1: todos os 71 exemplos do teste interno, contexto fixo do dataset, resposta
   bruta, sem guardrail ou RAG adicional. A2: os 1.000 exemplos rotulados PQA-L,
   só para avaliação. Comparação pareada, parâmetros e prompts iguais por tarefa.
7. Registrar respostas por item, falhas, truncamentos, métricas e limitações;
   atualizar relatório, ADR, README e painel; validar e revisar o diff.

## Limites e dependências

A saída do dataset inclui rascunhos de receitas que o guardrail atual pode
bloquear; medir esse conflito, sem mudar as camadas de segurança para aumentar
nota. Sinais vitais/exames sintéticos têm diversidade limitada (achado D).
A conferência das fontes por uma segunda pessoa continua pendente. Métricas
lexicais e regras não são revisão clínica. O adapter no Ollama usa pesos
mesclados; isso não implica suporte de ADAPTER Safetensors Qwen pelo servidor.

Treino depende da T4 gratuita do Colab. A execução real, downloads, conversão e
métricas só serão marcados como concluídos com evidência produzida nesta rodada.
