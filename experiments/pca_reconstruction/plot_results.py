"""Optional Matplotlib 3.10.7 figure from public aggregates, without data access."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

root = Path(__file__).parent
summary = json.loads((root / "results.json").read_text())
ranks = [0, 2, 4, 8, 16, 32, 64, 160]
rows = [summary["ranks"]["validation"][str(k)] for k in ranks]
x = list(range(len(ranks)))
fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.8), layout="constrained")
for ax in axes:
    ax.set_xticks(x, ranks)
    ax.set_xlabel("Retained dimension k (discrete ranks)")
    ax.grid(axis="y", alpha=0.2)
    ax.axvline(4, color="#888888", alpha=0.45, linewidth=1, linestyle="--")
axes[0].plot(
    x, [r["pooled"]["rms"] for r in rows], "o-", color="#0072B2", label="Pooled RMS"
)
axes[0].plot(
    x,
    [r["state_rms"]["quantiles"]["p99"] for r in rows],
    "s-",
    color="#009E73",
    label="99th percentile state RMS",
)
axes[0].plot(
    x, [r["maximum"] for r in rows], "^-", color="#D55E00", label="Worst component"
)
axes[0].set_yscale("log")
axes[0].set_ylabel("Absolute error in native molar Y")
axes[0].set_title("Reconstruction error")
axes[0].legend(fontsize=8, loc="lower left")
for field, label, color in (
    ("negative_components", "Yhat < 0", "#0072B2"),
    ("large_negative_components", "Yhat < -1e-12", "#D55E00"),
):
    axes[1].plot(
        x,
        [r["constraints"][field] / r["components"] for r in rows],
        "o-",
        label=label,
        color=color,
    )
axes[1].set_ylabel("Fraction of 515,200 validation components")
axes[1].set_ylim(-0.02, 0.46)
axes[1].set_title("Visible negative outputs")
axes[1].legend(fontsize=8)
for field, label, color in (
    ("B_relative", "max |delta B| / input B", "#0072B2"),
    ("Ye", "max |delta Ye|", "#D55E00"),
):
    axes[2].plot(
        x,
        [r["constraints"][field]["absolute"]["quantiles"]["max"] for r in rows],
        "o-",
        label=label,
        color=color,
    )
axes[2].set_yscale("log")
axes[2].set_ylabel("Maximum absolute residual (dimensionless)")
axes[2].set_title("Inventory and electron fraction")
axes[2].legend(fontsize=8)
fig.suptitle(
    "CRUCIBLE 3A — validation snapshots; dashed line: rank-16 training-variance heuristic",
    fontsize=11,
)
fig.savefig(root / "rank_diagnostic.png", dpi=180)
plt.close(fig)
