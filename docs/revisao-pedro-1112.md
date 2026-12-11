# Revisão crítica — entrega de Pedro em 11/12

**Escopo:** diff a partir de `887f610`; código do piloto executado em `a4ca712`;
ensaio positivo de retomada acrescentado em `dcf628b`. A revisão técnica da branch
não substitui a revisão cruzada de outra parte exigida para aprovar a spec 02.

## Problemas encontrados e corrigidos

| Achado | Consequência | Correção e evidência |
|---|---|---|
| Autocast FP16 do trainer gerou NaN na T4; filtro padrão exibiu zero | A primeira rodada parecia concluída, sem treino válido | Autocast desativado, filtro desativado, validação explícita de loss finita; diagnóstico preservado e rodada inicial invalidada |
| Base gerada sem a preparação FP32 usada no ajustado | Comparação antes/depois com precisões diferentes; base gerou `!` | Mesma preparação k-bit antes das duas gerações; nova rodada Qwen final com respostas legíveis |
| Ausência de proteção contra logits inválidos | Texto inválido poderia ser tratado como resultado | Geração recusa NaN/+inf e linha inteiramente -inf; teste com hook no modelo minúsculo |
| Retomada sem pasta de checkpoints | Exceção incidental em vez de erro claro | Recusa explícita sem sobrescrever manifesto; testes de receita incompatível, rodada concluída e checkpoint ausente |
| Só existiam testes negativos de retomada | Não demonstravam recuperação do estado do trainer | Ensaio real CPU: checkpoint-1 com adapter, otimizador, scheduler e RNG; novo trainer retoma até passo 2 |
| Retomada global do notebook em lote misto | Um candidato concluído e outro novo falhavam juntos com `RETOMAR=True` | `MODOS` explícito por candidato; oito regressões cobrem início, retomada, pular e validação antes de subprocessos |

## Conclusões que as evidências permitem

Os dois candidatos executaram QLoRA NF4 na mesma T4 com treino e validação
finitos. Qwen é proposto para a S2 por menor memória e tempo neste ensaio;
nenhuma superioridade clínica foi demonstrada.
Os hashes do código, prompt, dados e artefatos leves conferem com os manifestos
originais. Os pesos foram baixados em ZIP e ficam fora do git. Os checksums
dos dois adapters estão em `reports/finetune-s1/backup-comparativo.json`. Os CSVs
preservam CRLF com uma regra específica em `.gitattributes`: normalizá-los para
LF alteraria os hashes dos manifestos. A conferência foi repetida nos blobs do
índice Git, além dos arquivos locais.

A fixture tem um exemplo por split. Seu alvo não traz a citação `[ref]` exigida
pelo sistema e a pergunta de validação não fornece contexto. As duas respostas
Qwen afirmam protocolo sem evidência e não citam uma ref válida. Isso impede usar
a queda da loss como prova de qualidade, segurança ou ganho clínico. A fixture
congelada foi preservada; a parte B precisa publicar dados curados compatíveis.

## Limites e pendências

- Revisão cruzada e merge da spec 02 por outra parte ainda pendentes.
- Os dois pilotos e a proposta de Qwen estão documentados; a aprovação da
  proposta depende da revisão do grupo no PR.
- Retomada positiva validada no SFTTrainer/LoRA em CPU; não houve simulação de
  queda e retomada QLoRA/CUDA no Colab nem validação do Drive montado.
- A assinatura da receita cobre código, commit, configuração, prompt e dados;
  versões de bibliotecas são registradas, mas não fazem parte da assinatura.
  Reutilizar o mesmo ambiente ao retomar; não prometer retomada entre versões.
- Manifesto cobre hashes dos artefatos leves na raiz. Os checksums dos dois
  adapters e do ZIP final estão em `backup-comparativo.json`; o destino
  compartilhado para o handoff da S2 continua pendente.
- Tempos são de dez passos com uma fixture, não de uma época do dataset v1;
  picos de memória são do alocador PyTorch, não de toda a VRAM do processo.
- GGUF/Ollama, A1/A2 e treino no dataset v1 ficam para a S2. O ensaio antecipado
  de conversão descrito no ADR 0001 continua em aberto.

Contratos de `domain/`, guardrails e fluxo de aprovação humana não foram alterados.

## Conferência final dos dois pilotos

O ZIP final foi recebido nos Downloads. Assinaturas das receitas, versões fixas,
commit e hashes de código/dados/prompt/artefatos e pesos dos adapters conferem.
As receitas dos candidatos diferem apenas em modelo/revisão; o par final usou
Python, GPU e stack iguais, com árvore limpa. Arquivos brutos foram preservados.
O Llama inventa refs com colchetes, não fornecidas no contexto: fonte com formato
plausível também é uma falha. A proposta Qwen se apoia em viabilidade, não em
comparação de losses ou qualidade inferida desta única pergunta.

## Simulação do MR antes da publicação

O [MR preparado localmente](mr-pedro-1112.md) reúne descrição e parecer do diff
contra `main` (`887f610`). A revisão confirmou um P2 adicional na orquestração do
notebook e a correção passou em oito regressões. Resultado final local: 159 testes
com a stack opcional e 152 sem treino, Ruff e formatação aprovados. Sem achados
bloqueantes confirmados após a correção; a revisão de outra parte segue pendente.
