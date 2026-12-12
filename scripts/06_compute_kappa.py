#!/usr/bin/env python3
"""Compute swap-remapped Cohen's kappa, Fleiss' kappa, confusion matrices, and human-vs-LLM kappa."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ch2tr.judging.council import PARTIAL_PREFIX
from ch2tr.judging.kappa import compute_kappa_report
from ch2tr.utils.hashing import read_jsonl, write_json
from ch2tr.utils.logging import die


def _load_round_files(run_dir: Path, prefix: str) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for p in sorted(run_dir.glob(f"{prefix}_*.jsonl")):
        judge_name = p.stem[len(prefix) + 1 :]
        out[judge_name] = read_jsonl(p)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute CH2TR judge agreement and Kappa report.")
    parser.add_argument("--judgments-dir", required=True, help="Directory with round1_*.jsonl, round2_*.jsonl")
    parser.add_argument("--human-labels", default="evals/human_blind_labels.jsonl")
    parser.add_argument("--output", default="results/kappa_report.json")
    args = parser.parse_args()

    jdir = Path(args.judgments_dir)
    if not jdir.exists():
        die(f"Judgments directory not found: {jdir}", exit_code=2)
    partials = sorted(p.name for p in jdir.glob(f"{PARTIAL_PREFIX}*"))
    if partials:
        die(
            f"{jdir} is a stopped judge run ({len(partials)} {PARTIAL_PREFIX}* file(s), e.g. {partials[0]}); "
            "agreement is computed on complete runs only",
            exit_code=2,
        )

    r1 = _load_round_files(jdir, "round1")
    r2 = _load_round_files(jdir, "round2")
    r3 = _load_round_files(jdir, "round3")
    human = read_jsonl(args.human_labels) if Path(args.human_labels).exists() else None

    report = compute_kappa_report(r1, r2, round3_by_judge=r3 or None, human_labels=human)
    write_json(args.output, report)
    print(
        f"Wrote {args.output} | swap_kappa={report['swap_remapped_cohens_kappa']} "
        f"| fleiss_kappa={report['council_fleiss_kappa']}"
    )


if __name__ == "__main__":
    main()
