#!/usr/bin/env python3
"""Prepare FLORES+ (cmn_Hans / tur_Latn), build test_300.jsonl, and run leakage audit."""

from __future__ import annotations

import argparse

from ch2tr.data.flores import STRATIFY_SEED, fetch_ntrex_filenames, fetch_opus_inventory, prepare_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare FLORES+ zh-tr splits and leakage audit.")
    parser.add_argument("--raw-dir", default="data/raw")
    parser.add_argument("--diagnostics", default="data/diagnostics/zh_tr_diagnostics.jsonl")
    parser.add_argument("--leakage-audit", default="data/leakage_audit.json")
    parser.add_argument("--splits-dir", default="data/splits")
    parser.add_argument("--diagnostics-reverse", default="data/diagnostics/zh_tr_diagnostics_reverse.jsonl")
    parser.add_argument("--seed", type=int, default=STRATIFY_SEED)
    parser.add_argument("--refresh-external-metadata", action="store_true")
    args = parser.parse_args()

    if args.refresh_external_metadata:
        fetch_ntrex_filenames(f"{args.splits_dir}/ntrex_filenames.json")
        fetch_opus_inventory(f"{args.splits_dir}/opus_zh_tr.json")

    result = prepare_all(
        raw_dir=args.raw_dir,
        diagnostics_path=args.diagnostics,
        leakage_audit_path=args.leakage_audit,
        splits_dir=args.splits_dir,
        seed=args.seed,
        diagnostics_reverse_path=args.diagnostics_reverse,
    )
    print(f"Prepared splits: {result['counts']} | leakage_overlaps={result['leakage_overlaps']}")


if __name__ == "__main__":
    main()
