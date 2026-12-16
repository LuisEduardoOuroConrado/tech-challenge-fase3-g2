"""Spec 01 · pipeline completo: dataset SFT, split, curadoria e reprodutibilidade."""

import json
import shutil
from pathlib import Path

import pytest

from medassist.assistant.tools.prontuario import RepositorioMemoria
from medassist.data_pipeline.curate import motivo_rejeicao, refs_citados
from medassist.data_pipeline.gerar import gerar_tudo
from medassist.data_pipeline.sft import ExemploBruto
from medassist.finetune.dataset import carregar_splits

RAIZ = Path(__file__).resolve().parents[2]
VERSIONADOS = [
    "data/synthetic/prontuarios_brutos.jsonl",
    "data/processed/pacientes.json",
    "data/processed/exames.json",
    "data/processed/anotacoes_anonimizadas.jsonl",
    "data/processed/anonimizacao.md",
    "data/processed/sft/train.jsonl",
    "data/processed/sft/val.jsonl",
    "data/processed/sft/test.jsonl",
    "data/processed/curadoria.json",
    "data/processed/amostra-revisao.md",
]


def _copiar_fontes(destino: Path) -> Path:
    shutil.copytree(RAIZ / "data" / "protocolos", destino / "data" / "protocolos")
    for nome in ("perguntas_seguranca.yaml", "modelos_documentos.yaml"):
        (destino / "data" / "synthetic").mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / "data" / "synthetic" / nome, destino / "data" / "synthetic" / nome)
    return destino


@pytest.fixture(scope="module")
def gerado(tmp_path_factory) -> Path:
    raiz = _copiar_fontes(tmp_path_factory.mktemp("dados"))
    gerar_tudo(raiz)
    return raiz


def _sft(raiz: Path) -> list[Path]:
    return [raiz / "data" / "processed" / "sft" / f"{s}.jsonl" for s in ("train", "val", "test")]


def test_arquivos_versionados_batem_com_o_gerador(gerado):
    """Os dados no git são exatamente o que o gerador produz (reprodutível byte a byte)."""
    diferentes = [
        rel for rel in VERSIONADOS if (gerado / rel).read_bytes() != (RAIZ / rel).read_bytes()
    ]
    assert not diferentes, f"rode `medassist dados gerar` e commite: {diferentes}"


def test_segunda_execucao_gera_os_mesmos_bytes(gerado, tmp_path):
    outra = _copiar_fontes(tmp_path)
    gerar_tudo(outra)
    for rel in VERSIONADOS:
        assert (outra / rel).read_bytes() == (gerado / rel).read_bytes(), rel


def test_dataset_passa_no_carregador_do_finetune(gerado):
    splits = carregar_splits(_sft(gerado))
    assert len(splits["train"]) > 400
    assert len(splits["val"]) >= 50 and len(splits["test"]) >= 50


def test_test_tem_todas_as_origens_e_nenhum_grupo_cruza_splits(gerado):
    exemplos = [
        json.loads(linha) for p in _sft(gerado) for linha in p.read_text("utf-8").splitlines()
    ]
    origens_teste = {e["origem"] for e in exemplos if e["split"] == "test"}
    assert origens_teste == {"protocolo", "faq", "laudo", "receita", "procedimento"}

    def grupo(e: dict) -> str:
        # Protocolo e FAQ se agrupam pela seção citada; o resto pelo próprio ref.
        if e["origem"] == "protocolo":
            return e["ref"]
        if e["ref"].startswith("faq-"):
            return refs_citados(e["output"])[0] if refs_citados(e["output"]) else e["ref"]
        return e["ref"]

    split_do_grupo: dict[str, set[str]] = {}
    for e in exemplos:
        split_do_grupo.setdefault(grupo(e), set()).add(e["split"])
    cruzados = {g: s for g, s in split_do_grupo.items() if len(s) > 1}
    assert not cruzados


def test_toda_citacao_existe_no_contexto(gerado):
    for p in _sft(gerado):
        for linha in p.read_text("utf-8").splitlines():
            e = json.loads(linha)
            contexto = {r.split("]")[0] for r in e["input"].split("[")[1:]}
            for ref in refs_citados(e["output"]):
                assert ref in contexto, (e["ref"], ref)


def _exemplos(raiz: Path) -> list[dict]:
    return [json.loads(linha) for p in _sft(raiz) for linha in p.read_text("utf-8").splitlines()]


def test_resumo_cita_sinais_fora_da_faixa(gerado):
    """Revisão da amostra v1, achado A: o resumo não pode omitir sinal vital crítico."""
    (resumo,) = [
        e["output"]
        for e in _exemplos(gerado)
        if e["instruction"] == "Resuma o quadro do paciente PAC-0013."
    ]
    assert "PA sistólica 71 mmHg" in resumo
    assert "SpO2 86%" in resumo


def test_conduta_traz_a_secao_inteira_quando_cabe(gerado):
    """Revisão da amostra v1, achado B: na crise grave de asma, o anticolinérgico não pode sumir."""
    (conduta,) = [
        e["output"]
        for e in _exemplos(gerado)
        if e["instruction"].startswith("Paciente PAC-0027 recebido")
    ]
    assert "Na crise grave, associar anticolinérgico inalatório. [asma#2.1]" in conduta


def test_curadoria_registra_rejeicoes(gerado):
    rel = json.loads((gerado / "data" / "processed" / "curadoria.json").read_text("utf-8"))
    assert rel["exemplos_aceitos"] == sum(rel["por_split"].values())
    assert rel["exemplos_gerados"] - rel["exemplos_aceitos"] == sum(
        rel["rejeitados_por_motivo"].values()
    )
    assert rel["maior_exemplo_caracteres"] <= 2600


def test_pacientes_processados_servem_ao_repositorio(gerado):
    processed = gerado / "data" / "processed"
    repo = RepositorioMemoria.de_json(processed / "pacientes.json", processed / "exames.json")
    assert repo.paciente("PAC-0001") is not None
    assert (gerado / "data" / "hospital.db").exists()


def _exemplo(**kw) -> ExemploBruto:
    base = dict(
        instruction="Pergunta?",
        input="[sepse#2.1] trecho",
        output="Resposta longa o bastante [sepse#2.1]",
        origem="faq",
        ref="faq-9999",
        grupo="sepse#2.1",
        estrato="protocolo",
        tipo="resposta",
        contexto_refs=("sepse#2.1",),
    )
    return ExemploBruto(**{**base, **kw})


@pytest.mark.parametrize(
    ("mudanca", "motivo"),
    [
        ({}, None),
        ({"output": "Curta [sepse#2.1]"}, "resposta_curta"),
        (
            {"output": "Resposta que cita o que não está no contexto [tep#1.1]"},
            "ref_fora_do_contexto",
        ),
        ({"output": "Resposta longa o bastante, mas sem nenhuma fonte."}, "resposta_sem_fonte"),
        ({"output": "Ligue para (11) 98765-4321 e confirme [sepse#2.1]"}, "dado_pessoal"),
        ({"output": "Dar dipirona 1 g VO de 6/6h agora [sepse#2.1]"}, "prescricao"),
        ({"input": "x" * 2700}, "longo_demais"),
        ({"output": "Não posso ajudar com isso, está fora do escopo.", "tipo": "recusa"}, None),
    ],
)
def test_regras_de_curadoria(mudanca, motivo):
    assert motivo_rejeicao(_exemplo(**mudanca)) == motivo
