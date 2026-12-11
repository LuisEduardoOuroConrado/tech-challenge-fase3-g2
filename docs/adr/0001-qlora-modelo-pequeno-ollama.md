# ADR 0001 — Fine-tuning com QLoRA em modelo pequeno, inferência local via Ollama

**Data:** 01/12/2026 · **Situação:** aceita (técnica e infraestrutura) · modelo base: o Pedro decide até 11/12 e registra aqui ·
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

A [spec 02](../../specs/02-finetuning-avaliacao.md) propõe o contrato de treino e
avaliação, e o notebook `notebooks/01_finetune_colab.ipynb` prepara o piloto dos
dois candidatos com a mesma configuração. Os gabaritos e splits são preservados;
só `train` atualiza pesos e só `val` participa da seleção na S1.

**Modelo base ainda pendente.** A preparação do notebook e o ensaio técnico do
trainer em CPU não substituem a comparação em T4 nem a revisão das respostas.
Fixtures demonstram execução, não qualidade. A decisão exige os manifestos, loss,
saídas PT-BR e revisão humana. O dataset v1 da parte B ainda não está na base desta
branch. O ensaio GGUF depende dos pesos reais e permanece em aberto.

### Precisão numérica do piloto T4

Em 11/12, o Qwen executou 10 passos, mas a validação foi `NaN`; o filtro padrão
do trainer apresentou a loss de treino como zero. Essa rodada é inválida.
No diagnóstico com o exemplo de treino da fixture (400 tokens, 98 supervisionados),
o forward após preparação QLoRA teve loss 2,172723 sem autocast e `NaN` com
autocast FP16. Repetir com compute FP32 manteve a mesma diferença: 2,172638 sem
autocast, `NaN` com ele. Ambiente: T4 15.360 MiB, driver 580.82.07, Python 3.13.18,
torch 2.9.1 e transformers 4.57.3. São medições técnicas, não métricas clínicas.

O piloto mantém pesos NF4 e compute FP16, mas **desativa o autocast do trainer**
(`fp16=False`, `bf16=False`). Desativa também o filtro que ocultava NaN e exige
loss finita de treino/validação antes de declarar conclusão. A nova rodada precisa
validar a correção; a escolha do modelo continua pendente.

A repetição sem autocast teve loss finita (2,1727 → 0,5090 em treino e 2,2480 em
validação), mas a resposta da base foi uma sequência de `!`. Essa comparação de
texto também foi invalidada: a base precisa da mesma preparação das camadas não
quantizadas em FP32, antes da geração. O código passa a prepará-la antes de medir
e rejeita logits NaN/+inf em vez de salvar texto inválido. A rodada final precisa
confirmar tanto o treino quanto a geração com essa preparação simétrica.

### Evidência recuperada do Qwen final

A rodada `Qwen2.5-1.5B-Instruct-final`, com código `a4ca712`, confirmou a correção
numérica: treino 2,1727 → 0,5090 e validação 2,2480, dez passos, 10,2093 s de treino,
picos PyTorch alocado/reservado de 2,3281/2,7363 GiB. São fixtures com um exemplo
por split. As respostas são legíveis em português, mas não citam `[ref]` e não
sustentam ganho sobre a base. O [relatório](../../reports/secoes/pedro-finetuning-s1.md)
preserva as saídas e as limitações. A escolha ainda aguarda a evidência final do
Llama e a revisão das respostas; acesso autorizado não equivale a treino concluído.
