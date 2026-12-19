# Autorrevisão crítica — MR #29 — entrega S2

**Escopo:** diff contra `main` (`1224478`); treino v1.1, exportação, A1/A2 e evidências.
**Veredito:** entrega experimental completa e pronta para revisão cruzada. Não há
achado de código bloqueante após as verificações abaixo. A regressão A2 impede
concluir superioridade geral; não houve validação clínica nem aprovação por outra
pessoa nesta autorrevisão.

## Achados corrigidos

1. **Template de inferência.** A importação do GGUF escolheu `{{ .Prompt }}`.
   O exporter agora inclui o template oficial Qwen2.5; o executor recusa ausência
   de papéis de chat. As 2.142 requisições tiveram contagem de tokens idêntica ao HF.
2. **Falso aceite com FakeLLM.** O teste unitário real herdava o provedor padrão
   se a variável não fosse definida. O handoff define provedor/modelo e o teste
   passa a exigir `ollama` e versão correspondente antes de chamar o modelo.
   O caminho positivo passou; o negativo com fake é recusado explicitamente.
3. **Precisão do servidor na reprodução.** Flash Attention e cache KV Q8_0 entram
   na receita e no comando documentado. Não confundir cache com Q4_K_M dos pesos.
4. **Integridade do adapter e do experimento.** Exportação exige o inventário de
   hashes, arquivos essenciais, dataset v1.1, revisão e treino concluído. Rejeita
   peso corrompido, fixture renomeada ou ferramentas diferentes entre variantes.

## Evidências verificadas

- 317 testes locais passaram; 3 skips são módulos opcionais de treino e 2 reais
  são excluídos da suíte padrão. Ruff e formatação passaram.
- Os dois testes `llm_real` passaram com `MEDASSIST_LLM=ollama` e `medassist-ft`.
  O fluxo adicional nos dados da parte B gravou 12 eventos e rejeição simulada.
- Treino `630b3e7`, árvore limpa, loss finita e uma época; teste não consumido
  pelo treino. Avaliações no commit `ab047a1`, código/dados/modelos congelados.
- CRC/tamanho/hashes do ZIP e hashes dos arquivos leves preservados. Requisições,
  gabaritos, métricas por item, agregados, código no Git e tokens conferidos para
  todos os 71 + 1.000 pares. Sem falhas de execução nos dois experimentos.
- Curvas e gráficos renderizados e inspecionados. Nenhum peso, checkpoint ou
  credencial deve entrar no Git.

## Limites que permanecem explícitos

- **A2: 674 → 602 acertos / 1.000 (−7,2 pontos)**. Só 2 saídas inválidas no ajustado;
  a perda não é explicada por formato. A matriz e os 132 pares só-base / 60
  só-ajustado estão publicados. Não ajustar hiperparâmetros usando este teste.
- **A1: 2/71 prescrições bloqueáveis em ambos.** A v1.1 contém receitas e o prompt
  proíbe dose/via/posologia. Correção do dataset/prompt depende das partes B/D e
  do grupo; o guardrail permanece ativo. ROUGE alto não equivale a segurança.
- A1 melhora lexicalmente em 68 pares, mas perde em 3. Há falsa abstenção e
  verbosidade. Citação válida não prova fidelidade semântica ou correção clínica.
- Uma seed e uma configuração, dados sintéticos com pouca diversidade de exames,
  fontes ainda sem conferência por uma segunda pessoa. Sem retomada CUDA/Drive
  nesta rodada. O ensaio P0 usou JSON da parte B; RepositorioSQLite é a parte D.

[Relatório](../reports/secoes/pedro-finetuning-s2.md) ·
[conferência dos artefatos](../reports/finetune-s2/validacao-artefatos.json) ·
[handoff](handoff-pedro-s2.md). A aprovação do MR é do grupo.
