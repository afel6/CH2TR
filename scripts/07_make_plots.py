#!/usr/bin/env python3
"""Generate CH2TR evaluation and agreement figures in figures/."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ch2tr.evaluation.plots import plot_kappa_heatmap, plot_metrics_comparison


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate CH2TR plots in figures/.")
    parser.add_argument("--metrics-csv", default="results/metrics_summary.csv")
    parser.add_argument("--kappa-json", default="results/kappa_report.json")
    parser.add_argument("--output-dir", default="figures")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    generated: list[str] = []

    if Path(args.metrics_csv).exists():
        p = plot_metrics_comparison(args.metrics_csv, out_dir / "metrics_comparison.png")
        generated.append(str(p.as_posix()))

    if Path(args.kappa_json).exists():
        report = json.loads(Path(args.kappa_json).read_text(encoding="utf-8"))
        if report.get("confusion_matrices"):
            p = plot_kappa_heatmap(args.kappa_json, report, out_dir / "position_bias_matrix.png")
            generated.append(str(p.as_posix()))

    if not generated:
        print("No input results found yet; nothing plotted.")
    else:
        print("Generated figures:", ", ".join(generated))


if __name__ == "__main__":
    main()
