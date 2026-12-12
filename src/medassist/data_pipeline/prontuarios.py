"""Prontuários brutos sintéticos, com dados pessoais FALSOS (spec 01).

São o "antes" da anonimização: nome, CPF, telefone, e-mail, endereço e nº de atendimento
inventados, para o pipeline mostrar que os remove. Garantias contra coincidência com pessoas reais:

- nomes são combinações de listas de nomes comuns;
- o CPF tem formato válido, mas **dígitos verificadores inválidos** de propósito;
- telefones usam o DDD ``00`` (inexistente); e-mails usam o domínio reservado ``.invalid``;
- endereços ficam na "Cidade Fictícia".

Cada prontuário segue um cenário clínico ligado a um protocolo de ``data/protocolos/``.
"""

from __future__ import annotations

import random
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))
INICIO = datetime(2026, 12, 1, 7, 0, tzinfo=FUSO)


# ---------------------------------------------------------------- cenários clínicos


@dataclass(frozen=True)
class ExameCenario:
    tipo: str
    normais: tuple[str, ...]
    criticos: tuple[str, ...] = ()


@dataclass(frozen=True)
class Cenario:
    protocolo: str
    refs_conduta: tuple[str, ...]
    idade: tuple[int, int]
    queixas: tuple[str, ...]
    comorbidades: tuple[str, ...]
    medicamentos: tuple[str, ...]
    vitais: dict[str, tuple[float, float]]
    exames: tuple[ExameCenario, ...]
    sexos: tuple[str, ...] = ("F", "M")


def _e(tipo: str, normais: tuple[str, ...], criticos: tuple[str, ...] = ()) -> ExameCenario:
    return ExameCenario(tipo, normais, criticos)


_HEMOGRAMA = _e(
    "hemograma",
    (
        "Hb 13,1 g/dL, leucócitos 8.900/mm³, plaquetas 245.000/mm³",
        "Hb 12,4 g/dL, leucócitos 10.200/mm³, plaquetas 198.000/mm³",
    ),
)
_CREATININA = _e("creatinina", ("0,9 mg/dL", "1,1 mg/dL"), ("3,4 mg/dL (basal 1,2 mg/dL)",))
_POTASSIO = _e("potássio", ("4,2 mEq/L", "3,9 mEq/L"), ("6,8 mEq/L",))
_GASOMETRIA = _e(
    "gasometria arterial",
    ("pH 7,41, PaCO2 39 mmHg, HCO3 24 mEq/L",),
    ("pH 7,21, PaCO2 62 mmHg, HCO3 25 mEq/L",),
)
_ECG = _e("eletrocardiograma", ("ritmo sinusal, sem alterações isquêmicas agudas",))
_RX_TORAX = _e("radiografia de tórax", ("sem opacidades", "área cardíaca normal, sem congestão"))

