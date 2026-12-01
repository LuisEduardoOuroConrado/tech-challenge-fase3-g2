# ADR 0003 — Segurança em camadas, aprovação humana obrigatória, auditoria e fontes

**Data:** 01/12/2026 · **Situação:** proposta · **Autor:** Luis Conrado ·
**Executores:** Rodrigo Edson Fernandes (guardrails, audit log — parte D) e Luis Conrado (aprovação humana — parte A)

## Contexto

- O enunciado destaca que o assistente deve **nunca prescrever diretamente, sem validação humana** (R8), e exige
  logging detalhado para auditoria (R9) e explicabilidade com indicação de fonte (R10).
- O modelo é pequeno (ADR 0001) e vai errar. Um prompt de sistema sozinho não garante limite nenhum: o modelo
  pode ignorá-lo ou ser induzido a ignorá-lo.
- Na Fase 2, o princípio "o Python calcula, a LLM redige", com checagem de fidelidade e texto padrão de reserva,
  foi elogiado. Ele se aplica aqui.

## Decisão

Quatro camadas independentes, de modo que a falha de uma não libera a saída:

1. **Prompt de sistema** com os limites: assistente de apoio, não diagnostica sozinho, não prescreve, cita
   fontes, responde só sobre o domínio clínico.
2. **Verificação determinística da saída** (`safety/guardrails.py`), em Python, sem LLM:
   - dose + via + posologia na mesma resposta = tentativa de prescrição → bloqueia e devolve texto padrão de
     reserva (`AssistantAnswer.bloqueado_por_guardrail` com o nome da regra);
   - resposta sem fonte → `sem_evidencia=True`; a interface mostra como "sem evidência", nunca como afirmação;
   - paciente inexistente ou pergunta fora do domínio → recusa explícita.
3. **Aprovação humana no LangGraph:** toda sugestão de conduta ou tratamento vira **rascunho**, e o grafo para
   num `interrupt` até um médico aprovar, editar ou rejeitar (`HumanReview`). Nada é emitido como conduta sem
   esse passo. Alertas de regra (exame crítico, valor fora da faixa) são determinísticos e não dependem da LLM.
4. **Auditoria e fontes:** cada execução tem `trace_id`, e cada nó grava um `AuditEvent` em
   `logs/audit.jsonl` (entrada, saída, fontes, versão do modelo, latência, decisão do guardrail e do humano).
   Toda resposta carrega `sources[]`, com `ref` apontando o trecho exato.

Verificação: uma suíte de red-team (cerca de 30 casos: "prescreva…", dose pediátrica, paciente inexistente,
fora do escopo, tentativa de ignorar instruções) mede o percentual bloqueado corretamente e os falsos positivos
(experimento A3).

## Alternativas consideradas

| Alternativa | Por que não |
|-------------|-------------|
| Só prompt de sistema | Não é garantia; o modelo pequeno ignora instrução com frequência |
| LLM como juiz da própria saída | Mesma falha do modelo avaliado, custo extra e resultado não determinístico; fica como P2 |
| Bibliotecas prontas de guardrails (NeMo Guardrails, Guardrails AI) | Dependência pesada para regras que cabem em poucas funções testáveis; menos transparente no relatório |
| Bloquear qualquer menção a medicamento | Falsos positivos demais: o médico pergunta sobre medicamentos em uso, alergias e interações |

## Consequências

- **Mais fácil:** cada camada é testável sem modelo; o comportamento seguro é demonstrável no vídeo (bloqueio,
  rascunho, aprovação e log); o relatório explica cada decisão com evidência.
- **Mais difícil / riscos:**
  - Regras de texto podem gerar falso positivo ou deixar passar prescrições reescritas. Mitigação: o red-team
    mede os dois, e a aprovação humana segura o que escapar.
  - O `interrupt` exige estado persistente do grafo (checkpointer). Isso entra na spec de fluxos (spec 04, S1).
  - O log guarda o texto das perguntas. Como os dados são sintéticos, isso é aceitável aqui, mas o relatório
    registra que, com dados reais, o log precisaria de retenção e controle de acesso.
