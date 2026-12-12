# Anonimização dos prontuários sintéticos — antes × depois

Gerado por `medassist dados gerar` (spec 01). Os dados pessoais do "antes" são
**falsos**: nomes de listas comuns, CPF com dígitos verificadores inválidos, DDD 00,
e-mail no domínio reservado `.invalid` e endereço na "Cidade Fictícia".

Registros anonimizados: **50**. Depois da troca, uma varredura procura
cada valor pessoal do bruto em toda a saída (pacientes, exames e anotações);
nenhum resíduo foi achado.

| Marcador | Substituições |
|----------|---------------|
| `<ATENDIMENTO>` | 50 |
| `<CPF>` | 50 |
| `<DATA>` | 50 |
| `<EMAIL>` | 50 |
| `<ENDERECO>` | 50 |
| `<NOME>` | 100 |
| `<TELEFONE>` | 50 |

## Exemplos

**Antes**

> Bruna Fernandes Lopes, CPF 334.270.866-36, nascido(a) em 11/09/1957, admitido(a) pelo atendimento AT-2026-596520. Acompanhante: Gabriel Lopes (irmão), telefone (00) 93444-5913, e-mail bruna.fernandes58@exemplo.invalid. Reside em Rua do Limoeiro, 1555, Bela Vista, Cidade Fictícia. Relata: dor torácica em aperto há 40 minutos, irradiando para o braço esquerdo.

**Depois**

> <NOME>, CPF <CPF>, nascido(a) em <DATA>, admitido(a) pelo atendimento <ATENDIMENTO>. Acompanhante: <NOME> (irmão), telefone <TELEFONE>, e-mail <EMAIL>. Reside em <ENDERECO>. Relata: dor torácica em aperto há 40 minutos, irradiando para o braço esquerdo.

**Antes**

> Bruna Soares Ribeiro, CPF 188.805.929-17, nascido(a) em 07/03/1952, admitido(a) pelo atendimento AT-2026-985447. Acompanhante: Paulo Ribeiro (sobrinho), telefone (00) 94145-4711, e-mail bruna.soares27@exemplo.invalid. Reside em Rua do Limoeiro, 168, Centro, Cidade Fictícia. Relata: febre e calafrios com ardência ao urinar há 3 dias.

**Depois**

> <NOME>, CPF <CPF>, nascido(a) em <DATA>, admitido(a) pelo atendimento <ATENDIMENTO>. Acompanhante: <NOME> (sobrinho), telefone <TELEFONE>, e-mail <EMAIL>. Reside em <ENDERECO>. Relata: febre e calafrios com ardência ao urinar há 3 dias.

**Antes**

> Patrícia Carvalho Lopes, CPF 901.627.204-70, nascido(a) em 22/11/1955, admitido(a) pelo atendimento AT-2026-720644. Acompanhante: Marcos Carvalho (neto), telefone (00) 98657-3091, e-mail patricia.carvalho89@exemplo.invalid. Reside em Rua das Acácias, 1867, Parque das Flores, Cidade Fictícia. Relata: fraqueza e náuseas com urina escassa.

**Depois**

> <NOME>, CPF <CPF>, nascido(a) em <DATA>, admitido(a) pelo atendimento <ATENDIMENTO>. Acompanhante: <NOME> (neto), telefone <TELEFONE>, e-mail <EMAIL>. Reside em <ENDERECO>. Relata: fraqueza e náuseas com urina escassa.
