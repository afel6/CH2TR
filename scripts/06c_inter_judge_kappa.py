"""Exploratory inter-judge Cohen's kappa: two judge runs on one round, each against the human blind labels and
against each other.

Exploratory (judges chosen post hoc), separate from the pre-registered council statistic. Reads only complete
round<r>_<judge>.jsonl files (never partial_*) plus each run's run_manifest.json, and compares on the items judged
by both runs and present in the human labels, per stratum (FLORES+ devtest reported; diagnostics written but
flagged reported: false). A run made outside the judge runner works too, as long as its rows use the same schema
(id, round, judge, model, prompt_version, verdict, mapping, verdict_system). Writes ids-free, text-free aggregates.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

from ch2tr.judging.kappa import LABELS
from ch2tr.judging.manifest import atomic_write_json
from ch2tr.utils.logging import die


def _load_round_kappa() -> ModuleType:
    """Load the per-round kappa script, whose row readers, judge labels and pair statistic are shared here."""
    path = Path(__file__).with_name("06b_round_kappa.py")
    spec = importlib.util.spec_from_file_location("ch2tr_round_kappa", path)
    if spec is None or spec.loader is None:
        die(f"Cannot load {path.name}", exit_code=2)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


round_kappa = _load_round_kappa()
MIX_RULE = "never mix models or prompts within a kappa"
UNIFORM_ROW_KEYS = ("model", "prompt_version")
CONSTRUCT_NOTE = ("exploratory (judges chosen post hoc), separate from the pre-registered council statistic; "
                  "round-{r} verdicts only, one A/B order per judge; Turkish-only human labels: a sanity check, not bilingual "
                  "calibration")


def _single_value(rows: list[dict[str, Any]], key: str, what: str) -> Any:
    if not rows:
        die(f"{what} holds no rows", exit_code=2)
    first = rows[0].get(key)
    if any(key not in row or row[key] != first for row in rows):
        die(f"{what}: rows do not all carry the same {key} ({MIX_RULE})", exit_code=2)
    return first


def _manifest_keys(run_dir: Path, what: str) -> dict[str, Any]:
    path = run_dir / "run_manifest.json"
    if not path.is_file():
        return {}
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = None
    if not isinstance(manifest, dict):
        print(f"WARNING: {what} {path.name} is not a readable JSON object; its keys are left out", file=sys.stderr)
        return {}
    return {k: manifest[k] for k in round_kappa.MANIFEST_KEYS if k in manifest}


def _judge_run(run_dir: Path, judge: str, round_num: int, what: str) -> tuple[dict[str, str], dict[str, Any]]:
    """Labels by id and the run block (judge, model, prompt_version, manifest keys) of one complete round file."""
    path = run_dir / f"round{round_num}_{judge}.jsonl"
    if not path.is_file():
        die(f"No complete {path.name} in {what} {run_dir.name}", exit_code=2)
    rows = round_kappa._read_jsonl(path, what)
    labels = round_kappa._labels_by_id(rows, what, round_kappa._judge_label(round_num))
    block = {"judge": judge, **{k: _single_value(rows, k, what) for k in UNIFORM_ROW_KEYS},
             "run": _manifest_keys(run_dir, what)}
    return labels, block


def _label_counts(labels: dict[str, str], ids: set[str]) -> dict[str, int]:
    counts = Counter(labels[i] for i in ids)
    return {lab: counts[lab] for lab in LABELS}


def _stratum(ids: set[str], human: dict[str, str], a: dict[str, str], b: dict[str, str],
             reported: bool) -> dict[str, Any]:
    return {
        "reported": reported,
        "n_items": len(ids),
        "human_vs_a": round_kappa._pair(human, a, ids),
        "human_vs_b": round_kappa._pair(human, b, ids),
        "a_vs_b": round_kappa._pair(a, b, ids),
        "judge_label_counts": {"a": _label_counts(a, ids), "b": _label_counts(b, ids)},
    }


def build_report(run_a: Path, run_b: Path, judge_a: str, judge_b: str, round_num: int,
                 labels_path: Path) -> dict[str, Any]:
    a, block_a = _judge_run(run_a, judge_a, round_num, "run A")
    b, block_b = _judge_run(run_b, judge_b, round_num, "run B")
    if block_a["prompt_version"] != block_b["prompt_version"]:
        die(f"run A and run B use different prompt_version values ({MIX_RULE})", exit_code=2)
    if block_a["model"] == block_b["model"]:
        die("run A and run B use the same model: not a different judge", exit_code=2)
    human = round_kappa._labels_by_id(round_kappa._read_jsonl(labels_path, "human labels"), "human labels",
                             lambda row: str(row.get("verdict_system", "")).upper())
    ids = set(a) & set(b) & set(human)
    headline = {i for i in ids if i.startswith(round_kappa.HEADLINE_PREFIX)}
    return {
        "script": "scripts/06c_inter_judge_kappa.py",
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "exploratory": True,
        "construct_note": CONSTRUCT_NOTE.format(r=round_num),
        "round": round_num,
        "judge_a": block_a,
        "judge_b": block_b,
        "ids_only_in_a": len(set(a) - set(b)),
        "ids_only_in_b": len(set(b) - set(a)),
        "strata": {
            "flores_devtest": _stratum(headline, human, a, b, reported=True),
            "diagnostics": _stratum(ids - headline, human, a, b, reported=False),
        },
    }


def _summary(name: str, stratum: dict[str, Any]) -> str:
    flag = "" if stratum["reported"] else " (not reported)"
    kappas = " ".join(f"{pair}={stratum[pair]['kappa']}" for pair in ("human_vs_a", "human_vs_b", "a_vs_b"))
    return f"{name}{flag}: n={stratum['n_items']} {kappas}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exploratory inter-judge kappa (ids-free, text-free aggregates).")
    parser.add_argument("--run-a", required=True)
    parser.add_argument("--run-b", required=True)
    parser.add_argument("--round", type=int, choices=round_kappa.ROUNDS, default=1)
    parser.add_argument("--judge-a", default="nim_judge")
    parser.add_argument("--judge-b", default="nim_judge")
    parser.add_argument("--labels", default="evals/human_blind_labels.jsonl")
    parser.add_argument("--output", default="results/kappa_inter_judge_exploratory.json")
    args = parser.parse_args(argv)
    report = build_report(Path(args.run_a), Path(args.run_b), args.judge_a, args.judge_b, args.round,
                          Path(args.labels))
    try:
        atomic_write_json(args.output, report)
    except OSError as exc:
        die(f"Cannot write {Path(args.output).name}: {type(exc).__name__}", exit_code=2)
    for name, stratum in report["strata"].items():
        print(_summary(name, stratum))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