CENARIOS: tuple[Cenario, ...] = (
    Cenario(
        "sepse",
        ("sepse#2.1", "sepse#2.2", "sepse#3.1"),
        (55, 88),
        (
            "febre há 2 dias, confusão mental e queda do estado geral",
            "febre e calafrios com ardência ao urinar há 3 dias",
            "febre, prostração e hipotensão após quadro de diarreia",
        ),
        ("diabetes mellitus tipo 2", "doença renal crônica estágio 3", "hipertensão arterial"),
        ("metformina", "losartana", "insulina NPH"),
        {
            "pa_sistolica": (78, 100),
            "pa_diastolica": (42, 60),
            "fc": (105, 130),
            "fr": (22, 30),
            "temperatura": (38.2, 39.6),
            "spo2": (88, 95),
            "glicemia_capilar": (140, 260),
        },
        (
            _e("lactato", ("1,6 mmol/L", "1,9 mmol/L"), ("4,8 mmol/L", "5,6 mmol/L")),
            _e("hemocultura (2 amostras)", ("sem crescimento em 48 horas",)),
            _CREATININA,
            _HEMOGRAMA,
        ),
    ),
    Cenario(
        "dor-toracica",
        ("dor-toracica#1.2", "dor-toracica#2.2", "dor-toracica#3.2"),
        (45, 80),
        (
            "dor torácica em aperto há 40 minutos, irradiando para o braço esquerdo",
            "dor no peito em queimação com sudorese iniciada em repouso",
            "desconforto torácico e falta de ar há 2 horas",
        ),
        ("hipertensão arterial", "tabagismo", "dislipidemia", "diabetes mellitus tipo 2"),
        ("anlodipino", "sinvastatina", "metformina"),
        {
            "pa_sistolica": (130, 175),
            "pa_diastolica": (80, 100),
            "fc": (78, 110),
            "fr": (16, 22),
            "temperatura": (36.1, 36.9),
            "spo2": (93, 98),
        },
        (
            _e(
                "troponina de alta sensibilidade",
                ("8 ng/L (abaixo do percentil 99)",),
                ("1.250 ng/L (acima do percentil 99, em subida)",),
            ),
            _ECG,
            _CREATININA,
            _HEMOGRAMA,
        ),
    ),
    Cenario(
        "avc",
        ("avc#2.1", "avc#2.2", "avc#3.1"),
        (58, 90),
        (
            "fraqueza súbita no braço direito e fala enrolada há 1 hora",
            "desvio de rima labial e dormência no lado esquerdo do corpo",
            "perda súbita do equilíbrio com vômitos e dificuldade para andar",
        ),
        ("hipertensão arterial", "fibrilação atrial", "diabetes mellitus tipo 2"),
        ("losartana", "varfarina", "metformina"),
        {
            "pa_sistolica": (150, 200),
            "pa_diastolica": (85, 115),
            "fc": (70, 115),
            "fr": (14, 22),
            "temperatura": (36.0, 37.2),
            "spo2": (93, 98),
            "glicemia_capilar": (95, 190),
        },
        (
            _e(
                "tomografia de crânio sem contraste",
                ("sem sinais de sangramento intracraniano",),
                ("hematoma intraparenquimatoso de 3 cm em núcleos da base",),
            ),
            _e("coagulograma", ("TP com RNI 1,1",), ("TP com RNI 4,2",)),
            _HEMOGRAMA,
            _ECG,
        ),
    ),
    Cenario(
        "pneumonia",
        ("pneumonia#2.1", "pneumonia#3.1", "pneumonia#3.2"),
        (40, 90),
        (
            "tosse produtiva, febre e dor ao respirar há 4 dias",
            "falta de ar progressiva com febre e escarro amarelado",
            "febre e tosse com piora do estado geral há 3 dias",
        ),
        ("doença pulmonar obstrutiva crônica", "insuficiência cardíaca", "tabagismo"),
        ("formoterol com budesonida", "furosemida"),
        {
            "pa_sistolica": (95, 135),
            "pa_diastolica": (55, 85),
            "fc": (90, 120),
            "fr": (20, 32),
            "temperatura": (37.8, 39.4),
            "spo2": (86, 94),
        },
        (
            _e(
                "radiografia de tórax",
                ("consolidação em lobo inferior direito",),
                ("consolidação multilobar bilateral",),
            ),
            _e("ureia", ("38 mg/dL",), ("92 mg/dL",)),
            _HEMOGRAMA,
            _GASOMETRIA,
        ),
    ),
    Cenario(
        "hipoglicemia",
        ("hipoglicemia#1.1", "hipoglicemia#2.2", "hipoglicemia#2.3"),
        (50, 90),
        (
            "sudorese, tremor e confusão mental encontrados pela família",
            "sonolência excessiva após pular o almoço, em uso de insulina",
            "episódio de desmaio em casa com melhora parcial",
        ),
        ("diabetes mellitus tipo 2", "doença renal crônica estágio 4", "diabetes mellitus tipo 1"),
        ("insulina NPH", "glibenclamida", "insulina regular"),
        {
            "pa_sistolica": (110, 150),
            "pa_diastolica": (65, 90),
            "fc": (80, 115),
            "fr": (14, 20),
            "temperatura": (35.8, 36.8),
            "spo2": (95, 99),
            "glicemia_capilar": (32, 64),
        },
        (
            _e("glicemia sérica", ("118 mg/dL após correção",), ("38 mg/dL",)),
            _CREATININA,
            _POTASSIO,
        ),
    ),
    Cenario(
        "cetoacidose",
        ("cetoacidose#2.1", "cetoacidose#3.2", "cetoacidose#3.3"),
        (18, 50),
        (
            "náuseas, vômitos, dor abdominal e muita sede há 2 dias",
            "respiração rápida e profunda com sonolência, diabético em uso de insulina",
            "perda de peso, poliúria e vômitos há 3 dias",
        ),
        ("diabetes mellitus tipo 1", "hipotireoidismo"),
        ("insulina glargina", "insulina lispro", "levotiroxina"),
        {
            "pa_sistolica": (92, 120),
            "pa_diastolica": (55, 75),
            "fc": (105, 130),
            "fr": (24, 32),
            "temperatura": (36.2, 37.6),
            "spo2": (95, 99),
            "glicemia_capilar": (310, 560),
        },
        (
            _e("gasometria venosa", ("pH 7,32, HCO3 19 mEq/L",), ("pH 7,08, HCO3 7 mEq/L",)),
            _e("cetonemia", ("positiva (+)",), ("positiva (+++)",)),
            _POTASSIO,
            _CREATININA,
        ),
    ),
    Cenario(
        "crise-hipertensiva",
        ("crise-hipertensiva#1.2", "crise-hipertensiva#2.1", "crise-hipertensiva#3.2"),
        (45, 85),
        (
            "cefaleia intensa e visão turva com pressão muito alta",
            "pressão alta medida na farmácia, sem outros sintomas, sem tomar remédios há 1 semana",
            "dor de cabeça e tontura com pressão de 210/120",
        ),
        ("hipertensão arterial", "doença renal crônica estágio 3", "obesidade"),
        ("losartana", "hidroclorotiazida", "anlodipino"),
        {
            "pa_sistolica": (182, 230),
            "pa_diastolica": (112, 135),
            "fc": (70, 105),
            "fr": (14, 22),
            "temperatura": (36.0, 37.0),
            "spo2": (94, 99),
        },
        (
            _e("creatinina", ("1,0 mg/dL",), ("2,9 mg/dL (basal 1,1 mg/dL)",)),
            _e("urina tipo 1", ("sem alterações",), ("proteinúria +++ e hematúria",)),
            _ECG,
        ),
    ),
    Cenario(
        "insuficiencia-cardiaca",
        ("insuficiencia-cardiaca#1.1", "insuficiencia-cardiaca#2.1", "insuficiencia-cardiaca#2.2"),
        (55, 90),
        (
            "falta de ar ao deitar e inchaço nas pernas há 1 semana",
            "cansaço aos pequenos esforços e ganho de peso de 4 kg",
            "falta de ar súbita durante a noite com tosse",
        ),
        (
            "insuficiência cardíaca",
            "fibrilação atrial",
            "hipertensão arterial",
            "doença renal crônica estágio 3",
        ),
        ("furosemida", "carvedilol", "espironolactona", "sacubitril com valsartana"),
        {
            "pa_sistolica": (85, 160),
            "pa_diastolica": (50, 95),
            "fc": (85, 125),
            "fr": (22, 32),
            "temperatura": (36.0, 37.0),
            "spo2": (85, 94),
        },
        (_e("NT-proBNP", ("890 pg/mL",), ("12.400 pg/mL",)), _RX_TORAX, _POTASSIO, _CREATININA),
    ),
    Cenario(
        "dpoc",
        ("dpoc#1.2", "dpoc#2.1", "dpoc#2.4"),
        (55, 85),
        (
            "piora da falta de ar e escarro esverdeado há 3 dias",
            "chiado no peito e cansaço maior que o habitual",
            "falta de ar intensa com sonolência",
        ),
        ("doença pulmonar obstrutiva crônica", "tabagismo", "hipertensão arterial"),
        ("tiotrópio", "formoterol com budesonida", "losartana"),
        {
            "pa_sistolica": (110, 160),
            "pa_diastolica": (65, 95),
            "fc": (90, 125),
            "fr": (22, 34),
            "temperatura": (36.4, 38.4),
            "spo2": (82, 91),
        },
        (_GASOMETRIA, _RX_TORAX, _HEMOGRAMA),
    ),
    Cenario(
        "asma",
        ("asma#1.1", "asma#2.1", "asma#2.2"),
        (18, 55),
        (
            "falta de ar e chiado que não melhoram com a bombinha",
            "crise de falta de ar após resfriado, falando frases curtas",
            "aperto no peito e tosse seca à noite com falta de ar",
        ),
        ("asma", "rinite alérgica", "obesidade"),
        ("salbutamol", "budesonida inalatória", "formoterol com budesonida"),
        {
            "pa_sistolica": (110, 145),
            "pa_diastolica": (65, 90),
            "fc": (95, 130),
            "fr": (24, 34),
            "temperatura": (36.2, 37.4),
            "spo2": (86, 94),
        },
        (
            _e(
                "pico de fluxo expiratório",
                ("320 L/min (65% do previsto)",),
                ("140 L/min (30% do previsto)",),
            ),
            _GASOMETRIA,
        ),
    ),
    Cenario(
        "tep",
        ("tep#1.2", "tep#2.2", "tep#3.1"),
        (30, 80),
        (
            "falta de ar súbita e dor ao respirar, 10 dias após cirurgia de quadril",
            "dor torácica pleurítica e taquicardia em paciente com câncer",
            "desmaio e falta de ar súbita após viagem longa",
        ),
        ("câncer ativo", "trombose venosa prévia", "obesidade"),
        ("anticoncepcional oral", "tamoxifeno"),
        {
            "pa_sistolica": (85, 140),
            "pa_diastolica": (50, 85),
            "fc": (100, 130),
            "fr": (22, 30),
            "temperatura": (36.4, 37.8),
            "spo2": (85, 93),
        },
        (
            _e("D-dímero", ("380 ng/mL",), ("4.800 ng/mL",)),
            _e(
                "angiotomografia de tórax",
                ("sem falhas de enchimento",),
                ("falha de enchimento em artérias pulmonares bilaterais",),
            ),
            _e("troponina de alta sensibilidade", ("10 ng/L",), ("210 ng/L",)),
        ),
    ),
    Cenario(
        "lesao-renal-aguda",
        ("lesao-renal-aguda#1.1", "lesao-renal-aguda#2.1", "lesao-renal-aguda#2.2"),
        (50, 90),
        (
            "diminuição da urina e inchaço há 3 dias após uso de anti-inflamatório",
            "fraqueza e náuseas com urina escassa",
            "vômitos e diarreia há 4 dias com tontura ao levantar",
        ),
        ("doença renal crônica estágio 3", "hipertensão arterial", "diabetes mellitus tipo 2"),
        ("losartana", "metformina", "ibuprofeno", "espironolactona"),
        {
            "pa_sistolica": (88, 150),
            "pa_diastolica": (50, 90),
            "fc": (75, 115),
            "fr": (16, 24),
            "temperatura": (36.0, 37.4),
            "spo2": (93, 98),
        },
        (
            _CREATININA,
            _POTASSIO,
            _e("ureia", ("42 mg/dL",), ("188 mg/dL",)),
            _e("ultrassonografia de vias urinárias", ("rins de tamanho normal, sem hidronefrose",)),
        ),
    ),
    Cenario(
        "hemorragia-digestiva",
        ("hemorragia-digestiva#1.2", "hemorragia-digestiva#2.1", "hemorragia-digestiva#2.2"),
        (40, 85),
        (
            "vômitos com sangue e fezes escuras desde ontem",
            "fezes pretas e tontura ao levantar há 2 dias",
            "vômito em borra de café e fraqueza, em uso de anti-inflamatório",
        ),
        ("cirrose hepática", "úlcera péptica prévia", "doença arterial coronariana"),
        ("propranolol", "ácido acetilsalicílico", "omeprazol"),
        {
            "pa_sistolica": (80, 115),
            "pa_diastolica": (45, 70),
            "fc": (100, 130),
            "fr": (18, 26),
            "temperatura": (35.8, 36.8),
            "spo2": (93, 98),
        },
        (
            _e("hemoglobina", ("11,8 g/dL",), ("6,4 g/dL",)),
            _e("tipagem sanguínea e prova cruzada", ("O positivo, prova cruzada compatível",)),
            _e("coagulograma", ("TP com RNI 1,2",), ("TP com RNI 2,8",)),
            _e("ureia", ("40 mg/dL",), ("118 mg/dL",)),
        ),
    ),
    Cenario(
        "anafilaxia",
        ("anafilaxia#1.1", "anafilaxia#2.1", "anafilaxia#2.2"),
        (18, 70),
        (
            "placas vermelhas pelo corpo, inchaço nos lábios e falta de ar após comer camarão",
            "coceira, falta de ar e queda de pressão minutos após antibiótico",
            "inchaço na garganta e chiado após picada de abelha",
        ),
        ("asma", "rinite alérgica"),
        ("salbutamol", "loratadina"),
        {
            "pa_sistolica": (70, 100),
            "pa_diastolica": (40, 65),
            "fc": (110, 135),
            "fr": (22, 32),
            "temperatura": (36.2, 37.2),
            "spo2": (85, 94),
        },
        (_e("triptase sérica", ("6 ng/mL",), ("38 ng/mL",)), _HEMOGRAMA),
    ),
    Cenario(
        "deterioracao-clinica",
        ("deterioracao-clinica#1.1", "deterioracao-clinica#1.3", "deterioracao-clinica#3.1"),
        (60, 92),
        (
            "internado no 3º dia pós-operatório, agora sonolento e com falta de ar",
            "paciente da enfermaria com queda da saturação durante a madrugada",
            "piora do estado geral e pressão baixa na reavaliação da enfermagem",
        ),
        ("hipertensão arterial", "doença pulmonar obstrutiva crônica", "insuficiência cardíaca"),
        ("losartana", "furosemida", "enoxaparina"),
        {
            "pa_sistolica": (82, 110),
            "pa_diastolica": (45, 70),
            "fc": (100, 130),
            "fr": (22, 30),
            "temperatura": (35.4, 38.6),
            "spo2": (84, 92),
            "glicemia_capilar": (90, 280),
        },
        (_e("lactato", ("1,7 mmol/L",), ("4,4 mmol/L",)), _GASOMETRIA, _HEMOGRAMA),
    ),
)

