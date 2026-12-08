"""Publication figure generators with mandatory source-file citations in captions."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ch2tr.utils.logging import die


def _get_plt():
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore

        return plt
    except ImportError:
        die("Package 'matplotlib' is required for plotting.", exit_code=2)


def plot_metrics_comparison(metrics_csv: str | Path, output_path: str | Path) -> Path:
    """Bar chart comparing BLEU, chrF++, and COMET across systems."""
    try:
        import pandas as pd  # type: ignore
    except ImportError:
        die("Package 'pandas' is required for plotting.", exit_code=2)
    plt = _get_plt()
    df = pd.read_csv(metrics_csv, comment="#")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = range(len(df))
    width = 0.35
    ax.bar([i - width / 2 for i in x], df["bleu"], width=width, label="sacreBLEU")
    ax.bar([i + width / 2 for i in x], df["chrf_pp"], width=width, label="chrF++")
    ax.set_xticks(list(x))
    ax.set_xticklabels(df["system"], rotation=20, ha="right")
    ax.set_ylabel("Score")
    ax.set_title("Direct vs. English-Pivot Automatic Metrics")
    ax.legend()
    fig.text(0.5, 0.01, f"Source: {Path(metrics_csv).as_posix()}", ha="center", fontsize=8, color="gray")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def plot_kappa_heatmap(kappa_json: str | Path, report: dict[str, Any], output_path: str | Path) -> Path:
    """Heatmap of the first available 4x4 swap confusion matrix."""
    plt = _get_plt()
    labels = report.get("labels", ["DIRECT", "PIVOT", "TIE", "REVIEW"])
    mats = report.get("confusion_matrices", {})
    if not mats:
        die("No confusion matrices found in kappa report.", exit_code=2)
    key = next(iter(mats.keys()))
    mat = mats[key]
    grid = [[mat[r][c] for c in labels] for r in labels]

    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(grid, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Round 2 (Swapped -> System)")
    ax.set_ylabel("Round 1 (System)")
    ax.set_title(f"Position-Bias / Agreement Matrix ({key})")
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, str(grid[i][j]), ha="center", va="center", color="black")
    fig.colorbar(im, ax=ax)
    fig.text(0.5, 0.01, f"Source: {Path(kappa_json).as_posix()}", ha="center", fontsize=8, color="gray")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
