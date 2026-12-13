"""Per-round Cohen's kappa of one judge for a run whose rounds may not all be complete (disclosed round-1 kappa).

Reads only complete round<r>_<judge>.jsonl files (never partial_*), compares each complete round with the human
blind labels and each pair of complete rounds, per stratum (FLORES+ devtest = headline; diagnostics written but
flagged reported: false). Writes ids-free, text-free aggregates only.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any

from ch2tr.judging.council import remap_verdict_to_system, round_mapping
from ch2tr.judging.kappa import LABELS, cohen_kappa, mchugh_band
from ch2tr.judging.manifest import atomic_write_json
from ch2tr.utils.logging import die

ROUNDS = (1, 2, 3)
HEADLINE_PREFIX = "flores_devtest"
MANIFEST_KEYS = ("run_id", "mode", "prompt_version", "judge_batch_size", "judge_workers", "judge_max_rpm",
                 "git_commit", "status")
CONSTRUCT_NOTE = ("human vs a single round's verdict in one A/B order; the protocol's final council label needs "
                  "rounds 1+2; Turkish-only human labels: a sanity check, not bilingual calibration")


def _read_jsonl(path: Path, what: str) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines if line.strip()]
    except (OSError, ValueError) as exc:
        die(f"Cannot read {what} {path.name}: {type(exc).__name__}", exit_code=2)
    if not all(isinstance(r, dict) for r in rows):
        die(f"{what} {path.name} holds a line that is not a JSON object", exit_code=2)
    return rows


def _labels_by_id(rows: list[dict[str, Any]], what: str, label_of: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    for pos, row in enumerate(rows, start=1):
        item_id = row.get("id")
        if not isinstance(item_id, str) or not item_id:
            die(f"{what}: line {pos} has no string id", exit_code=2)
        if item_id in out:
            die(f"{what}: duplicate id at line {pos}", exit_code=2)
        label = label_of(row)
        if label not in LABELS:
            die(f"{what}: line {pos} has a label outside {LABELS}", exit_code=2)
        out[item_id] = label
    return out


def _judge_label(round_num: int) -> Any:
    def label(row: dict[str, Any]) -> str:
        stored = str(row.get("verdict_system", "")).upper()
        verdict = row.get("verdict")
        if isinstance(verdict, str) and verdict.upper() in ("A", "B", "TIE", "REVIEW"):  # system-level, swap-remapped
            return remap_verdict_to_system(verdict.upper(), round_mapping(round_num))
        return stored
    return label


def _pair(a: dict[str, str], b: dict[str, str], ids: set[str]) -> dict[str, Any]:
    common = sorted(ids & set(a) & set(b))
    stats = cohen_kappa([a[i] for i in common], [b[i] for i in common])
    return {**{k: stats[k] for k in ("n", "kappa", "ci95", "po", "status")}, "band": mchugh_band(stats["kappa"])}


def _stratum(ids: set[str], human: dict[str, str], rounds: dict[int, dict[str, str]], reported: bool) -> dict[str, Any]:
    return {
        "reported": reported,
        "n_items": len(ids),
        "human_vs_judge": {f"round{r}": _pair(human, labels, ids) for r, labels in rounds.items()},
        "round_vs_round": {f"round{x}_vs_round{y}": _pair(rounds[x], rounds[y], ids)
                           for x, y in combinations(sorted(rounds), 2)},
        "judge_label_counts": {f"round{r}": {lab: Counter(labels[i] for i in ids if i in labels)[lab] for lab in LABELS}
                               for r, labels in rounds.items()},
    }


def build_report(run_dir: Path, judge: str, labels_path: Path) -> dict[str, Any]:
    rounds = {r: _labels_by_id(_read_jsonl(run_dir / f"round{r}_{judge}.jsonl", f"round {r}"), f"round {r}",
                               _judge_label(r))
              for r in ROUNDS if (run_dir / f"round{r}_{judge}.jsonl").is_file()}
    if 1 not in rounds:
        die(f"No complete round1_{judge}.jsonl in {run_dir.name}", exit_code=2)
    human = _labels_by_id(_read_jsonl(labels_path, "human labels"), "human labels",
                          lambda row: str(row.get("verdict_system", "")).upper())
    manifest_path = run_dir / "run_manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    except (OSError, ValueError):
        manifest = {}
    if not isinstance(manifest, dict):
        manifest = {}
    judged = set().union(*(set(labels) for labels in rounds.values()))
    headline = {i for i in judged if i.startswith(HEADLINE_PREFIX)}
    return {
        "script": "scripts/06b_round_kappa.py",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "judge": judge,
        "run": {k: manifest[k] for k in MANIFEST_KEYS if k in manifest},
        "model": next((j.get("model") for j in manifest.get("judges") or [] if isinstance(j, dict)
                       and j.get("name") == judge), None),
        "rounds_complete": sorted(rounds),
        "rounds_missing": [r for r in ROUNDS if r not in rounds],
        "construct_note": CONSTRUCT_NOTE,
        "strata": {
            "flores_devtest": _stratum(headline, human, rounds, reported=True),
            "diagnostics": _stratum(judged - headline, human, rounds, reported=False),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Per-round judge kappa (ids-free, text-free aggregates).")
    parser.add_argument("--judgments-dir", required=True)
    parser.add_argument("--judge", default="nim_judge")
    parser.add_argument("--labels", default="evals/human_blind_labels.jsonl")
    parser.add_argument("--output", default="results/kappa_rounds_partial.json")
    args = parser.parse_args(argv)
    run_dir = Path(args.judgments_dir)
    if not run_dir.is_dir():
        die(f"Judgments directory not found: {run_dir.name}", exit_code=2)
    report = build_report(run_dir, args.judge, Path(args.labels))
    atomic_write_json(args.output, report)
    head = report["strata"]["flores_devtest"]
    for name, stats in head["human_vs_judge"].items():
        print(f"flores_devtest human_vs_{name}: n={stats['n']} kappa={stats['kappa']} ci95={stats['ci95']}")
    for name, stats in head["round_vs_round"].items():
        print(f"flores_devtest {name}: n={stats['n']} kappa={stats['kappa']}")
    print(f"rounds_complete={report['rounds_complete']} written={Path(args.output).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