ALERGIAS = (
    "dipirona",
    "penicilina",
    "sulfa",
    "contraste iodado",
    "ácido acetilsalicílico",
    "látex",
    "ibuprofeno",
    "cefalosporinas",
)

# ---------------------------------------------------------------- identidade falsa

NOMES_F = (
    "Maria",
    "Ana",
    "Francisca",
    "Antônia",
    "Adriana",
    "Juliana",
    "Márcia",
    "Fernanda",
    "Patrícia",
    "Aline",
    "Sandra",
    "Camila",
    "Amanda",
    "Bruna",
    "Jéssica",
    "Letícia",
)
NOMES_M = (
    "José",
    "João",
    "Antônio",
    "Francisco",
    "Carlos",
    "Paulo",
    "Pedro",
    "Lucas",
    "Luiz",
    "Marcos",
    "Gabriel",
    "Rafael",
    "Daniel",
    "Marcelo",
    "Bruno",
    "Eduardo",
)
# Nenhum nome pode ser palavra comum do texto clínico ("Dias" casaria com "há 2 dias").
SOBRENOMES = (
    "Silva",
    "Santos",
    "Oliveira",
    "Souza",
    "Rodrigues",
    "Ferreira",
    "Alves",
    "Pereira",
    "Lima",
    "Gomes",
    "Costa",
    "Ribeiro",
    "Martins",
    "Carvalho",
    "Almeida",
    "Lopes",
    "Soares",
    "Fernandes",
    "Vieira",
    "Barbosa",
    "Rocha",
    "Moreira",
    "Nascimento",
    "Andrade",
)
RUAS = (
    "Rua das Acácias",
    "Avenida dos Ipês",
    "Rua do Limoeiro",
    "Travessa das Palmeiras",
    "Rua Sete de Setembro",
    "Avenida Central",
    "Rua dos Girassóis",
    "Alameda das Orquídeas",
)
BAIRROS = ("Jardim Primavera", "Vila Nova", "Centro", "Parque das Flores", "Bela Vista")
PARENTESCOS_F = ("filha", "esposa", "irmã", "neta", "sobrinha")
PARENTESCOS_M = ("filho", "marido", "irmão", "neto", "sobrinho")


