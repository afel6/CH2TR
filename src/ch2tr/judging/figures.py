"""Judge-agreement figures (matplotlib, PNG) from a kappa report. Never drawn from anything but a computed report.

Every figure states its stratum and sample size in the subtitle. A report from a mock run is watermarked
"MOCK / SYNTHETIC - NOT EXPERIMENTAL RESULTS" across the plot and in the title. Undefined kappas are drawn as an
empty slot labelled "undefined", never as a bar at 0 or 1.

Palette: the dataviz reference palette, categorical slots in fixed order (blue, orange, aqua, yellow) for the four
system labels, one sequential blue ramp for matrices; values are printed on marks so identity is never color-alone.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ch2tr.judging.manifest import SYNTHETIC_BANNER

LABEL_COLORS = {"DIRECT": "#257de0", "PIVOT": "#f47230", "TIE": "#00b894", "REVIEW": "#f2a600"}
BAR_COLOR = "#257de0"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"
LABELS = ["DIRECT", "PIVOT", "TIE", "REVIEW"]


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "xtick.color": TEXT_2,
        "ytick.color": TEXT_2, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150,
    })
    return plt


def _finish(fig: Any, ax: Any, title: str, subtitle: str, synthetic: bool, path: Path) -> str:
    if synthetic:
        title = f"[MOCK] {title}"
        fig.text(0.5, 0.5, SYNTHETIC_BANNER, ha="center", va="center", rotation=25, fontsize=13, color="#ec4647",
                 alpha=0.35, weight="bold", transform=fig.transFigure)
    import textwrap

    width_chars = int(fig.get_figwidth() * 15)
    sub = "\n".join(textwrap.wrap(subtitle, width_chars))
    top_in = 0.45 + 0.16 * (sub.count("\n") + 1)
    fig.text(0.01, 1 - 0.12 / fig.get_figheight(), title, ha="left", va="top", color=TEXT, fontsize=10, weight="bold")
    fig.text(0.01, 1 - 0.36 / fig.get_figheight(), sub, ha="left", va="top", color=TEXT_2, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 1 - top_in / fig.get_figheight()))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    import matplotlib.pyplot as plt

    plt.close(fig)
    return path.as_posix()


def _kappa_bars(plt: Any, entries: list[tuple[str, dict[str, Any] | None]], title: str, subtitle: str,
                synthetic: bool, path: Path) -> str:
    fig, ax = plt.subplots(figsize=(7.5, 1.9 + 0.42 * max(2, len(entries))))
    for y, (name, d) in enumerate(entries):
        k = None if d is None else d.get("kappa", d.get("cohens_kappa"))
        if k is None:
            ax.text(0.0, y, "  undefined (single label)", va="center", color=TEXT_2, fontsize=8)
            continue
        ax.barh(y, k, height=0.35, color=BAR_COLOR)
        ci = (d or {}).get("ci95")
        right = max(k, 0)
        if ci and None not in ci:
            ax.plot(ci, [y, y], color=TEXT, lw=1)
            right = max(right, ci[1])
        ax.text(min(right + 0.02, 1.02), y, f"{k:.2f}", va="center", color=TEXT, fontsize=8)
    for band in (0.6, 0.8):
        ax.axvline(band, color=GRID, lw=1, ls="--")
    ax.set_yticks(range(len(entries)), [e[0] for e in entries])
    ax.set_xlim(-0.2, 1.15)
    ax.axvline(0, color=TEXT_2, lw=0.8)
    ax.set_xlabel("Cohen's kappa (95% CI; dashed: McHugh 0.60 / 0.80 rules of thumb)")
    ax.invert_yaxis()
    return _finish(fig, ax, title, subtitle, synthetic, path)


def _dist_bars(plt: Any, groups: dict[str, dict[str, int]], title: str, subtitle: str, synthetic: bool,
               path: Path) -> str:
    """Horizontal 100% stacked bars, one per group, segments in fixed label order with 2px gaps."""
    fig, ax = plt.subplots(figsize=(7.5, 2.0 + 0.5 * len(groups)))
    for y, (gname, counts) in enumerate(groups.items()):
        total = sum(counts.values()) or 1
        left = 0.0
        for lbl in LABELS:
            share = counts.get(lbl, 0) / total
            if share <= 0:
                continue
            ax.barh(y, share, left=left, height=0.5, color=LABEL_COLORS[lbl], edgecolor="white", linewidth=2,
                    label=lbl if y == 0 else None)
            if share >= 0.07:
                ax.text(left + share / 2, y, f"{100 * share:.0f}%", ha="center", va="center", color=TEXT, fontsize=7)
            left += share
    ax.set_yticks(range(len(groups)), list(groups))
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
    ax.invert_yaxis()
    handles = [plt.Rectangle((0, 0), 1, 1, color=LABEL_COLORS[lbl]) for lbl in LABELS]
    ax.legend(handles, LABELS, ncol=4, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.12), fontsize=8)
    return _finish(fig, ax, title, subtitle, synthetic, path)


def _rate_bars(plt: Any, rates: list[tuple[str, dict[str, Any] | None]], title: str, subtitle: str, synthetic: bool,
               path: Path, xlabel: str) -> str:
    rates = [(n, r) for n, r in rates if r and r.get("pct") is not None]
    fig, ax = plt.subplots(figsize=(7.5, 1.9 + 0.45 * max(2, len(rates))))
    for y, (name, r) in enumerate(rates):
        ax.barh(y, r["pct"], height=0.35, color=BAR_COLOR)
        right = r["pct"]
        if r.get("ci95"):
            ax.plot([100 * r["ci95"][0], 100 * r["ci95"][1]], [y, y], color=TEXT, lw=1)
            right = max(right, 100 * r["ci95"][1])
        ax.text(right + 1.5, y, f"{r['pct']:.1f}% ({r['k']}/{r['n']})", va="center", color=TEXT, fontsize=8)
    ax.set_yticks(range(len(rates)), [n for n, _ in rates])
    ax.set_xlim(0, 125)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel(xlabel)
    ax.invert_yaxis()
    return _finish(fig, ax, title, subtitle, synthetic, path)


def _matrix(plt: Any, mat: dict[str, dict[str, Any]], rows: list[str], cols: list[str], title: str, subtitle: str,
            synthetic: bool, path: Path, row_label: str, col_label: str, fmt: str = "{:d}") -> str:
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list("blue", ["#f3f8fe", "#257de0", "#0b3c78"])
    values = [[mat.get(r, {}).get(c) for c in cols] for r in rows]
    numeric = [[(v if isinstance(v, (int, float)) else float("nan")) for v in row] for row in values]
    fig, ax = plt.subplots(figsize=(max(6.0, 1.8 + 1.0 * len(cols)), 2.4 + 0.6 * len(rows)))
    im = ax.imshow(numeric, cmap=cmap, aspect="auto")
    finite = [v for row in numeric for v in row if v == v]
    hi = max(finite) if finite else 1
    for i, row in enumerate(values):
        for j, v in enumerate(row):
            txt = "undef." if v is None else fmt.format(v)
            dark = isinstance(v, (int, float)) and hi and v > 0.6 * hi
            ax.text(j, i, txt, ha="center", va="center", fontsize=8, color="white" if dark else TEXT)
    ax.set_xticks(range(len(cols)), cols, rotation=30, ha="right")
    ax.set_yticks(range(len(rows)), rows)
    ax.set_xlabel(col_label)
    ax.set_ylabel(row_label)
    fig.colorbar(im, ax=ax, fraction=0.04)
    return _finish(fig, ax, title, subtitle, synthetic, path)


def render_report_figures(report: dict[str, Any], out_dir: str | Path, synthetic: bool, direction: str) -> list[str]:
    """All figures for the headline stratum and, when present, the diagnostics stratum. Returns written paths."""
    plt = _plt()
    out = Path(out_dir)
    written: list[str] = []
    strata = [("devtest", report)]
    if report.get("diagnostics_stratum"):
        strata.append(("diagnostics", report["diagnostics_stratum"]))
    for tag, rep in strata:
        n = rep["n_items"]
        sub = f"{direction} | stratum: {tag} | n = {n} items | council: {', '.join(rep['council_judges'])}"
        pfx = f"{direction}_{tag}"
        swap = [(j, d) for j, d in rep["per_judge_swap"].items()]
        written.append(_kappa_bars(plt, [(j, {"kappa": d["cohens_kappa"], "ci95": d["ci95"]}) for j, d in swap],
                                   "Swap-remapped Cohen's kappa per judge (Round 1 vs Round 2)", sub, synthetic,
                                   out / f"{pfx}_swap_kappa.png"))
        pairs = list(rep.get("pairwise_detail", {}).items())
        if pairs:
            written.append(_kappa_bars(plt, pairs, "Pairwise judge agreement (Cohen's kappa, per round)", sub,
                                       synthetic, out / f"{pfx}_pairwise_kappa.png"))
        judges = rep["council_judges"]
        if len(judges) >= 2:
            mat = {a: {b: (1.0 if a == b else None) for b in judges} for a in judges}
            for key, val in rep["pairwise_kappa"].items():
                if key.endswith("_round1"):
                    a, b = key[: -len("_round1")].split("_vs_")
                    mat[a][b] = mat[b][a] = val
            written.append(_matrix(plt, mat, judges, judges, "Judge agreement matrix (Round 1 Cohen's kappa)", sub,
                                   synthetic, out / f"{pfx}_agreement_matrix.png", "judge", "judge", "{:.2f}"))
        written.append(_dist_bars(plt, rep["council_distributions_per_item"], "Council verdicts per round (per item)",
                                  sub, synthetic, out / f"{pfx}_council_distribution.png"))
        rates = [("position flips (per vote)", rep.get("position_flip_per_vote"))]
        rates += [(f"{j}: share of 'A' votes", d["position_bias"]["share_A_among_A_or_B_votes"])
                  for j, d in rep["per_judge_swap"].items() if d.get("position_bias", {}).get("share_A_among_A_or_B_votes")]
        written.append(_rate_bars(plt, rates, "Position bias: swap flips and share of 'A' votes", sub, synthetic,
                                  out / f"{pfx}_position_bias.png", "% (95% Wilson CI); 50% 'A' = no position bias"))
        review = [("council REVIEW (final, per item)", rep.get("council_review_rate_per_item")),
                  ("needs human review (per item)", rep.get("needs_human_review_per_item"))]
        r3 = rep.get("round3") or {}
        review += [("Round 3 source-reference conflict (per item)", r3.get("source_ref_conflict_per_item")),
                   ("Round 3 conflict (per vote)", r3.get("source_ref_conflict_per_vote")),
                   ("Round 3 preference change (per item)", r3.get("preference_change_per_item"))]
        written.append(_rate_bars(plt, review, "REVIEW, reference-conflict and Round 3 change rates", sub, synthetic,
                                  out / f"{pfx}_review_conflict_rates.png", "% of items or votes (95% Wilson CI)"))
        human = rep.get("human_vs_llm_kappa")
        if human:
            k = human["cohens_kappa"]
            hsub = f"{sub} | human-labelled n = {human['n_items']} | kappa = {'undefined' if k is None else k}"
            written.append(_matrix(plt, human["confusion_matrix"], LABELS, LABELS,
                                   "Human vs council (reference-free final) confusion matrix", hsub, synthetic,
                                   out / f"{pfx}_human_vs_council_confusion.png", "human label", "council final"))
    return written
