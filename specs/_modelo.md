# Spec NN — <módulo>

**Parte:** A/B/C/D · **Responsável:** <nome> · **Revisor:** <nome> · **Situação:** rascunho | aprovada

## Objetivo

Uma ou duas frases: o que o módulo faz e qual requisito do enunciado (R1–R15) atende.

## Entradas e saídas

Contratos de `medassist.domain` usados (sem redefinir modelos aqui). Funções públicas com assinatura.

```python
def exemplo(entrada: Tipo) -> Saida: ...
```

## Regras

- Regras de negócio e de segurança que o código precisa garantir.

## Fora do escopo

- O que este módulo não faz (e quem faz).

## Critérios de aceite

- [ ] Critério verificável por teste.
- [ ] Teste sem modelo real (usa `FakeLLM` / fixtures).

## Dependências

Módulos ou entregas de outras partes de que precisa, com a data do handoff.