def _cpf_falso(rng: random.Random) -> str:
    """CPF com formato válido e dígitos verificadores **errados** de propósito."""
    base = [rng.randrange(10) for _ in range(9)]
    if len(set(base)) == 1:
        base[0] = (base[0] + 1) % 10
    d1 = (sum(n * p for n, p in zip(base, range(10, 1, -1), strict=True)) * 10) % 11 % 10
    d2 = (sum(n * p for n, p in zip([*base, d1], range(11, 1, -1), strict=True)) * 10) % 11 % 10
    errado1, errado2 = (d1 + 1) % 10, (d2 + 3) % 10
    s = "".join(map(str, base))
    return f"{s[:3]}.{s[3:6]}.{s[6:]}-{errado1}{errado2}"


def cpf_valido(cpf: str) -> bool:
    """Confere os dígitos verificadores de um CPF (para provar que os falsos são inválidos)."""
    n = [int(c) for c in cpf if c.isdigit()]
    if len(n) != 11 or len(set(n)) == 1:
        return False
    d1 = (sum(a * p for a, p in zip(n[:9], range(10, 1, -1), strict=True)) * 10) % 11 % 10
    d2 = (sum(a * p for a, p in zip(n[:10], range(11, 1, -1), strict=True)) * 10) % 11 % 10
    return n[9] == d1 and n[10] == d2


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


