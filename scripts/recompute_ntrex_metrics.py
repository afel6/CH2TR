#!/usr/bin/env python3
"""Re-score the committed NTREX-128 zh->tr predictions (M2M100 direct, M2M100 pivot, OPUS-MT pivot; beam 4) and check
the result against the committed metrics. CPU only; needs sacrebleu (lean install), no model and no GPU.

1. Each prediction file's SHA-256 must equal predictions_sha256 of its run in results/ntrex128/MANIFEST.json, and the
   reference file's SHA-256 must equal data_sha256 there, so these are the exact files that were scored.
2. Corpus BLEU (13a) and chrF++ (word_order=2) with ch2tr.evaluation.metrics.compute_bleu_chrf, the function
   scripts/04_eval_metrics.py uses, must equal the rows of results/ntrex128/metrics/ntrex_zh2tr_beam4.csv.
3. The paired bootstrap on sentence chrF++ (3,000 resamples, seed 42) for the three pairs must equal
   results/ntrex128/metrics/ntrex_zh2tr_beam4_bootstrap.json. This step runs only on Python 3.12, the scoring Python
   (src/ch2tr/evaluation/metrics.py, require_scoring_python); on other versions it is reported as skipped.

The NLLB predictions are not committed, so the NLLB rows are not re-scored here.
--write saves the recomputed scores and the sacreBLEU signatures to results/ntrex128/recompute_m2m100_opus.json.
Exit codes: 0 everything checked matches; 1 a score differs; 2 a missing file or a hash mismatch.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from ch2tr.evaluation.metrics import compute_bleu_chrf, compute_sentence_chrf, paired_bootstrap_ci
from ch2tr.utils.hashing import read_jsonl, sha256_file

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = ("m2m100_direct", "m2m100_pivot", "opus_pivot")
NUM_BEAMS = 4
PREDICTIONS = "results/ntrex128/predictions/{system}_beam4.jsonl"
REFERENCES = "data/ntrex128_zh_tr.jsonl"
MANIFEST = "results/ntrex128/MANIFEST.json"
METRICS_CSV = "results/ntrex128/metrics/ntrex_zh2tr_beam4.csv"
BOOTSTRAP_JSON = "results/ntrex128/metrics/ntrex_zh2tr_beam4_bootstrap.json"
DEFAULT_OUT = "results/ntrex128/recompute_m2m100_opus.json"
SCORING_PYTHON = (3, 12)
N_RESAMPLES = 3000


class InputError(Exception):
    """A missing input or a hash that differs from the run manifest (exit 2)."""


def _read_input(root: Path, rel: str) -> str:
    path = root / rel
    if not path.is_file():
        raise InputError(f"missing file: {rel}")
    return path.read_text(encoding="utf-8")


def _manifest_hash(manifest: dict[str, Any], system: str) -> str:
    runs = [r for r in manifest["runs"] if r["dataset_id"] == "ntrex128" and r["system"] == system
            and r["direction"] == "zh2tr" and r["decoding"]["num_beams"] == NUM_BEAMS]
    if len(runs) != 1:
        raise InputError(f"MANIFEST has {len(runs)} NTREX zh2tr beam-{NUM_BEAMS} runs for {system}, expected 1")
    return str(runs[0]["predictions_sha256"])


def verified_inputs(root: Path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, dict[str, Any]]]:
    """Prediction rows per system and references by id, after the SHA-256 checks against MANIFEST.json."""
    manifest = json.loads(_read_input(root, MANIFEST))
    ref_path = root / REFERENCES
    if not ref_path.is_file():
        raise InputError(f"missing file: {REFERENCES}")
    if sha256_file(ref_path) != manifest["data_sha256"][REFERENCES]:
        raise InputError(f"{REFERENCES}: SHA-256 differs from data_sha256 in {MANIFEST}")
    preds: dict[str, list[dict[str, Any]]] = {}
    for system in SYSTEMS:
        rel = PREDICTIONS.format(system=system)
        if not (root / rel).is_file():
            raise InputError(f"missing file: {rel}")
        if sha256_file(root / rel) != _manifest_hash(manifest, system):
            raise InputError(f"{rel}: SHA-256 differs from predictions_sha256 in {MANIFEST}")
        preds[system] = read_jsonl(root / rel)
    return preds, {str(r["id"]): r for r in read_jsonl(ref_path)}


def _aligned(preds: list[dict[str, Any]], refs: dict[str, dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Hypotheses and Turkish references in id order (the order 04_eval_metrics.py uses for the paired bootstrap)."""
    rows = sorted(preds, key=lambda r: str(r["id"]))
    missing = [str(r["id"]) for r in rows if str(r["id"]) not in refs]
    if missing or len(rows) != len(refs):
        raise InputError(f"predictions and references differ: {len(rows)} vs {len(refs)} rows, {missing[:3]} unknown")
    return [str(r["hypothesis"]) for r in rows], [str(refs[str(r["id"])]["reference_tr"]) for r in rows]


