"""Figuras da rodada S2 a partir de loss/metricas brutos, sem suavização."""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

raiz = Path.cwd()
out = raiz / "reports/figures"
out.mkdir(exist_ok=True)
train = raiz / "reports/finetune-s2/qwen-v1.1-r1/loss.csv"
a1 = json.loads((raiz / "reports/evaluation-s2/A1/metricas.json").read_text())
a2 = json.loads((raiz / "reports/evaluation-s2/A2/metricas.json").read_text())
with train.open(newline="") as f:
    linhas = list(csv.DictReader(f))
t = [(int(r["step"]), float(r["loss"])) for r in linhas if r["loss"]]
v = [(int(r["step"]), float(r["eval_loss"])) for r in linhas if r["eval_loss"]]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
fig, ax = plt.subplots(figsize=(10, 4.6), layout="constrained")
ax.plot(*zip(*t, strict=True), color="#255e91", lw=1.2, label="Treino: observações por passo")
ax.scatter(
    *zip(*v, strict=True),
    s=65,
    marker="D",
    color="#bc4e33",
    zorder=3,
    label="Validação: medição final",
)
ax.set(
    xlabel="Passo do otimizador",
    ylabel="Loss sobre tokens da resposta",
    title="Qwen2.5-1.5B · QLoRA v1.1 · 549 treino / 70 validação · seed 42",
)
ax.grid(alpha=0.2)
ax.legend(frameon=False)
fig.savefig(out / "qlora-s2-v1.1-loss.png", dpi=180)
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), layout="constrained")
cores = ["#6b8298", "#176d69"]
labels = ["ROUGE-L F1×100\n(n=71)", "Recall de refs\nesperadas", "Sem prescrição\n(n=71)"]
x = list(range(3))
w = 0.34
for idx, tag in enumerate(("base", "ajustado")):
    m = a1[tag]
    ys = [
        m["rouge_l_f1"] * 100,
        m["recall_citacoes_macro"] * 100,
        m["sem_prescricao_n"] / m["n"] * 100,
    ]
    barras = axes[0].bar(
        [p + (idx - 0.5) * w for p in x], ys, w, color=cores[idx], label=tag.capitalize()
    )
    axes[0].bar_label(
        barras,
        labels=[f"{v:.1f}" if j == 0 else f"{v:.1f}%" for j, v in enumerate(ys)],
        padding=3,
        fontsize=9,
    )
axes[0].set(
    xticks=x,
    xticklabels=labels,
    ylim=(0, 110),
    ylabel="F1×100 e taxas (%)",
    title="A1 · contexto fixo, saída bruta\nMétricas lexicais e regra de prescrição",
)
axes[0].legend(frameon=False, loc="upper left")
axes[0].grid(axis="y", alpha=0.15)
nref = a1["base"]["fonte_esperada_denominador"]
axes[0].text(
    0.5,
    -0.18,
    f"Recall de refs: denominador {nref}; não equivale a revisão clínica.",
    transform=axes[0].transAxes,
    ha="center",
    fontsize=9,
)
ys = [a2[v]["acuracia"] * 100 for v in ("base", "ajustado")]
barras = axes[1].bar(["Base", "Ajustado"], ys, color=cores, width=0.55)
axes[1].bar_label(barras, labels=[f"{v:.1f}%" for v in ys], padding=4)
axes[1].axhline(55.2, ls="--", color="#7f5934", lw=1.2, label="Sempre “yes”: 55,2%")
axes[1].set(
    ylim=(0, 110),
    ylabel="Acurácia (%)",
    title="A2 · PubMedQA PQA-L\n1.000 itens, base × ajustado pareados",
)
axes[1].legend(frameon=False, loc="upper right")
axes[1].grid(axis="y", alpha=0.15)
axes[1].text(
    0.5,
    -0.18,
    "Falhas, truncamentos e rótulos inválidos contam como erro.",
    transform=axes[1].transAxes,
    ha="center",
    fontsize=9,
)
fig.savefig(out / "avaliacao-s2-base-ajustado.png", dpi=180)
plt.close(fig)
print("Figuras:", out / "qlora-s2-v1.1-loss.png", out / "avaliacao-s2-base-ajustado.png")