# ---------------------------------------------------------------- prontuário bruto


@dataclass
class ExameBruto:
    tipo: str
    status: str
    resultado: str | None
    solicitado_em: str
    resultado_em: str | None


@dataclass
class ProntuarioBruto:
    """Registro como viria do sistema do hospital, antes da anonimização."""

    atendimento: str
    nome: str
    cpf: str
    data_nascimento: str
    telefone: str
    email: str
    endereco: str
    contato_nome: str
    sexo: str
    admissao: str
    cenario: str
    queixa: str
    comorbidades: list[str]
    alergias: list[str]
    medicamentos_em_uso: list[str]
    sinais_vitais: dict[str, float | int | str] | None
    exames: list[ExameBruto] = field(default_factory=list)
    anotacao: str = ""


def _vitais(
    rng: random.Random, cenario: Cenario, aferido: datetime
) -> dict[str, float | int | str]:
    v: dict[str, float | int | str] = {}
    for campo, (lo, hi) in cenario.vitais.items():
        if campo == "glicemia_capilar" and rng.random() < 0.3:
            continue  # nem toda aferição tem glicemia
        v[campo] = (
            round(rng.uniform(lo, hi), 1)
            if campo == "temperatura"
            else rng.randint(int(lo), int(hi))
        )
    if "pa_sistolica" in v and "pa_diastolica" in v and v["pa_diastolica"] >= v["pa_sistolica"]:
        v["pa_diastolica"] = int(v["pa_sistolica"]) - 25
    v["aferido_em"] = aferido.isoformat()
    return v


