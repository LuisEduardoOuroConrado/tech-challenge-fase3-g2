# ADRs — registros de decisão de arquitetura

Uma decisão relevante por arquivo, numerada em sequência (`0001-titulo-curto.md`). Copie
[`0000-modelo.md`](0000-modelo.md). Decisão mudou? Crie um novo ADR que substitui o anterior; não apague o antigo.

Uma proposta vira **aceita** quando o PR é aprovado por uma pessoa de outra parte ou quando é mergeado sem objeção
do grupo (regra de 08/12). Quem discordar depois propõe um novo ADR que substitui o anterior.

| # | Decisão | Situação |
|---|---------|----------|
| [0001](0001-qlora-modelo-pequeno-ollama.md) | QLoRA em modelo de 1,5–3B no Colab; inferência via GGUF/Ollama; CI sem modelo | aceita · modelo base: Pedro, até 11/12 |
| [0002](0002-dados-sinteticos-ptbr.md) | Dados sintéticos em PT-BR para treino e base; PubMedQA só na avaliação; geração com OpenAI | aceita |
| [0003](0003-seguranca-em-camadas.md) | Segurança em 4 camadas: prompt, guardrail determinístico, aprovação humana, auditoria com fontes | aceita |
| [0004](0004-busca-bm25-protocolos.md) | Busca nos protocolos com BM25 próprio no P0; embeddings no P1 (A4) | aceita |
