# ADR 0002 — Dados sintéticos em PT-BR para treino e base do hospital; PubMedQA só na avaliação

**Data:** 01/12/2026 · **Situação:** proposta (pendências 2 e 5 decididas em 08/12; aceita no merge do PR) ·
**Autor:** Luis Conrado · **Executora:** Beatriz Honey (parte B)

## Contexto

- O enunciado pede treino com "dados do hospital": protocolos, perguntas frequentes de médicos e modelos de
  laudos, receitas e procedimentos (R2). Também exige preprocessing, anonimização e curadoria (R3), e um dataset
  anonimizado ou sintético no repositório (R13).
- O grupo não tem acesso a dados reais de hospital, e usar dado clínico real exigiria anonimização certificada e
  base legal (LGPD). Isso está fora do alcance e do propósito do trabalho.
- Os datasets sugeridos (PubMedQA, MedQuAD) estão em inglês e não têm cara de "protocolo interno". O assistente
  responde em português.

## Decisão

1. **Base "do hospital" 100% sintética e em PT-BR:**
   - 15 a 20 protocolos internos (sepse, dor torácica, AVC, pneumonia, hipoglicemia…), escritos a partir de
     diretrizes públicas, com a fonte de cada um em `docs/fontes-protocolos.md`;
   - 400 a 800 pares de perguntas frequentes gerados a partir dos protocolos, com amostra revisada à mão;
   - cerca de 30 modelos de laudo, receita e procedimento, com campos marcados;
   - cerca de 50 prontuários sintéticos com dados pessoais **falsos**, para alimentar o SQLite e demonstrar a
     anonimização.
2. **Pipeline obrigatório:** `preprocess → anonymize → curate → split`. A anonimização roda inclusive sobre os
   prontuários falsos, e o "antes × depois" vai para o relatório como evidência de R3.
3. **Split fixo e versionado** por documento de origem (`SFTExample.ref`): o mesmo protocolo ou FAQ nunca
   aparece em dois splits. Os itens de teste nunca entram no treino.
4. **PubMedQA (pqa-l, 1.000 itens rotulados) só para avaliação** (experimento A2), para medir se o
   fine-tuning piorou o conhecimento médico geral. Ele não entra no treino.
5. **MedQuAD fica como P2:** só se sobrar tempo, para aumentar o volume de treino, porque exigiria tradução.
6. **LLM externa só para *gerar* dados**, nunca para responder no assistente. Qual provedor usar
   (pendência 5, decidida em 08/12): **OpenAI, com o crédito do Rodrigo**; as respostas ficam em cache
   (`llm/cache.py` da Fase 2) para a geração ser reproduzível e não gastar crédito duas vezes. Tudo que for
   gerado passa pela curadoria antes de virar dado de treino.

## Alternativas consideradas

| Alternativa | Por que não |
|-------------|-------------|
| Dados clínicos reais (abertos, como MIMIC) | Credenciamento demorado, inglês, termos de uso restritivos; sem ganho para a nota |
| Treinar direto em PubMedQA/MedQuAD | Inglês, sem protocolos "internos"; o assistente não aprenderia o formato do hospital |
| Traduzir MedQuAD como base principal | Custo e risco de erro de tradução; vira P2 |
| Só RAG, sem fine-tuning | Não atende R1 |

## Consequências

- **Mais fácil:** sem risco de LGPD; os dados ficam no repositório (R13); o volume é controlável no prazo.
- **Mais difícil / riscos:**
  - Dados sintéticos podem ser "fáceis demais" e inflar a métrica. Mitigação: amostra revisada à mão,
    perguntas reformuladas no teste e o PubMedQA como medida externa.
  - Conteúdo médico pode sair errado. Mitigação: protocolos baseados em fontes públicas citadas e aviso de uso
    acadêmico no README e no app.
  - O dataset de avaliação externa está em inglês, e o modelo é ajustado em português. O relatório trata isso
    como limitação.
