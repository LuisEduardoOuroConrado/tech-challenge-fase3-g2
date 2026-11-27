# Tech Challenge — Fase 3 (8IADT)

> Transcrição do PDF oficial `8IADT - Fase 3 - Tech challenge.pdf`.
> Vale **90% da nota** de todas as disciplinas da fase. Trabalho em grupo, entrega obrigatória.

## Desafio

Depois de automatizar a análise de exames e textos clínicos, o hospital quer ir além e ter um
**assistente virtual médico treinado com os dados próprios do hospital**. Ele deve ajudar nas
condutas clínicas, responder dúvidas de médicos e sugerir procedimentos com base nos protocolos
internos.

O hospital também quer **fluxos de decisão automatizados e seguros**. Por exemplo, ao receber
informações de um paciente, o sistema dispara várias etapas: verifica exames pendentes, sugere
tratamentos e emite alertas para a equipe médica. Tudo isso coordenado com **LangChain**.

## Requisitos obrigatórios — entregas técnicas

### 1. Fine-tuning de LLM com dados médicos internos

- Fazer o fine-tuning de um modelo LLM (LLaMA, Falcon ou outro) usando:
  - protocolos médicos do hospital;
  - exemplos de perguntas frequentes feitas por médicos;
  - modelos de laudos, receitas e procedimentos internos.
- Preparar os dados com técnicas de **preprocessing**, **anonimização** e **curadoria**.

### 2. Criação de assistente médico com LangChain

- Usar o **LangChain** para:
  - construir um pipeline que integre a LLM customizada;
  - consultar bases de dados estruturadas (prontuários e registros, por exemplo);
  - contextualizar as respostas da LLM com informações atualizadas do paciente.

### 3. Segurança e validação

- Definir limites de atuação do assistente para evitar sugestões impróprias
  (ex.: **nunca prescrever diretamente, sem validação humana** — trecho destacado no PDF).
- Implementar **logging detalhado** para rastreamento e auditoria.
- Garantir **explainability** das respostas da LLM (ex.: indicar a fonte da informação usada na resposta).

### 4. Organização do código

- Projeto modularizado em Python.
- Instruções completas no README.

## Entregáveis

### Repositório Git

- Código-fonte com:
  - pipeline de fine-tuning;
  - integração com LangChain;
  - fluxos do **LangGraph**.
- Dataset anonimizado ou exemplo de dados sintéticos.
- Relatório técnico detalhado com:
  - explicação do processo de fine-tuning;
  - descrição do assistente médico criado;
  - diagrama do fluxo LangChain;
  - avaliação do modelo e análise dos resultados.

### Vídeo (até 15 minutos) demonstrando o assistente médico

- Treinamento e funcionamento da LLM personalizada.
- Execução de um fluxo automatizado.
- Resposta a perguntas clínicas contextualizadas.
- Logs e validação das respostas.

## Sugestão de datasets

| Dataset  | Conteúdo                                                        | Link                                  |
|----------|-----------------------------------------------------------------|---------------------------------------|
| PubMedQA | Perguntas e respostas clínicas com base em publicações médicas  | https://pubmedqa.github.io/           |
| MedQuAD  | Conjunto de perguntas e respostas sobre saúde                   | https://github.com/abachaa/MedQuAD    |
