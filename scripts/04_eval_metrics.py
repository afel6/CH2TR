#!/usr/bin/env python3
"""Evaluate translation predictions with sacreBLEU, chrF++, METEOR, optional COMET, and paired bootstrap."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ch2tr.evaluation.metrics import (
    compute_bleu_chrf,
    compute_comet,
    compute_meteor,
    compute_sentence_chrf,
    paired_bootstrap_ci,
    write_metrics_csv,
)
from ch2tr.utils.hashing import read_jsonl, write_json
from ch2tr.utils.logging import die


def main() -> None:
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
    args = parser.parse_args()

    ref_rows = read_jsonl(args.references)
    ref_map = {str(r["id"]): r for r in ref_rows}
    ref_field = "reference_tr" if args.target_lang == "tr" else "source_zh"
    src_field = "source_zh" if args.target_lang == "tr" else "reference_tr"

    summary_rows: list[dict[str, Any]] = []
    sent_chrf_by_system: dict[str, list[float]] = {}
    sacrebleu_ver = "unknown"

    for pred_file in args.predictions:
        preds = read_jsonl(pred_file)
        if not preds:
            die(f"Prediction file is empty: {pred_file}", exit_code=2)
        hyps: list[str] = []
        refs: list[str] = []
        srcs: list[str] = []
        for p in preds:
            pid = str(p["id"])
            if pid not in ref_map:
                die(f"Prediction id '{pid}' not found in references {args.references}", exit_code=2)
            hyps.append(str(p["hypothesis"]))
            refs.append(str(ref_map[pid][ref_field]))
            srcs.append(str(ref_map[pid][src_field]))

        sys_name = str(preds[0].get("system", Path(pred_file).stem))
        scores = compute_bleu_chrf(hyps, refs, target_lang=args.target_lang)
        sacrebleu_ver = scores["sacrebleu_version"]
        sent_chrf_by_system[sys_name] = compute_sentence_chrf(hyps, refs)

        row: dict[str, Any] = {
            "system": sys_name,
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
        if args.with_comet:
            kiwi = compute_comet(srcs, hyps, None, "Unbabel/wmt22-cometkiwi-da", gpus=args.gpus)
            da = compute_comet(srcs, hyps, refs, "Unbabel/wmt22-comet-da", gpus=args.gpus)
            row["cometkiwi_da"] = kiwi["system_score"]
            row["comet_da_ood"] = da["system_score"]

        summary_rows.append(row)

    write_metrics_csv(summary_rows, args.output_csv, sacrebleu_ver=sacrebleu_ver)

    if len(sent_chrf_by_system) >= 2:
        names = list(sent_chrf_by_system.keys())
        comparisons: dict[str, Any] = {}
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                comparisons[f"{a}_vs_{b}_chrf_pp"] = paired_bootstrap_ci(
                    sent_chrf_by_system[a],
                    sent_chrf_by_system[b],
                    n_resamples=args.paired_bs_n,
                )
        write_json(args.output_bootstrap, comparisons)

    print(f"Wrote metrics for {len(summary_rows)} system(s) to {args.output_csv}")


if __name__ == "__main__":
    main()
