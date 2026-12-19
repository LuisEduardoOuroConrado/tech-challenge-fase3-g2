# Entrega S2 — treino v1.1, Ollama e primeira rodada A1/A2

O adapter Qwen treinado na v1.1 passa a ser consumido pelo assistente no Ollama.
A entrega inclui exportação reproduzível, teste real do fluxo e comparação
pareada com perdas explicitadas. MR: #29, destino `main`.

## Observação sobre a versão dos dados

O treino de **11/12 usou fixture técnica, com um exemplo por split; não usou o
v1**. Esta rodada usa **v1.1 da main (PR #26)**, 549/70/71 exemplos, uma época,
seed 42, 138 passos e hashes/revisões fixos. Os resultados S1 e S2 ficam separados.

## Resultado real

| Medida | Base | Ajustado |
|---|---:|---:|
| A1 ROUGE-L (71 itens) | 0,3161 | 0,7432 |
| A1 recall de refs esperadas (60 itens) | 16,9% | 86,4% |
| A1 prescrições bloqueáveis | 2/71 | 2/71 |
| A2 PubMedQA (1.000 itens) | 67,4% | 60,2% |

**A2 regrediu 7,2 pontos percentuais.** O ajustado não é superior em todas as
tarefas. O base permanece disponível como plano B. Não houve seleção de parâmetros
usando o teste, nem revisão clínica.

## Mudanças e validação

- Receita v1.1 e notebook S2 fixados; base HF imutável; loss finita e backup íntegro.
- Merge em FP32 com `safe_merge=True`, GGUF F16 → Q4_K_M para ambos, template
  oficial explícito. Nomes `medassist-base` e `medassist-ft`; pesos fora do Git.
- Executor A1/A2 com contexto fixo, respostas brutas, mesmo conjunto por variante,
  falhas/invalidas/truncamentos no denominador e retomada por journal/receita.
- Teste real reforçado para recusar FakeLLM. Dois testes passaram no Ollama;
  fluxo nos dados da parte B com 12 eventos e rejeição humana simulada.
- 317 testes locais, Ruff e formato passaram. Os 3 skips são módulos opcionais
  de treino, e os 2 reais são excluídos da suíte padrão.
- Todas as 2.142 respostas foram conferidas: hashes de requisições/arquivos/código,
  gabaritos, tokens HF/Ollama e métricas recalculadas. Gráficos inspecionados.

[Relatório e evidências](../reports/secoes/pedro-finetuning-s2.md) ·
[autorrevisão crítica](revisao-pedro-1812.md) ·
[instalação e reprodução](handoff-pedro-s2.md).

Uma seed/configuração; dados sintéticos e métrica lexical; duas receitas
bloqueáveis; fontes sem segunda conferência. A integração SQLite permanece na
parte D. A revisão cruzada e a decisão de uso dos modelos cabem ao grupo.
