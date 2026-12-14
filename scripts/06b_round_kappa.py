"""Per-round Cohen's kappa of one judge for a run whose rounds may not all be complete (disclosed round-1 kappa).

Reads round<r>_<judge>.jsonl or, when that file is absent, partial_round<r>_<judge>.jsonl, the latter only when it
holds every expected id of that round (else exit 2). Checks the human blind labels (label_problems, and the sha256
the run recorded when it started) before any kappa, then compares each round read with the human labels and each
pair of rounds, per stratum (FLORES+ devtest = headline; diagnostics written but flagged reported: false). Writes
ids-free, text-free aggregates only, plus the sha256 of each input (labels, lock, run manifest, each round file and
whether it was partial).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from typing import Any

from ch2tr.judging.calibration import label_problems
from ch2tr.judging.council import _partial_name, remap_verdict_to_system, round_mapping
from ch2tr.judging.kappa import LABELS, _system_label, cohen_kappa, mchugh_band
from ch2tr.judging.manifest import atomic_write_json
from ch2tr.utils.logging import die

ROUNDS = (1, 2, 3)
HEADLINE_PREFIX = "flores_devtest"
MANIFEST_KEYS = ("run_id", "mode", "prompt_version", "judge_batch_size", "judge_workers", "judge_max_rpm",
                 "git_commit", "status")
CONSTRUCT_NOTE = ("human vs a single round's verdict in one A/B order; the protocol's final council label needs "
                  "rounds 1+2; Turkish-only human labels: a sanity check, not bilingual calibration")


def _read_bytes(path: Path, what: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        die(f"Cannot read {what} {path.name}: {type(exc).__name__}", exit_code=2)


def _parse_jsonl(data: bytes, name: str, what: str) -> list[dict[str, Any]]:
    try:
        rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    except ValueError as exc:
        die(f"Cannot read {what} {name}: {type(exc).__name__}", exit_code=2)
    if not all(isinstance(r, dict) for r in rows):
        die(f"{what} {name} holds a line that is not a JSON object", exit_code=2)
    return rows


def _read_jsonl(path: Path, what: str) -> list[dict[str, Any]]:
    return _parse_jsonl(_read_bytes(path, what), path.name, what)


def _round_file(run_dir: Path, judge: str, r: int) -> tuple[str, bytes, bool] | None:
    """(file name, bytes, is_partial) of the complete round file, else of its partial file; None when neither exists."""
    for name, partial in ((f"round{r}_{judge}.jsonl", False), (_partial_name(r, judge), True)):
        try:
            return name, (run_dir / name).read_bytes(), partial
        except FileNotFoundError:
            continue
        except OSError as exc:
            die(f"Cannot read round {r} {name}: {type(exc).__name__}", exit_code=2)
    return None


def _read_manifest(run_dir: Path) -> tuple[dict[str, Any], bytes]:
    data = _read_bytes(run_dir / "run_manifest.json", "run manifest")
    try:
        manifest = json.loads(data.decode("utf-8"))
    except ValueError as exc:
        die(f"Cannot read run manifest run_manifest.json: {type(exc).__name__}", exit_code=2)
    if not isinstance(manifest, dict):
        die("run manifest run_manifest.json is not a JSON object", exit_code=2)
    return manifest, data


def _expected_ids(manifest: dict[str, Any]) -> set[str] | None:
    """The string entries of the manifest's expected_item_ids when it is a list, else None."""
    ids = manifest.get("expected_item_ids")
    return {i for i in ids if isinstance(i, str)} if isinstance(ids, list) else None


def _check_partial(name: str, labels: dict[str, str], manifest: dict[str, Any], judge: str, r: int) -> None:
    counts = manifest.get("expected_counts")
    per_judge = counts.get(judge) if isinstance(counts, dict) else None
    expected = per_judge.get(f"round{r}") if isinstance(per_judge, dict) else None
    expected_ids = _expected_ids(manifest)
    if expected is None or expected_ids is None:
        die(f"run_manifest.json lacks the expected counts or ids needed to use {name}", exit_code=2)
    if len(labels) != expected:
        die(f"{name} holds {len(labels)} of {expected} expected ids; a partial round is used only when complete",
            exit_code=2)
    outside = len(set(labels) - expected_ids)
    if outside:
        die(f"{name} holds {outside} ids outside the run's expected ids", exit_code=2)


