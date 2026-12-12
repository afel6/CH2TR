"""Deterministic publication-quality figure generator for CH2TR Member 3 (Omar Alzyod).

Reads ONLY safe, text-free aggregate CSV/JSON artifacts under ``outputs/translations/``
and emits 14 academic figures (300 DPI PNG + vector SVG) into ``figures/member3/``.

Usage:
    python -m ch2tr.translation.make_m3_figures
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TRANSLATIONS_DIR = REPO_ROOT / "outputs" / "translations"
DEFAULT_FIGURES_DIR = REPO_ROOT / "figures" / "member3"

SYSTEM_ORDER = [
    "nllb_direct",
    "nllb_pivot",
    "m2m100_direct",
    "m2m100_pivot",
    "opus_pivot",
]

SYSTEM_LABELS = {
    "nllb_direct": "NLLB Direct",
    "nllb_pivot": "NLLB Pivot",
    "m2m100_direct": "M2M100 Direct",
    "m2m100_pivot": "M2M100 Pivot",
    "opus_pivot": "OPUS-MT Pivot",
}

# Colorblind-safe Okabe-Ito-inspired palette (consistent across all 12 figures)
SYSTEM_COLORS = {
    "nllb_direct": "#0072B2",    # Blue
    "nllb_pivot": "#56B4E9",     # Sky blue
    "m2m100_direct": "#E69F00",  # Orange
    "m2m100_pivot": "#D55E00",   # Vermilion
    "opus_pivot": "#009E73",     # Bluish green
}

# Verified NTREX-128 aggregate metrics from Raouf (afel6), PR #9
# (origin/results/nt-rex-128 @ fb6918e: results/ntrex128/metrics/ntrex_zh2tr_beam4.csv, n=1,997)
RAOUF_NTREX128_BEAM4 = {
    "nllb_direct": {"bleu": 7.8505, "chrf_pp": 35.8456},
    "nllb_pivot": {"bleu": 9.2026, "chrf_pp": 37.4562},
    "m2m100_direct": {"bleu": 8.2834, "chrf_pp": 36.2811},
    "m2m100_pivot": {"bleu": 7.6406, "chrf_pp": 35.1655},
    "opus_pivot": {"bleu": 10.4813, "chrf_pp": 38.8754},
}


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.28,
            "grid.linestyle": "--",
            "legend.frameon": True,
            "legend.framealpha": 0.92,
            "legend.edgecolor": "#CCCCCC",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "svg.hashsalt": "ch2tr_member3_v1",
        }
    )


def _load_metrics_csv(path: Path) -> list[dict[str, Any]]:
    lines = [
        ln
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    rows: list[dict[str, Any]] = []
    for row in csv.DictReader(lines):
        rows.append(
            {
                "system": row["system"],
                "num_beams": int(row["num_beams"]),
                "stratum": row["stratum"],
                "n": int(row["n"]),
                "bleu": float(row["bleu"]),
                "chrf_pp": float(row["chrf_pp"]),
            }
        )
    return rows


def _load_inventory(path: Path) -> dict[tuple[str, str, int], dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    by_key: dict[tuple[str, str, int], dict[str, Any]] = {}
    for run in data["runs"]:
        by_key[(run["system"], run["dataset_id"], int(run["num_beams"]))] = run
    return by_key


def _save_fig(fig: plt.Figure, out_dir: Path, stem: str) -> list[str]:
    png_path = out_dir / f"{stem}.png"
    svg_path = out_dir / f"{stem}.svg"
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight", metadata={"Date": None})
    # Normalize matplotlib SVG line endings and strip trailing whitespace on path coords.
    cleaned_svg = "\n".join(line.rstrip() for line in svg_path.read_text(encoding="utf-8").splitlines()) + "\n"
    svg_path.write_text(cleaned_svg, encoding="utf-8", newline="\n")
    plt.close(fig)
    return [png_path.name, svg_path.name]


def _fig01_official_bleu(dev_metrics: dict[str, dict[str, Any]], out_dir: Path) -> list[str]:
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]
    vals = [dev_metrics[s]["bleu"] for s in SYSTEM_ORDER]
    colors = [SYSTEM_COLORS[s] for s in SYSTEM_ORDER]

    bars = ax.bar(labels, vals, color=colors, edgecolor="#222222", linewidth=0.7, width=0.62)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.set_ylabel("sacreBLEU (tokenizer=13a)")
    ax.set_title("Official FLORES+ devtest_1012: Corpus sacreBLEU (zh -> tr, Beam=4)", pad=20)
    ax.text(
        0.5,
        1.01,
        "Official Benchmark | n = 1,012 | FP32, batch_size=8, sacreBLEU 2.6.0, Python 3.12.10",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=8.8,
        color="#444444",
    )
    ax.set_axisbelow(True)
    for bar, val in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + 0.22,
            f"{val:.2f}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
        )
    return _save_fig(fig, out_dir, "01_official_flores_bleu")


def _fig02_official_chrfpp(dev_metrics: dict[str, dict[str, Any]], out_dir: Path) -> list[str]:
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]
    vals = [dev_metrics[s]["chrf_pp"] for s in SYSTEM_ORDER]
    colors = [SYSTEM_COLORS[s] for s in SYSTEM_ORDER]

    bars = ax.bar(labels, vals, color=colors, edgecolor="#222222", linewidth=0.7, width=0.62)
    ax.set_ylim(0, max(vals) * 1.16)
    ax.set_ylabel("chrF++ (word_order=2)")
    ax.set_title("Official FLORES+ devtest_1012: Corpus chrF++ (zh -> tr, Beam=4)", pad=20)
    ax.text(
        0.5,
        1.01,
        "Official Benchmark | n = 1,012 | FP32, batch_size=8, sacreBLEU 2.6.0, Python 3.12.10",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=8.8,
        color="#444444",
    )
    ax.set_axisbelow(True)
    for bar, val in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + 0.55,
            f"{val:.2f}",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
        )
    return _save_fig(fig, out_dir, "02_official_flores_chrfpp")


def _fig03_direct_vs_pivot(dev_metrics: dict[str, dict[str, Any]], out_dir: Path) -> list[str]:
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.8))
    families = ["NLLB-200-600M", "M2M100-418M"]
    x = np.arange(len(families))
    width = 0.34

    specs = [
        ("bleu", "sacreBLEU (13a)", 15.0, 0.28),
        ("chrf_pp", "chrF++ (word_order=2)", 48.0, 0.70),
    ]
    for ax, (metric, ylabel, ymax, dy) in zip(axes, specs):
        direct_vals = [dev_metrics["nllb_direct"][metric], dev_metrics["m2m100_direct"][metric]]
        pivot_vals = [dev_metrics["nllb_pivot"][metric], dev_metrics["m2m100_pivot"][metric]]

        b1 = ax.bar(
            x - width / 2,
            direct_vals,
            width,
            label="Direct (zh -> tr)",
            color=[SYSTEM_COLORS["nllb_direct"], SYSTEM_COLORS["m2m100_direct"]],
            edgecolor="#222222",
            linewidth=0.7,
        )
        b2 = ax.bar(
            x + width / 2,
            pivot_vals,
            width,
            label="English Pivot (zh -> en -> tr)",
            color=[SYSTEM_COLORS["nllb_pivot"], SYSTEM_COLORS["m2m100_pivot"]],
            edgecolor="#222222",
            linewidth=0.7,
            hatch="//",
        )
        ax.set_xticks(x)
        ax.set_xticklabels(families)
        ax.set_ylim(0, ymax)
        ax.set_ylabel(ylabel)
        ax.set_axisbelow(True)
        for bar, val in zip(list(b1) + list(b2), direct_vals + pivot_vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                val + dy,
                f"{val:.2f}",
                ha="center",
                va="bottom",
                fontsize=9.2,
                fontweight="bold",
            )
        # Annotate exact Pivot - Direct corpus delta
        for i in range(2):
            delta = pivot_vals[i] - direct_vals[i]
            top = max(direct_vals[i], pivot_vals[i]) + dy * 4.5
            sign_color = "#00703C" if delta > 0 else "#B00020"
            ax.text(
                x[i],
                top,
                f"Pivot - Direct: {delta:+.2f}",
                ha="center",
                va="bottom",
                fontsize=9.0,
                fontweight="bold",
                color=sign_color,
                bbox={"boxstyle": "round,pad=0.22", "facecolor": "#F8F8F8", "edgecolor": sign_color, "lw": 0.8},
            )
        ax.set_title(ylabel)

    direct_patch = mpatches.Patch(facecolor="#888888", edgecolor="#222222", label="Direct (zh -> tr)")
    pivot_patch = mpatches.Patch(facecolor="#CCCCCC", edgecolor="#222222", hatch="//", label="English Pivot (zh -> en -> tr)")
    fig.legend(handles=[direct_patch, pivot_patch], loc="upper center", ncol=2, bbox_to_anchor=(0.5, 0.94))
    fig.suptitle(
        "Model-Dependent Pivot Effect on Official FLORES+ devtest_1012 (n = 1,012, Beam=4)",
        fontsize=12.5,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.90])
    return _save_fig(fig, out_dir, "03_direct_vs_pivot_nllb_m2m100")


def _beam_line_chart(
    test300_grid: dict[tuple[str, int], dict[str, Any]],
    metric: str,
    ylabel: str,
    title: str,
    stem: str,
    out_dir: Path,
) -> list[str]:
    fig, ax = plt.subplots(figsize=(8.6, 5.1))
    beams = [1, 4, 8]
    x_pos = [0, 1, 2]

    ax.axvspan(1.5, 2.35, color="#FFF3E0", alpha=0.65, zorder=0)
    ax.axvline(1.5, color="#B26A00", linestyle=":", linewidth=1.2, zorder=1)

    for s in SYSTEM_ORDER:
        y_vals = [test300_grid[(s, b)][metric] for b in beams]
        col = SYSTEM_COLORS[s]
        lbl = SYSTEM_LABELS[s]
        # Official segment (beam 1 -> beam 4): solid line
        ax.plot(x_pos[:2], y_vals[:2], color=col, marker="o", linewidth=2.3, markersize=7, label=lbl, zorder=3)
        # Exploratory segment (beam 4 -> beam 8): dashed line with square marker
        ax.plot(x_pos[1:], y_vals[1:], color=col, linestyle="--", linewidth=2.0, zorder=3)
        ax.scatter([x_pos[2]], [y_vals[2]], color=col, marker="s", s=55, edgecolor="#222222", linewidth=0.7, zorder=4)

        for xi, yi in zip(x_pos, y_vals):
            offset = 0.22 if metric == "bleu" else 0.30
            if s == "m2m100_direct" and xi == 1 and metric == "bleu":
                offset = -0.42
            elif s == "nllb_pivot" and xi == 1 and metric == "bleu":
                offset = 0.28
            elif s == "m2m100_pivot" and xi == 0 and metric == "chrf_pp":
                offset = 0.35
            elif s == "nllb_pivot" and xi == 0 and metric == "chrf_pp":
                offset = -0.58
            ax.annotate(
                f"{yi:.2f}",
                (xi, yi),
                textcoords="offset points",
                xytext=(0, 7 if offset > 0 else -13),
                ha="center",
                fontsize=8.2,
                color=col,
                fontweight="bold",
            )

    ax.set_xticks(x_pos)
    ax.set_xticklabels(["Beam 1\n(Official Greedy)", "Beam 4\n(Official Protocol)", "Beam 8\n(Exploratory)"])
    ax.set_xlim(-0.25, 2.35)
    ymin, ymax = ax.get_ylim()
    ax.set_ylim(ymin - (ymax - ymin) * 0.12, ymax + (ymax - ymin) * 0.14)
    ax.text(1.92, ax.get_ylim()[1] * 0.985, "Exploratory\n(Outside Frozen Protocol)", ha="center", va="top", fontsize=8.5, color="#8A5000", fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.set_title(title, pad=20)
    ax.text(
        0.5,
        1.01,
        "test_300 FLORES+ Subset Only (n = 250; 50 unchecked diagnostics excluded) | Solid = Official, Dashed = Exploratory",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=8.4,
        color="#444444",
    )
    ax.legend(loc="lower right", ncol=2, fontsize=8.8)
    return _save_fig(fig, out_dir, stem)


def _fig06_latency(inv: dict[tuple[str, str, int], dict[str, Any]], out_dir: Path) -> list[str]:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.0), gridspec_kw={"width_ratios": [1.0, 1.45]})
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]
    x = np.arange(len(SYSTEM_ORDER))

    # Panel A: devtest_1012 beam=4
    ax = axes[0]
    dev_vals = [inv[(s, "devtest_1012", 4)]["mean_amortized_sec_per_sentence"] for s in SYSTEM_ORDER]
    colors = [SYSTEM_COLORS[s] for s in SYSTEM_ORDER]
    bars = ax.bar(x, dev_vals, color=colors, edgecolor="#222222", linewidth=0.7, width=0.62)
    bars[0].set_hatch("xxx")
    bars[0].set_edgecolor("#B00020")
    bars[0].set_linewidth(1.4)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=22, ha="right", fontsize=9)
    ax.set_ylim(0, max(dev_vals) * 1.24)
    ax.set_ylabel("Amortized Latency (sec / sentence)")
    ax.set_title("Official devtest_1012 (n = 1,012, Beam=4)")
    ax.set_axisbelow(True)
    for i, (bar, val) in enumerate(zip(bars, dev_vals)):
        ax.text(bar.get_x() + bar.get_width() / 2.0, val + 0.025, f"{val:.3f}s", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.annotate(
        "Confounded by GPU\nmemory pressure\n(24.6 GB reserved)",
        xy=(0, dev_vals[0]),
        xytext=(1.15, dev_vals[0] * 0.93),
        fontsize=8.2,
        color="#B00020",
        fontweight="bold",
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "#FFF0F0", "edgecolor": "#B00020", "lw": 0.9},
        arrowprops={"arrowstyle": "->", "color": "#B00020", "lw": 1.1},
    )

    # Panel B: test_300 beams 1, 4, 8
    ax2 = axes[1]
    w = 0.25
    b1 = [inv[(s, "test_300", 1)]["mean_amortized_sec_per_sentence"] for s in SYSTEM_ORDER]
    b4 = [inv[(s, "test_300", 4)]["mean_amortized_sec_per_sentence"] for s in SYSTEM_ORDER]
    b8 = [inv[(s, "test_300", 8)]["mean_amortized_sec_per_sentence"] for s in SYSTEM_ORDER]

    r1 = ax2.bar(x - w, b1, w, label="Beam 1 (Official)", color="#6BAED6", edgecolor="#222222", linewidth=0.6)
    r4 = ax2.bar(x, b4, w, label="Beam 4 (Official)", color="#2171B5", edgecolor="#222222", linewidth=0.6)
    r8 = ax2.bar(x + w, b8, w, label="Beam 8 (Exploratory)", color="#FD8D3C", edgecolor="#222222", linewidth=0.6, hatch="//")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, rotation=22, ha="right", fontsize=9)
    ax2.set_ylim(0, max(b8) * 1.35)
    ax2.set_ylabel("Amortized Latency (sec / sentence)")
    ax2.set_title("test_300 Ablation (All n = 300 Inputs, Post-Restart Allocator)")
    ax2.set_axisbelow(True)
    for bar_group in (r1, r4, r8):
        for bar in bar_group:
            v = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2.0, v + 0.012, f"{v:.2f}", ha="center", va="bottom", fontsize=7.6)
    ax2.legend(loc="upper right", fontsize=8.6)

    fig.suptitle(
        "RTX 3060 Inference Latency (FP32, Batch Size=8, Warm-Up=1 Batch, CUDA Synchronized)",
        fontsize=12,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    return _save_fig(fig, out_dir, "06_decoding_latency")


def _fig07_throughput(inv: dict[tuple[str, str, int], dict[str, Any]], out_dir: Path) -> list[str]:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.0), gridspec_kw={"width_ratios": [1.0, 1.45]})
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]
    x = np.arange(len(SYSTEM_ORDER))

    ax = axes[0]
    dev_vals = [inv[(s, "devtest_1012", 4)]["throughput_sentences_per_sec"] for s in SYSTEM_ORDER]
    colors = [SYSTEM_COLORS[s] for s in SYSTEM_ORDER]
    bars = ax.bar(x, dev_vals, color=colors, edgecolor="#222222", linewidth=0.7, width=0.62)
    bars[0].set_hatch("xxx")
    bars[0].set_edgecolor("#B00020")
    bars[0].set_linewidth(1.4)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=22, ha="right", fontsize=9)
    ax.set_ylim(0, max(dev_vals) * 1.20)
    ax.set_ylabel("Throughput (sentences / second)")
    ax.set_title("Official devtest_1012 (n = 1,012, Beam=4)")
    ax.set_axisbelow(True)
    for bar, val in zip(bars, dev_vals):
        ax.text(bar.get_x() + bar.get_width() / 2.0, val + 0.16, f"{val:.2f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.annotate(
        "Confounded by\nmemory pressure",
        xy=(0, dev_vals[0]),
        xytext=(0.45, 3.2),
        fontsize=8.2,
        color="#B00020",
        fontweight="bold",
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "#FFF0F0", "edgecolor": "#B00020", "lw": 0.9},
        arrowprops={"arrowstyle": "->", "color": "#B00020", "lw": 1.1},
    )

    ax2 = axes[1]
    w = 0.25
    b1 = [inv[(s, "test_300", 1)]["throughput_sentences_per_sec"] for s in SYSTEM_ORDER]
    b4 = [inv[(s, "test_300", 4)]["throughput_sentences_per_sec"] for s in SYSTEM_ORDER]
    b8 = [inv[(s, "test_300", 8)]["throughput_sentences_per_sec"] for s in SYSTEM_ORDER]

    r1 = ax2.bar(x - w, b1, w, label="Beam 1 (Official)", color="#74C476", edgecolor="#222222", linewidth=0.6)
    r4 = ax2.bar(x, b4, w, label="Beam 4 (Official)", color="#238B45", edgecolor="#222222", linewidth=0.6)
    r8 = ax2.bar(x + w, b8, w, label="Beam 8 (Exploratory)", color="#FD8D3C", edgecolor="#222222", linewidth=0.6, hatch="//")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, rotation=22, ha="right", fontsize=9)
    ax2.set_ylim(0, max(b1) * 1.18)
    ax2.set_ylabel("Throughput (sentences / second)")
    ax2.set_title("test_300 Ablation (All n = 300 Inputs)")
    ax2.set_axisbelow(True)
    for bar_group in (r1, r4, r8):
        for bar in bar_group:
            v = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2.0, v + 0.22, f"{v:.1f}", ha="center", va="bottom", fontsize=7.6)
    ax2.legend(loc="upper left", fontsize=8.6)

    fig.suptitle(
        "RTX 3060 Inference Throughput (FP32, Batch Size=8, Warm-Up=1 Batch)",
        fontsize=12,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    return _save_fig(fig, out_dir, "07_decoding_throughput")


def _fig08_vram(inv: dict[tuple[str, str, int], dict[str, Any]], out_dir: Path) -> list[str]:
    fig, ax = plt.subplots(figsize=(10.2, 5.2))
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]
    x = np.arange(len(SYSTEM_ORDER))
    w = 0.19

    d4 = [inv[(s, "devtest_1012", 4)]["peak_allocated_vram_mb"] for s in SYSTEM_ORDER]
    t1 = [inv[(s, "test_300", 1)]["peak_allocated_vram_mb"] for s in SYSTEM_ORDER]
    t4 = [inv[(s, "test_300", 4)]["peak_allocated_vram_mb"] for s in SYSTEM_ORDER]
    t8 = [inv[(s, "test_300", 8)]["peak_allocated_vram_mb"] for s in SYSTEM_ORDER]

    r0 = ax.bar(x - 1.5 * w, d4, w, label="devtest_1012 Beam 4 (Official, n=1,012)", color="#08519C", edgecolor="#222222", linewidth=0.6)
    r1 = ax.bar(x - 0.5 * w, t1, w, label="test_300 Beam 1 (Official, n=300)", color="#6BAED6", edgecolor="#222222", linewidth=0.6)
    r2 = ax.bar(x + 0.5 * w, t4, w, label="test_300 Beam 4 (Official, n=300)", color="#3182BD", edgecolor="#222222", linewidth=0.6)
    r3 = ax.bar(x + 1.5 * w, t8, w, label="test_300 Beam 8 (Exploratory, n=300)", color="#FD8D3C", edgecolor="#222222", linewidth=0.6, hatch="//")

    ax.axhline(12287.38, color="#B00020", linestyle="--", linewidth=1.2, label="RTX 3060 Dedicated VRAM (12,287 MiB)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 13400)
    ax.set_ylabel("Peak PyTorch Allocated VRAM (MiB)")
    ax.set_title("Peak PyTorch Allocated GPU Memory Across Systems and Decoding Configurations")
    ax.set_axisbelow(True)

    for grp in (r0, r1, r2, r3):
        for bar in grp:
            v = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2.0, v + 140, f"{v:.0f}", ha="center", va="bottom", fontsize=7.3, rotation=90)

    ax.text(
        0.01,
        0.84,
        "Note: Bars show PyTorch peak_allocated_mb (active tensors), NOT peak_reserved_mb.\n"
        "During the initial NLLB Direct devtest run, peak_reserved_mb spiked to 24,620 MiB\n"
        "(WDDM shared-memory spill) before restarting with expandable_segments:True.",
        transform=ax.transAxes,
        fontsize=8.3,
        color="#333333",
        bbox={"boxstyle": "round,pad=0.32", "facecolor": "#F9F9F9", "edgecolor": "#BBBBBB"},
    )
    ax.legend(loc="upper right", fontsize=8.3)
    return _save_fig(fig, out_dir, "08_peak_allocated_vram")


def _fig09_quality_vs_latency(
    test300_grid: dict[tuple[str, int], dict[str, Any]],
    inv: dict[tuple[str, str, int], dict[str, Any]],
    out_dir: Path,
) -> list[str]:
    fig, ax = plt.subplots(figsize=(9.2, 5.4))
    beam_markers = {1: ("o", "Beam 1 (Official Greedy)"), 4: ("D", "Beam 4 (Official)"), 8: ("s", "Beam 8 (Exploratory)")}

    points = []
    for s in SYSTEM_ORDER:
        col = SYSTEM_COLORS[s]
        xs, ys = [], []
        for b in (1, 4, 8):
            lat = inv[(s, "test_300", b)]["mean_amortized_sec_per_sentence"]
            chrf = test300_grid[(s, b)]["chrf_pp"]
            xs.append(lat)
            ys.append(chrf)
            points.append((lat, chrf, s, b))
            marker, _ = beam_markers[b]
            ax.scatter(
                [lat],
                [chrf],
                color=col,
                marker=marker,
                s=78,
                edgecolor="#111111",
                linewidth=0.85,
                zorder=4,
            )
        ax.plot(xs[:2], ys[:2], color=col, linewidth=1.5, alpha=0.8, zorder=2)
        ax.plot(xs[1:], ys[1:], color=col, linestyle="--", linewidth=1.4, alpha=0.8, zorder=2)

    # Highlight Pareto-optimal points (lower latency, higher chrF++)
    pareto = []
    for lat, chrf, s, b in sorted(points, key=lambda t: t[0]):
        if not pareto or chrf > pareto[-1][1]:
            pareto.append((lat, chrf, s, b))
    ax.plot(
        [p[0] for p in pareto],
        [p[1] for p in pareto],
        color="#222222",
        linestyle=":",
        linewidth=1.5,
        label="Empirical Pareto Frontier (OPUS-MT Pivot)",
        zorder=3,
    )

    # Key readable annotations
    ax.annotate(
        "OPUS-MT Beam 1\n(0.082 s/sent, 42.36 chrF++)",
        xy=(inv[("opus_pivot", "test_300", 1)]["mean_amortized_sec_per_sentence"], test300_grid[("opus_pivot", 1)]["chrf_pp"]),
        xytext=(0.15, 42.45),
        fontsize=8.3,
        fontweight="bold",
        color="#00664B",
        arrowprops={"arrowstyle": "->", "color": "#00664B", "lw": 0.9},
    )
    ax.annotate(
        "NLLB Direct Beam 8\n(0.582 s/sent, 37.68 chrF++,\n-0.76 vs Beam 4)",
        xy=(inv[("nllb_direct", "test_300", 8)]["mean_amortized_sec_per_sentence"], test300_grid[("nllb_direct", 8)]["chrf_pp"]),
        xytext=(0.37, 36.85),
        fontsize=8.1,
        color="#005082",
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "#F2F8FC", "edgecolor": "#0072B2", "lw": 0.8},
        arrowprops={"arrowstyle": "->", "color": "#0072B2", "lw": 0.9},
    )

    # Custom dual legends (systems + beam shapes)
    sys_handles = [
        mpatches.Patch(facecolor=SYSTEM_COLORS[s], edgecolor="#222222", label=SYSTEM_LABELS[s])
        for s in SYSTEM_ORDER
    ]
    beam_handles = [
        plt.Line2D([0], [0], marker=m, color="#555555", linestyle="None", markersize=7, markeredgecolor="#111111", label=lbl)
        for _, (m, lbl) in beam_markers.items()
    ]
    leg1 = ax.legend(handles=sys_handles, title="System", loc="upper left", bbox_to_anchor=(1.02, 1.0), fontsize=8.5, title_fontsize=8.8)
    ax.add_artist(leg1)
    ax.legend(handles=beam_handles, title="Decoding", loc="upper left", bbox_to_anchor=(1.02, 0.56), fontsize=8.5, title_fontsize=8.8)

    ax.set_xlabel("Amortized Inference Latency (sec / sentence, measured on all n = 300 test_300 inputs)")
    ax.set_ylabel("Corpus chrF++ (scored on n = 250 FLORES+ items only)")
    ax.set_title("Quality vs. Latency Trade-Off Across Systems and Beam Sizes (test_300)", pad=20)
    ax.text(
        0.5,
        1.01,
        "IMPORTANT: Latency covers all 300 ablation inputs (250 FLORES+ + 50 diag); chrF++ scores ONLY the 250 FLORES+ subset.",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=8.3,
        color="#444444",
    )
    ax.set_xlim(0.04, 0.64)
    ax.set_ylim(36.0, 43.8)
    return _save_fig(fig, out_dir, "09_quality_vs_latency_tradeoff")


def _fig10_max_token_flags(
    max_tok_data: dict[str, Any],
    out_dir: Path,
) -> list[str]:
    fig, ax = plt.subplots(figsize=(10.2, 5.2))
    runs_by_key = {
        (r["system"], r["dataset_id"], int(r["num_beams"])): r
        for r in max_tok_data["runs"]
    }
    flagged_specs = [
        ("NLLB Direct\ndevtest_1012\nBeam 4 (Official)", ("nllb_direct", "devtest_1012", 4)),
        ("NLLB Direct\ntest_300\nBeam 1 (Official)", ("nllb_direct", "test_300", 1)),
        ("NLLB Pivot\ntest_300\nBeam 1 (Official)", ("nllb_pivot", "test_300", 1)),
        ("NLLB Direct\ntest_300\nBeam 8 (Exploratory)", ("nllb_direct", "test_300", 8)),
    ]
    x = np.arange(len(flagged_specs))
    w = 0.25

    manifest_hits = []
    retok_long = []
    affected_batches = []
    hop_notes = []
    for _, key in flagged_specs:
        r = runs_by_key[key]
        manifest_hits.append(int(r["manifest_output_max_token_hits"]))
        f_long = int(r["final_hypothesis_stats"]["count_tok_ge_508"])
        f_bat = int(r["final_hypothesis_stats"]["batches_of_bs_with_tok_ge_508"])
        i_stats = r.get("intermediate_en_stats")
        i_long = int(i_stats["count_tok_ge_508"]) if i_stats else 0
        i_bat = int(i_stats["batches_of_bs_with_tok_ge_508"]) if i_stats else 0
        retok_long.append(f_long + i_long)
        affected_batches.append(f_bat + i_bat)
        hop_notes.append("1+1" if i_long > 0 else f"{f_long}")

    b1 = ax.bar(
        x - w,
        manifest_hits,
        w,
        label="Historical Manifest Counter (output_max_token_hits)",
        color="#D55E00",
        edgecolor="#222222",
        linewidth=0.7,
    )
    b2 = ax.bar(
        x,
        retok_long,
        w,
        label="Retokenized Long Outputs (>= 508 tokens, Step 11)",
        color="#0072B2",
        edgecolor="#222222",
        linewidth=0.7,
    )
    b3 = ax.bar(
        x + w,
        affected_batches,
        w,
        label="Affected Batches of Size 8 (1+ long output)",
        color="#009E73",
        edgecolor="#222222",
        linewidth=0.7,
        hatch="//",
    )

    for bar, v in zip(b1, manifest_hits):
        ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.5, f"{v}", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#9A3E00")
    for bar, v, note in zip(b2, retok_long, hop_notes):
        ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.5, f"{v}\n({note})", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#004C78")
    for bar, v in zip(b3, affected_batches):
        ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.5, f"{v}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#00664B")

    ax.set_xticks(x)
    ax.set_xticklabels([s[0] for s in flagged_specs], fontsize=9.0)
    ax.set_ylim(0, 33)
    ax.set_yticks([0, 4, 8, 12, 16, 20, 24, 28, 32])
    ax.set_ylabel("Count (Flags / Outputs / Batches)")
    ax.set_title("Maximum-Token Flag Audit: Manifest Counter vs. Retokenized Long Outputs", pad=20)
    ax.text(
        0.5,
        1.01,
        "20 official & exploratory forward runs analyzed (max_new_tokens=512, BS=8); all 16 other runs had 0 manifest flags and 0 outputs >= 508 tokens.",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=8.3,
        color="#444444",
    )
    ax.set_axisbelow(True)
    ax.text(
        0.015,
        0.60,
        "Key Finding (Step 11 + nllb.py code audit):\n"
        "- Manifest hits (8, 8, 16, 24) exactly equal 8 x affected batches (1, 1, 2, 3).\n"
        "- Padded sibling rows in batch=8 tensors end with pad_token_id != eos_id.\n"
        "- NLLB Pivot b1 (1+1): 1 final (511 tok) + 1 interm_en (509 tok).\n"
        "- Caveat: retokenized decoded text approximates raw generated token IDs.",
        transform=ax.transAxes,
        fontsize=7.9,
        color="#333333",
        bbox={"boxstyle": "round,pad=0.30", "facecolor": "#FFFDF2", "edgecolor": "#C9A227"},
    )
    ax.legend(loc="upper left", fontsize=8.3)
    return _save_fig(fig, out_dir, "10_max_token_flags")


def _fig11_flores_vs_ntrex(dev_metrics: dict[str, dict[str, Any]], out_dir: Path) -> list[str]:
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.0))
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]
    x = np.arange(len(SYSTEM_ORDER))
    w = 0.36

    specs = [
        ("bleu", "sacreBLEU (13a)", 16.8, 0.25, "BLEU Ranking: Identical Across Datasets (5/5)"),
        ("chrf_pp", "chrF++ (word_order=2)", 50.0, 0.60, "chrF++ Ranking: Top 3 Agree; Bottom 2 Swap"),
    ]
    for ax, (metric, ylabel, ymax, dy, subtitle) in zip(axes, specs):
        f_vals = [dev_metrics[s][metric] for s in SYSTEM_ORDER]
        n_vals = [RAOUF_NTREX128_BEAM4[s][metric] for s in SYSTEM_ORDER]
        b1 = ax.bar(x - w / 2, f_vals, w, label="FLORES+ devtest_1012 (Omar, n=1,012)", color="#1F78B4", edgecolor="#222222", linewidth=0.65)
        b2 = ax.bar(x + w / 2, n_vals, w, label="NTREX-128 (Raouf PR #9, n=1,997)", color="#A6CEE3", edgecolor="#222222", linewidth=0.65, hatch="//")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
        ax.set_ylim(0, ymax)
        ax.set_ylabel(ylabel)
        ax.set_title(subtitle, fontsize=10.8)
        ax.set_axisbelow(True)
        for bar, v in zip(list(b1) + list(b2), f_vals + n_vals):
            ax.text(bar.get_x() + bar.get_width() / 2.0, v + dy, f"{v:.2f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
        ax.legend(loc="upper left", fontsize=8.3)

    fig.suptitle(
        "Cross-Dataset Aggregate Comparison: FLORES+ devtest_1012 (Omar) vs. NTREX-128 (Raouf, PR #9)",
        fontsize=12,
        fontweight="bold",
        y=1.02,
    )
    fig.text(
        0.5,
        -0.02,
        "Datasets kept strictly separate (Beam=4, FP32, sacreBLEU 2.6.0). NTREX-128 is English-original news (n=1,997, RTX 5070 Ti); higher FLORES+ scores reflect dataset differences, not model change.",
        ha="center",
        fontsize=8.3,
        color="#444444",
    )
    fig.tight_layout()
    return _save_fig(fig, out_dir, "11_flores_vs_ntrex128_comparison")


def _fig12_paired_bootstrap(
    dev_bs: dict[str, dict[str, Any]],
    cross_bs: dict[str, dict[str, Any]],
    out_dir: Path,
) -> list[str]:
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.9), gridspec_kw={"width_ratios": [1.14, 1.05]})

    # Panel A: Official devtest_1012 key comparisons (oriented cleanly as Positive = First Better)
    dev_specs = [
        ("OPUS Pivot - NLLB Direct", "nllb_direct_vs_opus_pivot_chrf_pp", -1),
        ("OPUS Pivot - M2M100 Pivot", "m2m100_pivot_vs_opus_pivot_chrf_pp", -1),
        ("OPUS Pivot - M2M100 Direct", "m2m100_direct_vs_opus_pivot_chrf_pp", -1),
        ("OPUS Pivot - NLLB Pivot", "nllb_pivot_vs_opus_pivot_chrf_pp", -1),
        ("NLLB Pivot - NLLB Direct", "nllb_direct_vs_nllb_pivot_chrf_pp", -1),
        ("M2M100 Direct - M2M100 Pivot", "m2m100_direct_vs_m2m100_pivot_chrf_pp", 1),
        ("NLLB Pivot - M2M100 Direct", "nllb_pivot_vs_m2m100_direct_chrf_pp", 1),
        ("M2M100 Pivot - NLLB Direct", "nllb_direct_vs_m2m100_pivot_chrf_pp", -1),
    ]
    ax = axes[0]
    y = np.arange(len(dev_specs))
    ax.axvline(0.0, color="#333333", linestyle="--", linewidth=1.1, zorder=1)
    for i, (label, key, sign) in enumerate(dev_specs):
        e = dev_bs[key]
        diff = sign * float(e["mean_diff"])
        lo = sign * float(e["ci95_low"]) if sign > 0 else sign * float(e["ci95_high"])
        hi = sign * float(e["ci95_high"]) if sign > 0 else sign * float(e["ci95_low"])
        excludes_zero = (lo > 0) or (hi < 0)
        col = "#0072B2" if excludes_zero else "#777777"
        ax.errorbar(
            diff,
            i,
            xerr=[[diff - lo], [hi - diff]],
            fmt="o",
            color=col,
            ecolor=col,
            elinewidth=2.1,
            capsize=4,
            markersize=6.5,
            zorder=3,
        )
        p_txt = "p < 0.001" if float(e["p_value"]) == 0.0 else f"p = {float(e['p_value']):.3f}"
        ax.text(hi + 0.12, i, f"{diff:+.2f} [{lo:+.2f}, {hi:+.2f}] ({p_txt})", va="center", fontsize=8.0, color=col)
    ax.set_yticks(y)
    ax.set_yticklabels([s[0] for s in dev_specs], fontsize=8.8)
    ax.invert_yaxis()
    ax.set_xlim(-1.1, 8.8)
    ax.set_xlabel("Mean Sentence chrF++ Difference (95% Percentile Bootstrap CI)")
    ax.set_title("A. Official devtest_1012 (n = 1,012, Beam=4)")

    # Panel B: Same-system Beam 4 - Beam 1 (Official) and Beam 8 - Beam 1 (Exploratory)
    ax2 = axes[1]
    sys_order_b = ["nllb_pivot", "nllb_direct", "m2m100_pivot", "m2m100_direct", "opus_pivot"]
    y2 = np.arange(len(sys_order_b))
    ax2.axvline(0.0, color="#333333", linestyle="--", linewidth=1.1, zorder=1)
    for i, s in enumerate(sys_order_b):
        for dy, b_hi, fmt, col, lbl_once in (
            (-0.16, 4, "D", "#009E73", "Beam 4 - Beam 1 (Official)"),
            (+0.16, 8, "s", "#D55E00", "Beam 8 - Beam 1 (Exploratory)"),
        ):
            e = cross_bs[f"{s}[beam=1]_vs_{s}[beam={b_hi}]_chrf_pp"]
            diff = -float(e["mean_diff"])
            lo = -float(e["ci95_high"])
            hi = -float(e["ci95_low"])
            ax2.errorbar(
                diff,
                i + dy,
                xerr=[[diff - lo], [hi - diff]],
                fmt=fmt,
                color=col,
                ecolor=col,
                elinewidth=2.0,
                capsize=3.5,
                markersize=5.8,
                label=lbl_once if i == 0 else None,
                zorder=3,
            )
            p_txt = "p<0.001" if float(e["p_value"]) == 0.0 else f"p={float(e['p_value']):.3f}"
            ax2.text(hi + 0.07, i + dy, f"{diff:+.2f} [{lo:+.2f}, {hi:+.2f}] ({p_txt})", va="center", fontsize=7.6, color=col)
    ax2.set_yticks(y2)
    ax2.set_yticklabels([SYSTEM_LABELS[s] for s in sys_order_b], fontsize=8.8)
    ax2.set_ylim(4.95, -0.55)
    ax2.set_xlim(-0.6, 5.2)
    ax2.set_xlabel("Mean Sentence chrF++ Gain Over Greedy Beam 1 (95% CI)")
    ax2.set_title("B. Same-System Cross-Beam vs. Greedy (test_300, n = 250 FLORES+)")
    ax2.legend(loc="lower right", fontsize=8.2)

    fig.suptitle(
        "Paired Bootstrap 95% Confidence Intervals (Sentence-Level chrF++, n_resamples = 3,000, Seed = 42)",
        fontsize=12.2,
        fontweight="bold",
        y=1.01,
    )
    fig.text(
        0.5,
        -0.02,
        "Note: Intervals apply to unweighted mean sentence-level chrF++ differences (NOT corpus-level BLEU or corpus-level chrF++). p < 0.001 denotes 0/3,000 bootstrap resamples crossing zero.",
        ha="center",
        fontsize=8.2,
        color="#444444",
    )
    fig.tight_layout()
    return _save_fig(fig, out_dir, "12_paired_bootstrap_ci")


def _fig13_beam8_vs_beam4_and_estimands(
    test300_grid: dict[tuple[str, int], dict[str, Any]],
    cross_bs: dict[str, dict[str, Any]],
    out_dir: Path,
) -> list[str]:
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.3), gridspec_kw={"width_ratios": [1.08, 1.0]})
    y = np.arange(len(SYSTEM_ORDER))
    labels = [SYSTEM_LABELS[s] for s in SYSTEM_ORDER]

    # Panel A: Beam 8 - Beam 4 centered at zero
    ax = axes[0]
    ax.axvline(0.0, color="#B00020", linestyle="--", linewidth=1.2, zorder=1)
    ax.axvspan(-0.05, 0.05, color="#FFE6E6", alpha=0.35, zorder=0)
    for i, s in enumerate(SYSTEM_ORDER):
        e = cross_bs[f"{s}[beam=4]_vs_{s}[beam=8]_chrf_pp"]
        diff = -float(e["mean_diff"])
        lo = -float(e["ci95_high"])
        hi = -float(e["ci95_low"])
        ax.errorbar(
            diff,
            i,
            xerr=[[diff - lo], [hi - diff]],
            fmt="s",
            color="#555555",
            ecolor="#555555",
            elinewidth=2.1,
            capsize=4.5,
            markersize=6.5,
            zorder=3,
        )
        ax.text(
            hi + 0.04,
            i,
            f"{diff:+.3f} [{lo:+.2f}, {hi:+.2f}] (p={float(e['p_value']):.3f})",
            va="center",
            fontsize=8.0,
            color="#333333",
        )
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9.0)
    ax.set_ylim(4.95, -0.55)
    ax.set_xlim(-0.85, 1.65)
    ax.set_xlabel("Mean Sentence chrF++ Difference: Beam 8 - Beam 4 (95% CI)")
    ax.set_title("A. Exploratory Beam 8 vs. Beam 4 (All 5 CIs Cross Zero)")
    ax.text(
        0.02,
        0.03,
        "All 5 unadjusted p >= 0.467 (Holm-5 = 1.000):\nNo statistically significant improvement detected.",
        transform=ax.transAxes,
        fontsize=8.0,
        color="#444444",
        bbox={"boxstyle": "round,pad=0.25", "facecolor": "#FAFAFA", "edgecolor": "#CCCCCC"},
    )

    # Panel B: Corpus-level chrF++ delta vs Sentence-level chrF++ mean delta (Beam 8 - Beam 4)
    ax2 = axes[1]
    h = 0.34
    corp_deltas = [test300_grid[(s, 8)]["chrf_pp"] - test300_grid[(s, 4)]["chrf_pp"] for s in SYSTEM_ORDER]
    sent_deltas = [-float(cross_bs[f"{s}[beam=4]_vs_{s}[beam=8]_chrf_pp"]["mean_diff"]) for s in SYSTEM_ORDER]

    ax2.axvline(0.0, color="#333333", linestyle="--", linewidth=1.1, zorder=1)
    b1 = ax2.barh(y - h / 2, corp_deltas, h, label="Corpus chrF++ Delta (micro-averaged, CSV)", color="#0072B2", edgecolor="#222222", linewidth=0.65)
    b2 = ax2.barh(y + h / 2, sent_deltas, h, label="Mean Sentence chrF++ Delta (macro-averaged, Bootstrap)", color="#E69F00", edgecolor="#222222", linewidth=0.65, hatch="//")

    for bar, v in zip(b1, corp_deltas):
        dx = 0.025 if v >= 0 else -0.025
        ha = "left" if v >= 0 else "right"
        ax2.text(v + dx, bar.get_y() + bar.get_height() / 2.0, f"{v:+.3f}", va="center", ha=ha, fontsize=8.0, fontweight="bold", color="#004C78")
    for bar, v in zip(b2, sent_deltas):
        dx = 0.025 if v >= 0 else -0.025
        ha = "left" if v >= 0 else "right"
        ax2.text(v + dx, bar.get_y() + bar.get_height() / 2.0, f"{v:+.3f}", va="center", ha=ha, fontsize=8.0, fontweight="bold", color="#8A5A00")

    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=9.0)
    ax2.set_ylim(4.95, -0.55)
    ax2.set_xlim(-1.05, 0.55)
    ax2.set_xlabel("chrF++ Change: Beam 8 - Beam 4 (Distinct Estimands)")
    ax2.set_title("B. Corpus-Level vs. Sentence-Level chrF++ Estimands")
    ax2.legend(loc="lower left", fontsize=8.0)

    fig.suptitle(
        "Exploratory Beam-8 vs. Beam-4 Analysis & Estimand Comparison (test_300 FLORES+, n = 250)",
        fontsize=12.0,
        fontweight="bold",
        y=1.01,
    )
    fig.text(
        0.5,
        -0.02,
        "NLLB Direct corpus chrF++ drops (-0.761) while unweighted sentence mean is +0.115 (CI crosses 0): corpus chrF++ weights long outputs heavily (3 x 511-token outputs), whereas sentence mean weights each item 1/250.",
        ha="center",
        fontsize=8.1,
        color="#444444",
    )
    fig.tight_layout()
    return _save_fig(fig, out_dir, "13_beam8_vs_beam4_and_estimands")


def _fig14_nllb_direct_repro(repro_data: dict[str, Any], out_dir: Path) -> list[str]:
    perf = repro_data["performance_comparison"]
    hyp = repro_data["hypothesis_comparison"]

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 5.1))
    runs = ["Original Official Run\n(Memory-Pressure Confounded)", "Supplementary Repro\n(Fresh Process + expandable_segments)"]
    x = np.arange(2)

    # Panel A: Total inference time (sec) + throughput annotation
    ax = axes[0]
    times = [float(perf["original_total_sec"]), float(perf["repro_total_sec"])]
    tputs = [float(perf["original_throughput_sent_per_sec"]), float(perf["repro_throughput_sent_per_sec"])]
    bars = ax.bar(
        x,
        times,
        width=0.50,
        color=["#D55E00", "#009E73"],
        edgecolor="#222222",
        linewidth=0.8,
    )
    bars[0].set_hatch("xxx")
    ax.set_xticks(x)
    ax.set_xticklabels(runs, fontsize=9.0)
    ax.set_ylim(0, max(times) * 1.24)
    ax.set_ylabel("Total Inference Time (seconds, n = 1,012)")
    ax.set_title("A. Total Inference Time & Throughput (6.06x Speedup)")
    ax.set_axisbelow(True)
    for bar, t, tp in zip(bars, times, tputs):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            t + 22,
            f"{t:.1f} s\n({tp:.2f} sent/s)",
            ha="center",
            va="bottom",
            fontsize=9.2,
            fontweight="bold",
        )
    ax.annotate(
        f"Speedup: {float(perf['speedup_factor']):.2f}x\n"
        f"Amortized: {float(perf['original_amortized_sec_per_sent']):.3f}s -> {float(perf['repro_amortized_sec_per_sent']):.3f}s/sent\n"
        f"Hypotheses: {hyp['hypothesis_exact_match_count']}/{hyp['n_items']} identical (100%)",
        xy=(1, times[1] + 155),
        xytext=(0.45, times[0] * 0.68),
        fontsize=8.3,
        fontweight="bold",
        color="#005A40",
        bbox={"boxstyle": "round,pad=0.30", "facecolor": "#F0FBF7", "edgecolor": "#009E73", "lw": 0.9},
        arrowprops={"arrowstyle": "->", "color": "#009E73", "lw": 1.1},
    )

    # Panel B: PyTorch peak allocated vs reported peak reserved memory
    ax2 = axes[1]
    w = 0.32
    allocs = [float(perf["original_peak_allocated_mb"]), float(perf["repro_peak_allocated_mb"])]
    resvs = [float(perf["original_peak_reserved_mb"]), float(perf["repro_peak_reserved_mb"])]
    b_a = ax2.bar(x - w / 2, allocs, w, label="PyTorch Peak Allocated (active tensors)", color="#0072B2", edgecolor="#222222", linewidth=0.7)
    b_r = ax2.bar(x + w / 2, resvs, w, label="PyTorch Reported Peak Reserved (allocator)", color="#E69F00", edgecolor="#222222", linewidth=0.7, hatch="//")
    ax2.axhline(12287.38, color="#B00020", linestyle="--", linewidth=1.2, label="RTX 3060 Dedicated Physical VRAM (12,287 MiB)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(runs, fontsize=9.0)
    ax2.set_ylim(0, max(resvs) * 1.34)
    ax2.set_ylabel("PyTorch Reported Memory (MiB)")
    ax2.set_title("B. Allocated vs. Reported Reserved Memory")
    ax2.set_axisbelow(True)
    for bar, v in zip(list(b_a) + list(b_r), allocs + resvs):
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            v + 380,
            f"{v:,.0f}",
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
        )
    ax2.legend(loc="upper right", fontsize=8.0)

    fig.suptitle(
        "Supplementary Reproduction: NLLB Direct devtest_1012 Beam=4 (FP32, Batch=8, Pinned Revision)",
        fontsize=12.0,
        fontweight="bold",
        y=1.01,
    )
    fig.text(
        0.5,
        -0.02,
        "Supplementary only (frozen official artifact preserved). Reported reserved memory > 12,287 MiB includes WDDM shared-memory spill (not physical VRAM); restart & expandable_segments:True were applied together.",
        ha="center",
        fontsize=8.1,
        color="#444444",
    )
    fig.tight_layout()
    return _save_fig(fig, out_dir, "14_nllb_direct_repro_comparison")


def generate_all_figures(
    translations_dir: Path = DEFAULT_TRANSLATIONS_DIR,
    output_dir: Path = DEFAULT_FIGURES_DIR,
) -> list[str]:
    """Generate all 14 Member 3 figures deterministically from safe aggregate files."""
    _apply_style()
    output_dir.mkdir(parents=True, exist_ok=True)

    dev_rows = _load_metrics_csv(translations_dir / "metrics_m3_devtest_1012.csv")
    dev_metrics = {r["system"]: r for r in dev_rows}

    ab_rows = _load_metrics_csv(translations_dir / "metrics_m3_test_300_ablation.csv")
    b8_rows = _load_metrics_csv(translations_dir / "metrics_m3_test_300_beam8_exploratory.csv")
    test300_grid = {(r["system"], r["num_beams"]): r for r in ab_rows + b8_rows}

    dev_bs = json.loads((translations_dir / "bootstrap_m3_devtest_1012.json").read_text(encoding="utf-8"))
    cross_bs = json.loads(
        (translations_dir / "bootstrap_m3_test_300_cross_beam_exploratory.json").read_text(encoding="utf-8")
    )
    max_tok_data = json.loads(
        (translations_dir / "m3_max_token_flag_analysis.json").read_text(encoding="utf-8")
    )
    repro_data = json.loads(
        (translations_dir / "m3_nllb_direct_repro_comparison.json").read_text(encoding="utf-8")
    )
    inv = _load_inventory(translations_dir / "member3_complete_inventory.json")

    created: list[str] = []
    created += _fig01_official_bleu(dev_metrics, output_dir)
    created += _fig02_official_chrfpp(dev_metrics, output_dir)
    created += _fig03_direct_vs_pivot(dev_metrics, output_dir)
    created += _beam_line_chart(
        test300_grid,
        metric="bleu",
        ylabel="sacreBLEU (tokenizer=13a)",
        title="Decoding Beam Size vs. Corpus sacreBLEU (test_300 FLORES+ Subset)",
        stem="04_beam_size_vs_bleu",
        out_dir=output_dir,
    )
    created += _beam_line_chart(
        test300_grid,
        metric="chrf_pp",
        ylabel="chrF++ (word_order=2)",
        title="Decoding Beam Size vs. Corpus chrF++ (test_300 FLORES+ Subset)",
        stem="05_beam_size_vs_chrfpp",
        out_dir=output_dir,
    )
    created += _fig06_latency(inv, output_dir)
    created += _fig07_throughput(inv, output_dir)
    created += _fig08_vram(inv, output_dir)
    created += _fig09_quality_vs_latency(test300_grid, inv, output_dir)
    created += _fig10_max_token_flags(max_tok_data, output_dir)
    created += _fig11_flores_vs_ntrex(dev_metrics, output_dir)
    created += _fig12_paired_bootstrap(dev_bs, cross_bs, output_dir)
    created += _fig13_beam8_vs_beam4_and_estimands(test300_grid, cross_bs, output_dir)
    created += _fig14_nllb_direct_repro(repro_data, output_dir)
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate all 14 Member 3 aggregate figures (PNG + SVG).")
    parser.add_argument("--translations-dir", type=Path, default=DEFAULT_TRANSLATIONS_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    args = parser.parse_args(argv)
    files = generate_all_figures(args.translations_dir, args.output_dir)
    print(f"Generated {len(files)} figure files ({len(files) // 2} figures x PNG+SVG) in {args.output_dir}:")
    for name in files:
        print(f"  - {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
