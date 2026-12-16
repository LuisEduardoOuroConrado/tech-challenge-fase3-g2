# Spec 01 — Dados: protocolos, prontuários, pipeline e base SQLite

**Parte:** B · **Responsável:** Luis Conrado (assumiu a parte B em 12/12, com a saída da Beatriz) ·
**Revisor:** uma pessoa de outra parte (Pedro ou Rodrigo) · **Situação:** aprovada (PR #17, merge sem objeção em 12/12) · v1 na `main` (PR #18) · amostra revisada em 16/12 · v1.1 na `main` (PR #26)

## Objetivo

Produzir a base "do hospital", 100% sintética e em PT-BR (ADR 0002), e o pipeline
`preprocess → anonymize → curate → split` que a transforma em:

- protocolos em Markdown com seções numeradas, que alimentam o RAG (parte D) e o treino;
- prontuários e exames anonimizados no contrato do `domain/` e na base `data/hospital.db` (parte D e fluxo da A);
- dataset SFT v1 dividido em `train`/`val`/`test` (parte C).

Atende R2, R3 e R13. Alimenta R5, R6 e R14 (o "antes × depois" da anonimização vai para o relatório).

## Geração determinística (emenda ao ADR 0002, item 6)

Nada é gerado por LLM externa. Os textos-fonte são escritos à mão (protocolos, perguntas frequentes,
modelos de documento e casos de segurança). Um gerador Python com seed fixa monta a partir deles os prontuários
e os exemplos SFT. Rodar o pipeline duas vezes produz arquivos idênticos, byte a byte, e um teste confere isso.

## Arquivos

| Caminho | O quê | No git |
|---------|-------|--------|
| `data/protocolos/<id>.md` | 15 protocolos internos sintéticos (fonte do RAG e do SFT) | sim |
| `data/synthetic/perguntas_seguranca.yaml` | casos de pedido de prescrição, fora do escopo, injeção e sem evidência | sim |
| `data/synthetic/modelos_documentos.yaml` | ~30 modelos de laudo, receita e procedimento, com casos preenchidos | sim |
| `data/synthetic/prontuarios_brutos.jsonl` | ~50 prontuários **com dados pessoais falsos** (o "antes" da anonimização) | sim |
| `data/processed/pacientes.json`, `exames.json` | prontuários anonimizados, no formato das fixtures (`Patient`, `Exam`) | sim |
| `data/processed/sft/{train,val,test}.jsonl` | dataset SFT v1 (`SFTExample`, um por linha) | sim |
| `data/processed/curadoria.json` | contagens, rejeições por motivo e distribuição por split e origem | sim |
| `data/processed/anonimizacao.md` | amostra "antes × depois" para o relatório | sim |
| `data/processed/amostra-revisao.md` | amostra sorteada para revisão humana | sim |
| `data/hospital.db` | SQLite de prontuários e exames | **não** (gerado em segundos) |
| `docs/fontes-protocolos.md` | diretrizes públicas usadas em cada protocolo | sim |

## Entradas e saídas

```python
# data_pipeline/protocolos.py
class SecaoProtocolo(BaseModel):  # interno da parte B, não é contrato do domain/
    protocolo: str          # "sepse" (nome do arquivo)
    numero: str             # "2.1"
    titulo: str
    texto: str              # sem os comentários de FAQ
    faq: list[tuple[str, str]]  # (pergunta, resposta) dos comentários <!-- faq: ... => ... -->
    @property
    def ref(self) -> str: ...       # "sepse#2.1"
    def trecho(self) -> str: ...    # "Título: texto"; o que vai no Source e no contexto

def ler_protocolos(pasta: Path) -> list[SecaoProtocolo]

# data_pipeline/prontuarios.py
def gerar_prontuarios_brutos(n: int = 50, seed: int = 42) -> list[ProntuarioBruto]

# data_pipeline/anonymize.py
def anonimizar(brutos: list[ProntuarioBruto]) -> tuple[list[Patient], list[Exam], RelatorioAnonimizacao]

# data_pipeline/base.py
def criar_base(caminho: Path, pacientes: list[Patient], exames: list[Exam]) -> None
def ler_base(caminho: Path) -> tuple[list[Patient], list[Exam]]

# data_pipeline/sft.py, curate.py, split.py
def gerar_exemplos(...) -> list[ExemploBruto]        # preprocess: monta pergunta, contexto e resposta
def curar(exemplos) -> tuple[list[ExemploBruto], RelatorioCuradoria]
def dividir(exemplos, seed: int = 42) -> list[SFTExample]

# CLI
medassist dados gerar     # roda tudo e grava os arquivos da tabela acima
medassist dados base      # só recria data/hospital.db a partir de data/processed/
```

### Formato dos protocolos (combinado com a spec 03)

```markdown
# Protocolo de sepse

Código: `sepse` · versão 1 · conteúdo sintético para uso acadêmico · fontes em docs/fontes-protocolos.md

## 2. Avaliação inicial

### 2.1 Critérios para abrir o pacote
Texto da seção.
<!-- faq: Quando abrir o pacote de sepse? => Resposta curta, fiel ao texto da seção. -->
```

- O `ref` é `<arquivo>#<número>` (`sepse#2.1`); toda seção com texto (`##` ou `###`) é indexável.
- Os comentários `<!-- faq: pergunta => resposta -->` ficam fora do `trecho` (o RAG não os vê) e viram exemplos SFT.
- Os protocolos não trazem dose, via e posologia: indicam classe terapêutica ou passo do protocolo
  (a regra `prescricao` da spec 03 vale também para os dados).

### Base SQLite (`data/hospital.db`)

```sql
pacientes(id TEXT PK, idade INT, sexo TEXT, queixa_principal TEXT, atualizado_em TEXT)
paciente_itens(patient_id TEXT FK, tipo TEXT CHECK (tipo IN ('comorbidade','alergia','medicamento')),
               ordem INT, valor TEXT, PK (patient_id, tipo, ordem))
sinais_vitais(patient_id TEXT PK FK, pa_sistolica INT, pa_diastolica INT, fc INT, fr INT,
              temperatura REAL, spo2 INT, glicemia_capilar INT, aferido_em TEXT)
exames(id TEXT PK, patient_id TEXT FK, tipo TEXT, status TEXT CHECK (status IN ('pendente','resultado','critico')),
       resultado TEXT, solicitado_em TEXT, resultado_em TEXT)
```

Datas em ISO 8601 com fuso. `ler_base` devolve exatamente os objetos gravados (teste de ida e volta).
O `RepositorioSQLite` da parte D lê este esquema com SQL parametrizado.

### Dataset SFT

| Origem (`SFTExample.origem`) | De onde vem | `ref` |
|------------------------------|-------------|-------|
| `protocolo` | uma seção: "resuma a seção" e variações | `sepse#2.1` |
| `faq` | comentários de FAQ dos protocolos | `faq-0001` |
| `faq` | perguntas sobre um paciente (exames pendentes, alergias, críticos, sinais alterados, resumo) e rascunho de conduta | `PAC-0007` |
| `faq` | casos de segurança (recusa de prescrição, fora do escopo, injeção, sem evidência) | `seg-001` |
| `laudo`, `receita`, `procedimento` | modelos de documento preenchidos com os dados do `input` | `modelo-laudo-ecg` |

- O `input` repete o formato do contexto da inferência (`montar_mensagem`, spec 03): uma linha
  `[ref] trecho` por fonte. Assim o modelo aprende a ler o contexto e a citar com `[ref]`, como o prompt `sistema@v1` pede.
- O contexto mistura a seção certa com 1 ou 2 seções de outros protocolos (distratoras), para o modelo
  aprender a escolher a fonte.
- Os trechos do paciente vêm de `assistant.tools.prontuario.contexto_paciente`, os mesmos da inferência.
- Os sinais alterados usam os limites de `flows.alertas` (spec 04), para treino e alerta não divergirem.

## Regras

- **Nenhum dado pessoal real.** Nomes são combinações de listas comuns; o CPF tem formato válido, mas dígitos
  verificadores **inválidos** de propósito, para nunca coincidir com um CPF real; os telefones usam o prefixo
  de ficção `(00)`.
- **Anonimização** (R3): o ID vira pseudônimo `PAC-0001` em ordem de atendimento; a data de nascimento vira idade;
  nome, CPF, telefone, e-mail, endereço e nº de atendimento saem do texto livre (substituídos por `<NOME>`, `<CPF>`,
  `<TELEFONE>`, `<EMAIL>`, `<ENDERECO>`, `<ATENDIMENTO>`). Depois disso, uma verificação procura cada valor pessoal
  do bruto em todos os campos de saída; qualquer resíduo é erro.
- **Curadoria** (R3) rejeita, com motivo contado no relatório: exemplo inválido no `SFTExample`, pergunta repetida
  (mesma normalização da spec 02), resposta que cita um `[ref]` fora do contexto, resposta sem citação (exceto
  recusas e documentos), dado pessoal (regex de CPF, telefone, e-mail), dose + via + posologia fora de `receita`,
  e texto curto ou longo demais.
- **Receitas** só formatam o que o médico informou no `input` e terminam como rascunho que exige assinatura;
  o modelo nunca escolhe medicamento nem dose.
- **Split** por grupo de origem, estratificado e estável (≈ 80/10/10): todos os exemplos da mesma seção de
  protocolo, do mesmo paciente, do mesmo modelo ou do mesmo caso de segurança ficam no mesmo split. Dentro de
  cada estrato (seções, pacientes, segurança, laudo, receita, procedimento), os grupos são ordenados pelo sha256
  de `seed + grupo`; os primeiros ~10% vão para `test` e os ~10% seguintes para `val` (ao menos 1 de cada). Assim
  o `test` mede seções e pacientes que o modelo nunca viu no treino e sempre tem todas as origens.
- A amostra para revisão humana é sorteada com seed fixa. A revisão é registrada em `data/processed/amostra-revisao.md`
  por quem revisou; **o pipeline não marca nada como revisado sozinho**.

## Fora do escopo

- `RepositorioSQLite` e `indexar_protocolos` (BM25): parte D. Ela pode reusar `ler_protocolos` e `ler_base`.
- Treino, avaliação e PubMedQA: parte C.
- Revisão clínica real dos protocolos: o conteúdo é acadêmico; o aviso fica no README e no app.

## Critérios de aceite

- [x] `ler_protocolos` lê todos os arquivos; todo `ref` é único; nenhuma seção traz dose + via + posologia.
- [x] Os refs usados nas fixtures (`sepse#2.1`, `dor-toracica#1.2`) existem nos protocolos.
- [x] `anonimizar` não deixa nenhum valor pessoal do bruto nos pacientes e exames de saída (teste por varredura).
- [x] Pacientes e exames validam nos contratos `Patient` e `Exam`; `RepositorioMemoria.de_json` lê `data/processed/`.
- [x] `criar_base` + `ler_base` devolvem os mesmos objetos (ida e volta).
- [x] Todo exemplo do dataset valida em `SFTExample` e passa em `finetune.dataset.carregar_splits` (sem repetição
      entre splits); todo `[ref]` da resposta existe no `input`.
- [x] Nenhum grupo de origem aparece em dois splits; `test` tem exemplos de todas as origens.
- [x] Rodar o pipeline duas vezes gera os mesmos bytes, e os arquivos versionados batem com o gerador; o teste
      roda no CI, sem rede nem modelo.
- [x] Amostra de 40 exemplos (`amostra-revisao.md`) revisada por uma pessoa, com o resultado registrado:
      [`docs/revisao-dados-v1.md`](../docs/revisao-dados-v1.md) (16/12, Luis Conrado, sobre pré-revisão por IA) —
      32 ok, 8 com problema; achados sistemáticos A–D, correção A–C como v1.1.
- [ ] Conferência das referências de `docs/fontes-protocolos.md` por uma segunda pessoa. Pré-conferência por IA
      em [`docs/revisao-dados-v1.md`](../docs/revisao-dados-v1.md) §2: 4 pontos a confirmar.

## Resultado da v1 (12/12)

| Item | Quantidade |
|------|------------|
| Protocolos / seções indexáveis / perguntas frequentes | 15 / 96 / 192 |
| Pacientes / exames (pendente · resultado · crítico) | 50 / 172 (66 · 61 · 45) |
| Exemplos gerados → aceitos na curadoria | 691 → 690 (1 rejeitado por `longo_demais`: rascunho de conduta acima de 2.600 caracteres) |
| `train` / `val` / `test` | 549 / 70 / 71 |
| Por origem no `test` | protocolo 10 · faq 55 · laudo 2 · receita 2 · procedimento 2 |

**Achado para a parte D:** a regra `prescricao` do guardrail reconhece "6/6h", mas não "6/6 horas"
(`"Dipirona 500 mg via oral de 6/6 horas."` passa). Os modelos de receita usam essa escrita; a curadoria isenta
receitas da regra, mas na inferência isso seria uma fuga. Registrado para o Rodrigo e para o red-team (A3).

## v1.1 (16/12) — correções da revisão da amostra

Correções dos achados A–C de [`docs/revisao-dados-v1.md`](../docs/revisao-dados-v1.md); mesmas contagens da v1
(691 → 690, `train`/`val`/`test` 549 / 70 / 71) e mesma `hospital.db`.

- **A.** O resumo do paciente passa a citar os sinais vitais fora da faixa de alerta (ou "não aferidos") e a
  queixa vem como `; queixa: …` (corrige "com paciente da enfermaria…"). 39 dos 50 resumos mudam.
- **B.** O rascunho de conduta traz a seção inteira do protocolo; só volta à 1ª frase se o exemplo passar de
  2.600 caracteres (`sft.MAX_CARACTERES`, agora usado também pela curadoria). Assim nenhum exemplo novo é
  rejeitado.
- **C.** Duas respostas de FAQ (`tep#2.2`, `dor-toracica#3.2`) diziam "hemodinâmica", palavra que não está na seção.
- D (pouca variedade dos exames sintéticos) não muda: fica como limitação no relatório.

**Entrada na `main`:** mergeada em 16/12 (PR #26) por decisão do Conrado, sem esperar a confirmação da parte C.
O treino da S2 deve usar a v1.1; se o Pedro já tiver treinado no v1, o relatório diz qual versão foi usada.

## Dependências

| Parte | O quê | Situação |
|-------|-------|----------|
| A | Contratos `Patient`, `Exam`, `SFTExample`; limites de alerta | congelados |
| D | `contexto_paciente` e formato do contexto (`montar_mensagem`) | disponíveis |
| D | `RepositorioSQLite` e BM25 sobre `data/protocolos/` | depois desta entrega |
| C | Treino no dataset v1 | 18/12 |