def _check_labels(labels_path: Path, lock_path: Path, manifest: dict[str, Any]) -> tuple[bytes, bytes]:
    labels_bytes = _read_bytes(labels_path, "human labels")
    lock_bytes = _read_bytes(lock_path, "labels lock")
    problems = label_problems(labels_path, lock_path, expected_ids=_expected_ids(manifest))
    recorded = manifest.get("human_labels_sha256")
    if recorded is None:
        problems = [*problems,
                    "the judge run did not record a human-label lock (labels were not final when judges ran)"]
    elif recorded != hashlib.sha256(labels_bytes).hexdigest():
        problems = [*problems, "labels differ from the ones locked when the judge run started"]
    if problems:
        die("Human-vs-judge comparison refused: " + "; ".join(problems[:3]), exit_code=2)
    return labels_bytes, lock_bytes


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
    """Verdict-first rule for judge rows written outside the runner, kept for the inter-judge script."""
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


def _read_rounds(run_dir: Path, judge: str, manifest: dict[str, Any]) -> tuple[dict[int, dict[str, str]],
                                                                               dict[str, dict[str, Any]]]:
    rounds: dict[int, dict[str, str]] = {}
    files: dict[str, dict[str, Any]] = {}
    for r in ROUNDS:
        found = _round_file(run_dir, judge, r)
        if found is None:
            continue
        name, data, partial = found
        labels = _labels_by_id(_parse_jsonl(data, name, f"round {r}"), f"round {r}",
                               lambda row, r=r: _system_label(row, r, judge))
        if partial:
            _check_partial(name, labels, manifest, judge, r)
        rounds[r] = labels
        files[f"round{r}"] = {"file": name, "sha256": hashlib.sha256(data).hexdigest(), "partial": partial}
    if 1 not in rounds:
        die(f"No usable round1_{judge}.jsonl in {run_dir.name}", exit_code=2)
    return rounds, files


def build_report(run_dir: Path, judge: str, labels_path: Path, lock_path: Path) -> dict[str, Any]:
    manifest, manifest_bytes = _read_manifest(run_dir)
    labels_bytes, lock_bytes = _check_labels(labels_path, lock_path, manifest)
    rounds, files = _read_rounds(run_dir, judge, manifest)
    human = _labels_by_id(_parse_jsonl(labels_bytes, labels_path.name, "human labels"), "human labels",
                          lambda row: str(row.get("verdict_system", "")).upper())
    judged = set().union(*(set(labels) for labels in rounds.values()))
    headline = {i for i in judged if i.startswith(HEADLINE_PREFIX)}
    return {
        "script": "scripts/06b_round_kappa.py",
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "judge": judge,
        "run": {k: manifest[k] for k in MANIFEST_KEYS if k in manifest},
        "model": next((j.get("model") for j in manifest.get("judges") or [] if isinstance(j, dict)
                       and j.get("name") == judge), None),
        "rounds_complete": sorted(rounds),
        "rounds_missing": [r for r in ROUNDS if r not in rounds],
        "inputs": {
            "labels_sha256": hashlib.sha256(labels_bytes).hexdigest(),
            "labels_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
            "run_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "round_files": files,
        },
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
    parser.add_argument("--labels-lock", default="results/human_blind_labels.sha256")
    parser.add_argument("--output", default="results/kappa_rounds_partial.json")
    args = parser.parse_args(argv)
    run_dir = Path(args.judgments_dir)
    if not run_dir.is_dir():
        die(f"Judgments directory not found: {run_dir.name}", exit_code=2)
    report = build_report(run_dir, args.judge, Path(args.labels), Path(args.labels_lock))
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