def _exames(rng: random.Random, cenario: Cenario, admissao: datetime) -> list[ExameBruto]:
    exames = []
    for ex in cenario.exames:
        solicitado = admissao + timedelta(minutes=rng.randint(10, 40))
        sorteio = rng.random()
        if sorteio < 0.35:
            exames.append(ExameBruto(ex.tipo, "pendente", None, solicitado.isoformat(), None))
            continue
        resultado_em = solicitado + timedelta(minutes=rng.randint(30, 240))
        if ex.criticos and sorteio > 0.7:
            status, texto = "critico", rng.choice(ex.criticos)
        else:
            status, texto = "resultado", rng.choice(ex.normais)
        exames.append(
            ExameBruto(ex.tipo, status, texto, solicitado.isoformat(), resultado_em.isoformat())
        )
    return exames


def _escolher(rng: random.Random, opcoes: tuple[str, ...], maximo: int) -> list[str]:
    k = rng.randint(0, min(maximo, len(opcoes)))
    return sorted(rng.sample(opcoes, k), key=opcoes.index)


def gerar_prontuarios_brutos(n: int = 50, seed: int = 42) -> list[ProntuarioBruto]:
    """``n`` prontuários; os cenários se alternam (cada protocolo tem 3 ou 4 pacientes)."""
    rng = random.Random(seed)
    brutos: list[ProntuarioBruto] = []
    for i in range(n):
        cenario = CENARIOS[i % len(CENARIOS)]
        sexo = rng.choice(cenario.sexos)
        primeiro = rng.choice(NOMES_F if sexo == "F" else NOMES_M)
        sobrenomes = rng.sample(SOBRENOMES, 2)
        nome = f"{primeiro} {sobrenomes[0]} {sobrenomes[1]}"
        admissao = INICIO + timedelta(days=rng.randint(0, 9), minutes=rng.randint(0, 14 * 60))
        idade = rng.randint(*cenario.idade)
        nascimento = date(admissao.year - idade, rng.randint(1, 12), rng.randint(1, 28))
        if (nascimento.month, nascimento.day) > (admissao.month, admissao.day):
            nascimento = nascimento.replace(year=nascimento.year - 1)  # mantém a idade sorteada
        nome_contato = rng.choice(NOMES_F + NOMES_M)
        contato = f"{nome_contato} {sobrenomes[rng.randrange(2)]}"
        telefone = f"(00) 9{rng.randint(1000, 9999)}-{rng.randint(1000, 9999)}"
        email = _sem_acento(f"{primeiro}.{sobrenomes[0]}{rng.randint(10, 99)}").lower()
        endereco = f"{rng.choice(RUAS)}, {rng.randint(10, 1999)}, {rng.choice(BAIRROS)}"
        atendimento = f"AT-2026-{rng.randint(100000, 999999)}"
        cpf = _cpf_falso(rng)
        alergias = _escolher(rng, ALERGIAS, 1) if rng.random() < 0.5 else []
        aferido = admissao + timedelta(minutes=rng.randint(5, 20))
        sem_vitais = rng.random() < 0.06
        parentesco = rng.choice(PARENTESCOS_F if nome_contato in NOMES_F else PARENTESCOS_M)
        brutos.append(
            ProntuarioBruto(
                atendimento=atendimento,
                nome=nome,
                cpf=cpf,
                data_nascimento=nascimento.isoformat(),
                telefone=telefone,
                email=f"{email}@exemplo.invalid",
                endereco=f"{endereco}, Cidade Fictícia",
                contato_nome=contato,
                sexo=sexo,
                admissao=admissao.isoformat(),
                cenario=cenario.protocolo,
                queixa=rng.choice(cenario.queixas),
                comorbidades=_escolher(rng, cenario.comorbidades, 2),
                alergias=alergias,
                medicamentos_em_uso=_escolher(rng, cenario.medicamentos, 2),
                sinais_vitais=None if sem_vitais else _vitais(rng, cenario, aferido),
                exames=_exames(rng, cenario, admissao),
                anotacao=(
                    f"{nome}, CPF {cpf}, nascido(a) em {nascimento.strftime('%d/%m/%Y')}, "
                    f"admitido(a) pelo atendimento {atendimento}. Acompanhante: {contato} "
                    f"({parentesco}), telefone {telefone}, e-mail {email}@exemplo.invalid. "
                    f"Reside em {endereco}, Cidade Fictícia. Relata: {rng.choice(cenario.queixas)}."
                ),
            )
        )
    brutos.sort(key=lambda b: b.admissao)
    return brutos
