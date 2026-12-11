# Plano de Pedro — entrega de 11/12/2026

**Parte C · S1** · base: `main` `887f610` · branch: `feature/pedro-qlora-s1-1112`.

## Escopo e sequência

1. Propor a spec 02 antes da implementação: usar `SFTExample` sem alterar `domain/`,
   combinar a entrada da parte B e a saída para a parte D; revisão cruzada no PR.
2. Carregar JSONL e preservar os splits publicados. Rejeitar registros inválidos,
   perguntas duplicadas entre splits e truncamento que remova a resposta. Preparar
   o chat nativo do modelo e calcular loss somente na resposta.
3. Criar notebook Colab com os candidatos do ADR 0001, QLoRA NF4 com compute FP16 sem autocast no trainer,
   seed 42, dependências fixas, checkpoint no Drive e retomada explícita.
4. Registrar revisão imutável do modelo, commit, hashes dos dados e do prompt,
   parâmetros, versões, loss, respostas de validação, tempo e pico de VRAM.
   Pesos ficam fora do git; falhas de acesso ou GPU não viram resultados.
5. Validar os auxiliares sem GPU e executar a suíte completa, lint, formatação e
   CLI com aprovação humana e audit log. Atualizar o painel e abrir PR com commits
   pequenos, seguindo as entregas de 09/10, 16/10 e 23/10 da fase 2.
6. Executar ambos os candidatos no Colab; revisar as respostas PT-BR e registrar
   no ADR 0001 a escolha sustentada por memória, tempo e qualidade. Esta etapa
   depende de sessão CUDA e acesso ao Llama; não declarar concluída sem artefatos.

## Revisão do plano

- O dataset v1 de Beatriz não está na base desta branch. Fixtures existentes
  servem exclusivamente para testar formato/execução, sem alegação de qualidade.
  Não produzir nem redistribuir o dataset da parte B nesta entrega.
- O `test` fica reservado à S2; comparar candidatos somente em `val` na S1.
- A spec é proposta para revisão: implementação na branch não equivale a aprovação
  do grupo. O modelo base permanece pendente, conforme o planejamento.
- Não modificar guardrails, grafo, contratos ou APIs das outras partes.
- Conversão GGUF/Ollama e avaliação A1/A2 completa são o handoff de 18/12.
  O ensaio de conversão antecipado do ADR 0001 permanece pendente; não declarar
  conversão validada somente pela existência dos adapters.
- O Mac local não tem CUDA. Testes locais não demonstram que QLoRA cabe na T4.

## Critério de entrega

A preparação fica pronta com spec, notebook e testes reproduzíveis em PR. O marco
de 11/12 só fecha com os dois pilotos, revisão das saídas e decisão documentada do
modelo. O relatório e o painel distinguem essas duas situações.

## Execução registrada em 11/12

Qwen e Llama concluíram o piloto no mesmo runtime T4, com evidências em
`reports/finetune-s1/` e proposta de Qwen no ADR 0001. O ZIP com ambos os adapters
foi baixado, com checksums. Passaram 151 testes com a stack opcional e 144 no
ambiente do CI sem treino; Ruff, formatação, painel e CLI foram verificados.
A retomada positiva foi ensaiada em CPU, sem demonstrar Drive/retomada CUDA.
Aprovação da spec/proposta de modelo por outra parte e merge continuam pendentes.
