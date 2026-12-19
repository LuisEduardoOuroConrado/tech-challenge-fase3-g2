# ADR 0001 — Fine-tuning com QLoRA em modelo pequeno, inferência local via Ollama

**Data:** 01/12/2026 · **Situação:** aceita (técnica e infraestrutura) · modelo base: **Qwen2.5-1.5B-Instruct, aceito com condição em 11/12**
(ver [Decisão do grupo](#decisão-do-grupo-em-1112--modelo-base)) ·
**Autor:** Luis Conrado · **Executor:** Pedro Henrique Klein (parte C)

## Contexto

- O enunciado exige fine-tuning de uma LLM ("LLaMA, Falcon ou outra") com dados do hospital (R1).
- O grupo não tem GPU própria. A opção gratuita realista é o Colab com T4 de 16 GB, e o Kaggle (cota semanal)
  fica de reserva. Sessões caem, e o tempo de GPU é limitado.
- O assistente precisa rodar na máquina de cada integrante, para o desenvolvimento e o vídeo, e o CI não tem GPU.
- O prazo é curto (19/01/2027), com recesso no meio. O 1º treino precisa sair na S1 para descobrir problemas
  cedo.

## Decisão

1. **Técnica: QLoRA.** O modelo base é carregado em 4 bits (`bitsandbytes`, NF4) e o adapter LoRA é treinado
   com `peft` + `trl` (`SFTTrainer`) no Colab T4, em notebook reproduzível: seed fixa, versões travadas e curva
   de loss salva em `reports/`.
2. **Tamanho: modelo instruct de 1,5 a 3 bilhões de parâmetros.** Os candidatos são **Qwen2.5-1.5B-Instruct**
   e **Llama-3.2-3B-Instruct**. Pedro roda um teste curto com os dois na S1 e decide por:
   (a) qualidade em português numa amostra do conjunto de validação; (b) caber no T4 com folga de memória;
   (c) tempo por época. O resultado vira um ADR que complementa este.
3. **Inferência: merge do adapter → GGUF quantizado → Ollama**, rodando em CPU na máquina de cada um. O
   assistente fala com o modelo só pela interface do LangChain (`langchain-ollama`), então trocar de modelo é
   configuração (`MEDASSIST_MODEL`), não código.
4. **Pesos fora do git.** O adapter e o GGUF ficam no Google Drive do grupo (ou no Hugging Face Hub, P2). O
   repositório guarda o notebook, a config de treino e as métricas.
5. **CI e testes nunca dependem do modelo.** Usam um `FakeLLM` determinístico. Testes com modelo real levam
   a marca `llm_real`.

## Alternativas consideradas

| Alternativa | Por que não |
|-------------|-------------|
| Fine-tuning completo (todos os pesos) | Não cabe num T4 nem para 1,5B com folga; é lento e arrisca perder conhecimento geral |
| Modelo de 7–8B com QLoRA | Cabe no T4 no limite, mas o treino fica lento e a inferência em CPU fica lenta demais para a demo |
| Fine-tuning via API (OpenAI, etc.) | Dado do "hospital" sairia para terceiros, tem custo, e o modelo não fica sob controle do grupo |
| Falcon | Citado no enunciado, mas as versões pequenas são mais fracas em português e em instrução que Qwen/Llama |
| Servir com `HuggingFacePipeline` local | Exige `torch` e mais memória em cada máquina; continua como plano B só para o vídeo no Colab |

## Consequências

- **Mais fácil:** treino cabe no Colab gratuito; a demo roda sem GPU; o CI fica rápido e estável.
- **Mais difícil / riscos:**
  - Modelo pequeno sabe pouco de medicina e de português clínico. Mitigação: RAG nos protocolos (o
    conhecimento vem da fonte citada, não da memória do modelo) e avaliação honesta base × ajustado (A1–A2).
  - Pode acontecer de o ajuste não ganhar do base. Plano B: o sistema segue com o modelo base no mesmo pipeline
    e o relatório mostra o comparativo.
  - A conversão para GGUF pode falhar com algum modelo. Por isso ela entra no teste da S1, não só no fim.
  - Licenças: o Llama 3.2 exige aceitar a licença no Hugging Face antes do download. Para uso acadêmico,
    os dois candidatos servem.

## Acompanhamento em 11/12 — parte C

**Proposta de modelo base para revisão no PR: Qwen2.5-1.5B-Instruct.** A técnica e
infraestrutura continuam aceitas; a proposta de base aguarda revisão do grupo.
Os dois candidatos concluíram QLoRA em subprocessos sequenciais na mesma sessão
T4, com o commit `a4ca712`, seed/config/dados/prompt e versões iguais. Teste não
foi usado; as fixtures têm um exemplo por split.

| Medida | Qwen2.5-1.5B | Llama-3.2-3B |
|---|---:|---:|
| Treino de dez passos | 10,1038 s | 13,8649 s |
| Pico PyTorch alocado | 2,3281 GiB | 3,6531 GiB |
| Pico PyTorch reservado | 2,7363 GiB | 4,6191 GiB |

A proposta considera menor memória e tempo neste ensaio, não qualidade clínica.
Ambos geraram português, mas falharam em fontes e fidelidade ao alvo. O contexto
da validação é vazio e a própria fixture não cumpre a citação `[ref]` do sistema.
Isso impede usá-la como avaliação de qualidade. Losses de tokenizadores diferentes
não ordenam candidatos; uma medição por modelo não é benchmark estatístico.
Reavaliar com o dataset v1 curado, A1/A2 e o plano B do modelo base se o ajuste
não melhorar as respostas. A curadoria e a revisão por outra parte permanecem
necessárias; esta inspeção técnica não substitui revisão clínica.

Revisões dos pesos:

- Qwen: `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.
- Llama: `0cb88a4f764b7a12671c53f0838cd831a0843b95`.

O [relatório S1](../../reports/secoes/pedro-finetuning-s1.md) e o
[comparativo bruto](../../reports/finetune-s1/comparativo-t4.json) contêm loss,
respostas, ambiente, hashes e limites. Os dois adapters foram baixados em ZIP,
com checksums, fora do git. A spec 02 aguarda revisão cruzada/merge; GGUF/Ollama,
dataset v1 e avaliação completa são a continuação da S2. O ensaio GGUF antecipado
previsto neste ADR continua pendente, sem presumir conversão validada.

### Precisão numérica: correções sustentadas pelo piloto

A primeira rodada Qwen teve validação NaN, enquanto o filtro padrão do trainer
mostrou loss de treino zero. A rodada foi invalidada. No diagnóstico com a
fixture de treino (400 tokens, 98 supervisionados), a loss foi 2,172723 sem
autocast e NaN com autocast FP16. Compute FP32 manteve a diferença: 2,172638 sem
autocast e NaN com ele. Ambiente: T4 de 15.360 MiB, driver 580.82.07, Python
3.13.18, torch 2.9.1 e transformers 4.57.3.

Mantemos pesos NF4 e compute FP16, com autocast do trainer desativado
(`fp16=False`, `bf16=False`), filtro de NaN desativado e exigência de perdas
finitas. A geração da base recebe a mesma preparação FP32 das camadas não
quantizadas que a ajustada; a comparação intermediária, cuja base gerou `!`,
foi invalidada. As rodadas finais confirmaram treino e geração legível com essas
correções. O código recusa logits NaN/+inf ou totalmente -inf.

## Decisão do grupo em 11/12 — modelo base

**Modelo base da S2: Qwen2.5-1.5B-Instruct, aceito com condição.**

Motivos:

- A demo e o vídeo rodam em CPU (Ollama). Um modelo de 1,5B responde mais rápido que um de 3B, e isso pesa
  mais que a diferença de tempo no treino.
- Não exige aceitar licença no Hugging Face, e os pesos ficam mais leves para guardar no Drive.
- A qualidade clínica vem do RAG nos protocolos citados, não da memória do modelo, então o tamanho ajuda
  menos do que parece.

Condições para confirmar a escolha (parte C, na S2):

1. O adapter do Qwen passa por merge → GGUF → Ollama e responde na máquina local (ensaio GGUF ainda pendente).
2. Uma amostra do dataset v1 curado, com contexto e citações, mostra respostas aceitáveis em português (A1/A2).

Se alguma condição falhar, o Pedro repete o ensaio com o Llama-3.2-3B-Instruct e registra o resultado aqui.
Se o ajuste não ganhar do base, vale o plano B já previsto: o sistema segue com o modelo base no mesmo pipeline.

## Acompanhamento em 18/12 — dataset v1.1 e rodada A1/A2

A condição de infraestrutura foi atendida: Qwen v1.1 treinado (549 exemplos,
138 passos/uma época), merge em FP32, GGUF Q4_K_M e inferência no Ollama. Dois
testes reais passaram e o fluxo executou nos dados sintéticos da parte B,
com rejeição simulada registrada no audit log. O piloto S1 não usou dataset v1.

A1 melhorou nas métricas lexicais e de citação: F1 0,3161 → 0,7432 e recall de
refs 16,9% → 86,4%. Porém A2 regrediu: **67,4% → 60,2% (−7,2 pontos percentuais)**.
Ambos geraram duas receitas bloqueáveis no teste interno. Não confirmamos
superioridade geral nem segurança clínica do adapter. A condição de qualidade
não deve ser lida como aprovação irrestrita; os resultados vão à revisão do grupo.

O base continua disponível como `medassist-base`, conforme o plano B já aceito.
O ajustado é `medassist-ft`. Não mudamos arquitetura nem escolhemos novo candidato
usando o teste. Uma próxima receita/ensaio terá protocolo próprio, sem usar estes
itens para treino ou seleção de hiperparâmetros. [Relatório S2](../../reports/secoes/pedro-finetuning-s2.md).