def _committed_rows(root: Path) -> dict[str, dict[str, str]]:
    lines = [ln for ln in _read_input(root, METRICS_CSV).splitlines() if not ln.startswith("#")]
    return {r["system"]: r for r in csv.DictReader(lines) if int(r["num_beams"]) == NUM_BEAMS}


def run(root: Path, with_bootstrap: bool) -> dict[str, Any]:
    preds, refs = verified_inputs(root)
    committed = _committed_rows(root)
    scores: dict[str, Any] = {}
    segments: dict[str, list[float]] = {}
    mismatches: list[str] = []
    for system in SYSTEMS:
        hyps, ref_tr = _aligned(preds[system], refs)
        s = compute_bleu_chrf(hyps, ref_tr, target_lang="tr")
        row = committed[system]
        for metric in ("bleu", "chrf_pp"):
            if s[metric] != float(row[metric]):
                mismatches.append(f"{system} {metric}: recomputed {s[metric]} != committed {row[metric]}")
        scores[system] = {"n": len(hyps), "bleu": s["bleu"], "chrf_pp": s["chrf_pp"],
                          "bleu_signature": s["bleu_signature"], "chrf_signature": s["chrf_signature"]}
        segments[system] = compute_sentence_chrf(hyps, ref_tr)

    bootstrap: dict[str, Any] | str = "skipped: the paired bootstrap check runs on Python 3.12 only"
    if with_bootstrap:
        committed_boot = json.loads(_read_input(root, BOOTSTRAP_JSON))
        bootstrap = {}
        for i, a in enumerate(SYSTEMS):
            for b in SYSTEMS[i + 1:]:
                key = f"{a}_vs_{b}_chrf_pp"
                bootstrap[key] = paired_bootstrap_ci(segments[a], segments[b], n_resamples=N_RESAMPLES)
                if bootstrap[key] != committed_boot[key]:
                    mismatches.append(f"{key}: recomputed {bootstrap[key]} != committed {committed_boot[key]}")
    return {
        "what": ("NTREX-128 zh->tr beam-4 scores recomputed by scripts/recompute_ntrex_metrics.py from the committed "
                 "predictions (SHA-256 checked against results/ntrex128/MANIFEST.json) and data/ntrex128_zh_tr.jsonl"),
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "scores": scores,
        "paired_bootstrap_chrf_pp": bootstrap,
        "matches_committed": not mismatches,
        "mismatches": mismatches,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--write", nargs="?", const=DEFAULT_OUT, default=None,
                        help=f"Also write the recomputed values (default path {DEFAULT_OUT})")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        summary = run(root, with_bootstrap=sys.version_info[:2] == SCORING_PYTHON)
    except InputError as exc:
        print(f"recompute_ntrex_metrics: {exc}", file=sys.stderr)
        return 2
    for system, s in summary["scores"].items():
        print(f"{system:14} n={s['n']}  BLEU={s['bleu']}  chrF++={s['chrf_pp']}")
    boot = summary["paired_bootstrap_chrf_pp"]
    for key, v in (boot.items() if isinstance(boot, dict) else []):
        print(f"{key}: mean_diff={v['mean_diff']} CI [{v['ci95_low']}, {v['ci95_high']}] p={v['p_value']}")
    if isinstance(boot, str):
        print(boot)
    print(f"BLEU signature: {next(iter(summary['scores'].values()))['bleu_signature']}")
    print(f"chrF signature: {next(iter(summary['scores'].values()))['chrf_signature']}")
    for m in summary["mismatches"]:
        print(f"MISMATCH {m}")
    print("ALL MATCH committed metrics" if summary["matches_committed"] else "MISMATCH")
    if args.write:
        (root / args.write).write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                                       newline="\n")
        print(f"Wrote {args.write}")
    return 0 if summary["matches_committed"] else 1


if __name__ == "__main__":
    sys.exit(main())
