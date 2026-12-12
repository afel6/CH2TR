#!/usr/bin/env python3
"""Build the judge input from the approved direct/pivot translation runs (ch2tr.judging.pairs).

zh-tr (default): sources = the authorized team handoff data/raw/test_300.jsonl (250 FLORES+ devtest + 50 diagnostics),
checked against the committed data/splits/test_300.ids.jsonl hashes; predictions = the run manifests of the two
systems recorded in configs/judges.yaml `judge_pair.zh-tr` (one manifest per dataset run, e.g. the devtest run and
the diagnostics_primary_50 run of each system). Writes outputs/judgments/paired_test_300.jsonl (git-ignored) and a
text-free paired_test_300.pairs.json next to it.

tr-zh: sources = data/diagnostics/zh_tr_diagnostics_reverse.jsonl (10 team items), output paired_reverse.jsonl.

--allow-mock exists only for the synthetic offline rehearsal; it skips the recorded-pair check and marks the
sidecar synthetic.
"""

from __future__ import annotations

import argparse
import glob
from pathlib import Path

import yaml

from ch2tr.judging.manifest import SYNTHETIC_BANNER
from ch2tr.judging.pairs import PairBuildError, build_pairs, judge_pair_from_config
from ch2tr.utils.logging import die

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = {
    "zh-tr": {"sources": "data/raw/test_300.jsonl", "ids": "data/splits/test_300.ids.jsonl",
              "output": "outputs/judgments/paired_test_300.jsonl"},
    "tr-zh": {"sources": "data/diagnostics/zh_tr_diagnostics_reverse.jsonl", "ids": None,
              "output": "outputs/judgments/paired_reverse.jsonl"},
}


def _paths(patterns: list[str]) -> list[Path]:
    out: list[Path] = []
    for pattern in patterns:
        hits = sorted(glob.glob(pattern, recursive=True))
        if not hits:
            die(f"no run manifest matches {pattern!r}", exit_code=2)
        out += [Path(h) for h in hits]
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the paired judge input from approved translation runs.")
    parser.add_argument("--direction", choices=("zh-tr", "tr-zh"), default="zh-tr")
    parser.add_argument("--direct-manifests", nargs="+", required=True, help="run-manifest.json files (globs ok)")
    parser.add_argument("--pivot-manifests", nargs="+", required=True, help="run-manifest.json files (globs ok)")
    parser.add_argument("--sources", default=None, help="default: data/raw/test_300.jsonl (zh-tr)")
    parser.add_argument("--expected-ids", default=None, help="default: data/splits/test_300.ids.jsonl (zh-tr)")
    parser.add_argument("--output", default=None)
    parser.add_argument("--config", default="configs/judges.yaml")
    parser.add_argument("--root", default=".", help="repo root the manifests' predictions_file paths are relative to")
    parser.add_argument("--allow-mock", action="store_true", help="synthetic rehearsal only")
    args = parser.parse_args(argv)
    d = DEFAULTS[args.direction]
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
    try:
        pair = None if args.allow_mock else judge_pair_from_config(cfg, args.direction)
        ids = args.expected_ids or d["ids"]
        sidecar = build_pairs(direction=args.direction, sources_path=Path(args.sources or d["sources"]),
                              direct_manifests=_paths(args.direct_manifests),
                              pivot_manifests=_paths(args.pivot_manifests), output=Path(args.output or d["output"]),
                              root=Path(args.root), expected_ids_path=Path(ids) if ids else None, pair=pair,
                              allow_mock=args.allow_mock)
    except PairBuildError as exc:
        die(str(exc), exit_code=2)
    if sidecar["synthetic"]:
        print(SYNTHETIC_BANNER)
    systems = f"{sidecar['direct_runs'][0]['system']} vs {sidecar['pivot_runs'][0]['system']}"
    print(f"Judge input OK: {sidecar['n_items']} items {sidecar['strata']} ({systems}, num_beams "
          f"{sidecar['direct_runs'][0]['num_beams']}); identical candidates {sidecar['identical_candidates']} -> "
          f"{sidecar['output_file']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
