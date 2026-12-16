# ADR 0004 — Busca nos protocolos com BM25 próprio no P0; embeddings no P1

**Data:** 08/12/2026 · **Situação:** aceita (pendência 3, decidida em 08/12) ·
**Autor:** Luis Conrado, sobre a proposta da spec 03 · **Executor:** Rodrigo Edson Fernandes (parte D)

## Contexto

- O RAG dos protocolos (R6, R10) precisa devolver a seção exata usada na resposta (`Source.ref`, ex.:
  `sepse#3.2`), para o médico conferir o trecho.
- A base é pequena: cerca de 15–20 protocolos sintéticos em Markdown (ADR 0002), algumas centenas de seções.
- CI e testes não podem depender de modelo, rede ou GPU (AGENTS.md). Um buscador por embeddings exigiria
  modelo de embeddings no CI ou um mock que não testa o ranking de verdade.
- A pendência 3 do planejamento era "FAISS × Chroma"; a spec 03 propôs não usar nenhum dos dois no P0.

## Decisão

No P0, a busca nos protocolos é um **BM25 próprio** (léxico, em memória, sem dependências novas), atrás da
interface `BuscadorProtocolos` da spec 03, com limiar de pontuação (nada relevante → lista vazia → "sem
evidência"). No P1, um buscador por embeddings (`InMemoryVectorStore` do `langchain-core` + `bge-m3` no Ollama)
entra pela mesma interface e vira o experimento A4 (léxico × semântico). FAISS ou Chroma só se o volume crescer.

## Alternativas consideradas

| Alternativa | Por que não |
|-------------|-------------|
| FAISS desde o P0 | Exige modelo de embeddings no CI ou mock; ranking não determinístico entre versões; ganho pequeno para ~20 documentos |
| Chroma desde o P0 | Mesmos problemas do FAISS, mais uma dependência com persistência em disco |
| `BM25Retriever` do `langchain-community` | Traz o pacote `langchain-community` e `rank_bm25` para ~50 linhas de código; menos transparente no relatório |

## Consequências

- **Mais fácil:** ranking real testado no CI; resultado determinístico e explicável no relatório (por que a
  seção X foi escolhida); nenhuma dependência nova.
- **Mais difícil / riscos:**
  - BM25 não pega sinônimos nem perguntas reformuladas ("infecção generalizada" × "sepse"). Mitigação:
    protocolos com termos de busca na seção, o experimento A4 mede a diferença, e embeddings entram no P1 pela
    mesma interface.
  - O limiar de pontuação precisa de calibração com as perguntas de exemplo da spec 03.
    **Calibrado em 15/12 (PR #22):** seção relevante = 2+ termos casados, ou 1 termo que nomeia o protocolo,
    com score ≥ 2,0 (só o limiar de score não separava perguntas fora do domínio). Nas 192 perguntas de FAQ:
    recall@1 = 0,86 e recall@4 = 0,99 — número otimista, detalhes na spec 03.
