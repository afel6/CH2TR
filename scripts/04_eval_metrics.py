#!/usr/bin/env python3
"""Evaluate translation predictions with sacreBLEU, chrF++, METEOR, optional COMET, and paired bootstrap.

Headline rows use the FLORES+ devtest items only. diag_*/rev_* items are a separate
stratum (Chinese-original, never pooled) and are scored only with --score-diagnostics,
after the outside native check.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ch2tr.data.diagnostics import is_diagnostic_id
from ch2tr.evaluation.metrics import (
    compute_bleu_chrf,
    compute_comet,
    compute_meteor,
    compute_sentence_chrf,
    paired_bootstrap_ci,
    require_scoring_python,
    write_metrics_csv,
)
from ch2tr.utils.hashing import read_jsonl, write_json
from ch2tr.utils.logging import die

HEADLINE_STRATUM = "devtest"
DIAGNOSTIC_STRATUM = "diagnostic"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate CH2TR translation predictions.")
    parser.add_argument("--references", required=True, help="Reference JSONL with id, source_zh, reference_tr")
    parser.add_argument("--predictions", nargs="+", required=True, help="One or more prediction JSONL files")
    parser.add_argument("--target-lang", choices=["tr", "zh"], default="tr")
    parser.add_argument("--paired-bs-n", type=int, default=3000)
    parser.add_argument("--with-meteor", action="store_true")
    parser.add_argument("--with-comet", action="store_true")
    parser.add_argument("--gpus", type=int, default=0)
    parser.add_argument("--output-csv", default="results/metrics_summary.csv")
    parser.add_argument("--output-bootstrap", default="results/bootstrap_ci.json")
    parser.add_argument(
        "--score-diagnostics",
        action="store_true",
        help="Also score diag_*/rev_* items as a separate 'diagnostic' stratum (only after the outside native check)",
    )
    return parser.parse_args()


def main() -> None:
    require_scoring_python()
    args = _parse_args()
    ref_map = {str(r["id"]): r for r in read_jsonl(args.references)}

    summary_rows: list[dict[str, Any]] = []
    seg_scores: dict[str, dict[str, list[float]]] = {}  # metric -> system -> headline segment scores (id order)
    headline_ids: dict[str, list[str]] = {}
    seen_systems: set[str] = set()
    sacrebleu_ver = "unknown"

    for pred_file in args.predictions:
        preds = read_jsonl(pred_file)
        if not preds:
            die(f"Prediction file is empty: {pred_file}", exit_code=2)
        sys_name = str(preds[0].get("system", Path(pred_file).stem))
        if sys_name in seen_systems:
            die(f"Two prediction files name the same system '{sys_name}'; give each file its own system", exit_code=2)
        seen_systems.add(sys_name)
        strata = {HEADLINE_STRATUM: [p for p in preds if not is_diagnostic_id(p["id"])]}
        n_diag = len(preds) - len(strata[HEADLINE_STRATUM])
        if args.score_diagnostics:
            strata[DIAGNOSTIC_STRATUM] = [p for p in preds if is_diagnostic_id(p["id"])]
        elif n_diag:
            print(f"{sys_name}: skipped {n_diag} diagnostic item(s); pass --score-diagnostics after the native check")
        for stratum, stratum_preds in strata.items():
            if not stratum_preds:
                continue
            row, segs = _score_stratum(stratum_preds, ref_map, sys_name, stratum, args)
            sacrebleu_ver = row["sacrebleu_version"]
            summary_rows.append(row)
            if stratum == HEADLINE_STRATUM:  # paired bootstrap compares headline items only
                headline_ids[sys_name] = sorted(str(p["id"]) for p in stratum_preds)
                for metric, scores in segs.items():
                    seg_scores.setdefault(metric, {})[sys_name] = scores

    if not summary_rows:
        die("No items to score in any stratum", exit_code=2)
    if len({tuple(ids) for ids in headline_ids.values()}) > 1:
        die("The paired bootstrap needs every system scored on the same devtest items; the prediction files differ", exit_code=2)
    write_metrics_csv(summary_rows, args.output_csv, sacrebleu_ver=sacrebleu_ver)
    _write_bootstrap(seg_scores, args)
    print(f"Wrote metrics for {len(summary_rows)} system/stratum row(s) to {args.output_csv}")


def _score_stratum(
    preds: list[dict[str, Any]],
    ref_map: dict[str, dict[str, Any]],
    sys_name: str,
    stratum: str,
    args: argparse.Namespace,
) -> tuple[dict[str, Any], dict[str, list[float]]]:
    """Score one system on one stratum; returns the CSV row and segment scores per metric (chrF++, COMET)."""
    ref_field = "reference_tr" if args.target_lang == "tr" else "source_zh"
    src_field = "source_zh" if args.target_lang == "tr" else "reference_tr"
    hyps: list[str] = []
    refs: list[str] = []
    srcs: list[str] = []
    for p in sorted(preds, key=lambda r: str(r["id"])):  # id order, so the paired bootstrap pairs by id
        pid = str(p["id"])
        if pid not in ref_map:
            die(f"Prediction id '{pid}' not found in references {args.references}", exit_code=2)
        hyps.append(str(p["hypothesis"]))
        refs.append(str(ref_map[pid][ref_field]))
        srcs.append(str(ref_map[pid][src_field]))

    scores = compute_bleu_chrf(hyps, refs, target_lang=args.target_lang)
    row: dict[str, Any] = {
        "system": sys_name,
        "stratum": stratum,
        "target_lang": args.target_lang,
        "n": len(hyps),
        "bleu": scores["bleu"],
        "bleu_tokenize": scores["bleu_tokenize"],
        "chrf_pp": scores["chrf_pp"],
        "meteor": "",
        "cometkiwi_da": "",
        "comet_da_ood": "",
        "python_version": scores["python_version"],
        "sacrebleu_version": scores["sacrebleu_version"],
    }
    if args.with_meteor:
        m = compute_meteor(hyps, refs, target_lang=args.target_lang)
        row["meteor"] = m["meteor"] if m["meteor"] is not None else ""
    segs = {"chrf_pp": compute_sentence_chrf(hyps, refs)}
    if args.with_comet:
        kiwi = compute_comet(srcs, hyps, None, "Unbabel/wmt22-cometkiwi-da", gpus=args.gpus)
        da = compute_comet(srcs, hyps, refs, "Unbabel/wmt22-comet-da", gpus=args.gpus)
        row["cometkiwi_da"] = kiwi["system_score"]
        row["comet_da_ood"] = da["system_score"]
        segs["cometkiwi_da"] = kiwi["segment_scores"]
        segs["comet_da_ood"] = da["segment_scores"]
    return row, segs


def _write_bootstrap(seg_scores: dict[str, dict[str, list[float]]], args: argparse.Namespace) -> None:
    """Review L14: one method for every metric: paired bootstrap over segment scores, --paired-bs-n resamples."""
    comparisons: dict[str, Any] = {}
    for metric, by_system in seg_scores.items():
        names = list(by_system)
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                comparisons[f"{a}_vs_{b}_{metric}"] = paired_bootstrap_ci(
                    by_system[a], by_system[b], n_resamples=args.paired_bs_n
                )
    if comparisons:
        write_json(args.output_bootstrap, comparisons)


if __name__ == "__main__":
    main()
