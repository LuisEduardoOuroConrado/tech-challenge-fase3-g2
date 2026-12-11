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

## Conclusões que as evidências permitem

O piloto Qwen final executou QLoRA NF4 em T4 com treino e validação finitos.
Os hashes do código, prompt, dados e quatro artefatos leves conferem com o
manifesto original. Os pesos do adapter foram baixados em ZIP e ficam fora do git.

A fixture tem um exemplo por split. Seu alvo não traz a citação `[ref]` exigida
pelo sistema e a pergunta de validação não fornece contexto. As duas respostas
Qwen afirmam protocolo sem evidência e não citam uma ref válida. Isso impede usar
a queda da loss como prova de qualidade, segurança ou ganho clínico. A fixture
congelada foi preservada; a parte B precisa publicar dados curados compatíveis.

## Limites e pendências

- Revisão cruzada e merge da spec 02 por outra parte ainda pendentes.
- Comparação final do Llama depende de recuperar ou repetir o piloto na conta
  correta do Colab; acesso ao modelo já foi autorizado no Hugging Face.
- Retomada positiva validada no SFTTrainer/LoRA em CPU; não houve simulação de
  queda e retomada QLoRA/CUDA no Colab nem validação do Drive montado.
- A assinatura da receita cobre código, commit, configuração, prompt e dados;
  versões de bibliotecas são registradas, mas não fazem parte da assinatura.
  Reutilizar o mesmo ambiente ao retomar; não prometer retomada entre versões.
- Manifesto cobre hashes dos artefatos leves na raiz, não dos pesos do adapter.
  Para o handoff da S2, acrescentar checksum dos pesos e destino compartilhado.
- Tempos são de dez passos com uma fixture, não de uma época do dataset v1;
  picos de memória são do alocador PyTorch, não de toda a VRAM do processo.
- GGUF/Ollama, A1/A2 e treino no dataset v1 ficam para a S2. O ensaio antecipado
  de conversão descrito no ADR 0001 continua em aberto.

Contratos de `domain/`, guardrails e fluxo de aprovação humana não foram alterados.
