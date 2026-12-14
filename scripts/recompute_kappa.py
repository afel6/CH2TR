#!/usr/bin/env python3
"""Recompute every committed judge kappa from the committed text-free safe exports; no git-ignored run folder needed.

For each judge run below, the script rebuilds the kappa report with the same library call as
scripts/06_compute_kappa.py (ch2tr.judging.kappa.compute_kappa_report) from:
- results/judgments_safe/<run_id>.json (allowlisted ids and labels, ch2tr.judging.export), and
- evals/human_blind_labels.jsonl, after checking its SHA-256 against the lock the run recorded.
It then compares every statistic with the committed kappa report and checks the export's run id, items hash,
commit and prompt version against the report header.

It also prints a sensitivity analysis that is NOT a reported result: kappa on the items where the judge did not
answer REVIEW (the reported kappa keeps those items and counts them as disagreement; the humans gave no REVIEW).
--write saves the recomputed values and that sensitivity analysis to results/exploratory_judges/kappa_recompute.json.

Exit codes: 0 every report matches; 1 a statistic differs; 2 a missing or inconsistent input.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ch2tr.judging.kappa import LABELS, cohen_kappa, compute_kappa_report
from ch2tr.utils.hashing import read_jsonl, sha256_file

ROOT = Path(__file__).resolve().parents[1]
HUMAN_LABELS = "evals/human_blind_labels.jsonl"
DEFAULT_OUT = "results/exploratory_judges/kappa_recompute.json"
HEADER_KEYS = ("synthetic", "run_id", "mode", "direction", "prompt_version", "protocol_version", "git_commit",
               "items_sha256", "human_calibration")
# (label, run id, committed kappa report). kimi is the reported judge; minimax and Jev are exploratory.
RUNS: tuple[tuple[str, str, str], ...] = (
    ("kimi", "run_20261213T192551Z", "results/kappa_report.json"),
    ("minimax", "run_20261213T214517Z", "results/exploratory_judges/minimax/kappa_report.json"),
    ("jev", "run_20261214T074301Z", "results/exploratory_judges/jev/kappa_report.json"),
)


class InputError(Exception):
    """A missing or inconsistent input file (exit 2)."""


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise InputError(f"missing file: {path.as_posix()}")
    return json.loads(path.read_text(encoding="utf-8"))


def rounds_from_export(export: dict[str, Any]) -> dict[int, dict[str, list[dict[str, Any]]]]:
    """{round: {judge: rows}} from the export's 'round<r>_<judge>' keys."""
    rounds: dict[int, dict[str, list[dict[str, Any]]]] = {1: {}, 2: {}, 3: {}}
    for key, rows in export["rounds"].items():
        head, _, judge = key.partition("_")
        if head not in ("round1", "round2", "round3") or not judge:
            raise InputError(f"unexpected round key in export: {key}")
        rounds[int(head[len("round"):])][judge] = rows
    return rounds


def rebuild_report(export: dict[str, Any], human: list[dict[str, Any]]) -> dict[str, Any]:
    """The statistics part of a kappa report, rebuilt from a safe export (same call as 06_compute_kappa.py)."""
    rounds = rounds_from_export(export)
    supplementary = [j["name"] for j in export.get("judges", []) if j.get("role") == "supplementary"]
    direction = export["manifest"].get("direction", "zh-tr")
    human_dir = [h for h in human if str(h["id"]).startswith("rev_") == (direction == "tr-zh")]
    return compute_kappa_report(rounds[1], rounds[2], round3_by_judge=rounds[3] or None, human_labels=human_dir,
                                supplementary_judges=supplementary)


def differences(rebuilt: Any, committed: Any, path: str = "") -> list[str]:
    """Paths where two JSON values differ (keys missing on either side included)."""
    if isinstance(rebuilt, dict) and isinstance(committed, dict):
        out: list[str] = []
        for key in sorted({**rebuilt, **committed}):
            if key not in rebuilt or key not in committed:
                out.append(f"{path}/{key} only in {'committed' if key in committed else 'rebuilt'}")
            else:
                out.extend(differences(rebuilt[key], committed[key], f"{path}/{key}"))
        return out
    return [] if rebuilt == committed else [f"{path}: rebuilt {rebuilt!r} != committed {committed!r}"]


def review_excluded(confusion: dict[str, dict[str, int]]) -> dict[str, Any]:
    """Cohen's kappa on the items whose judge label is not REVIEW (confusion rows = human, columns = judge)."""
    y_human: list[str] = []
    y_judge: list[str] = []
    for h in LABELS:
        for j in LABELS:
            if j != "REVIEW":
                n = confusion.get(h, {}).get(j, 0)
                y_human += [h] * n
                y_judge += [j] * n
    ck = cohen_kappa(y_human, y_judge)
    return {"n": ck["n"], "kappa": ck["kappa"], "po": ck["po"], "ci95": ck["ci95"], "status": ck["status"]}


def check_run(root: Path, label: str, run_id: str, report_path: str, human: list[dict[str, Any]],
              human_sha: str) -> dict[str, Any]:
    export_rel = f"results/judgments_safe/{run_id}.json"
    export = _load_json(root / export_rel)
    committed = _load_json(root / report_path)
    manifest = export["manifest"]
    if manifest.get("human_labels_sha256") != human_sha:
        raise InputError(f"{run_id}: {HUMAN_LABELS} differs from the labels locked when the run started")
    diffs = [f"header {k}: export {manifest.get(k)!r} != report {committed.get(k)!r}"
             for k in ("run_id", "items_sha256", "git_commit", "prompt_version") if manifest.get(k) != committed.get(k)]
    rebuilt = rebuild_report(export, human)
    diffs += differences(rebuilt, {k: v for k, v in committed.items() if k not in HEADER_KEYS})
    hk = rebuilt["human_vs_llm_kappa"]
    r3 = hk["by_council_decision"].get("reference_aware_r3", {})
    return {
        "judge": label,
        "run_id": run_id,
        "report": report_path,
        "export": export_rel,
        "export_sha256": sha256_file(root / export_rel),
        "matches_committed_report": not diffs,
        "differences": diffs[:20],
        "human_vs_judge_devtest": {"n": hk["n_items"], "kappa": hk["cohens_kappa"],
                                   "ci95": [hk["ci95_low"], hk["ci95_high"]],
                                   "po": hk["by_council_decision"]["reference_free_final"]["po"]},
        "human_vs_judge_devtest_reference_aware_r3": {"n": r3.get("n"), "kappa": r3.get("kappa")},
        "swap_remapped_cohens_kappa": rebuilt["swap_remapped_cohens_kappa"],
        "sensitivity_judge_review_excluded": review_excluded(hk["confusion_matrix"]),
    }


def run(root: Path) -> dict[str, Any]:
    labels_path = root / HUMAN_LABELS
    if not labels_path.is_file():
        raise InputError(f"missing file: {HUMAN_LABELS}")
    human = read_jsonl(labels_path)
    human_sha = sha256_file(labels_path)
    results = [check_run(root, label, run_id, report, human, human_sha) for label, run_id, report in RUNS]
    return {
        "what": ("Judge kappa values recomputed by scripts/recompute_kappa.py from the committed safe exports and "
                 "evals/human_blind_labels.jsonl; headline stratum = FLORES+ devtest (n = 60). "
                 "sensitivity_judge_review_excluded is exploratory and not a reported result."),
        "human_labels_sha256": human_sha,
        "runs": results,
    }


def _print(summary: dict[str, Any]) -> None:
    for r in summary["runs"]:
        hv, sens = r["human_vs_judge_devtest"], r["sensitivity_judge_review_excluded"]
        status = "MATCH" if r["matches_committed_report"] else "MISMATCH"
        print(f"{r['judge']:8} {r['run_id']}  human-vs-judge kappa={hv['kappa']} (n={hv['n']}, CI {hv['ci95']}, "
              f"po={hv['po']})  r3 kappa={r['human_vs_judge_devtest_reference_aware_r3']['kappa']}  "
              f"swap kappa={r['swap_remapped_cohens_kappa']}  REVIEW-excluded kappa={sens['kappa']} "
              f"(n={sens['n']})  {status}")
        for d in r["differences"]:
            print(f"    {d}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", default=str(ROOT), help="Repository root (default: this checkout)")
    parser.add_argument("--write", nargs="?", const=DEFAULT_OUT, default=None,
                        help=f"Also write the recomputed values (default path {DEFAULT_OUT})")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        summary = run(root)
    except InputError as exc:
        print(f"recompute_kappa: {exc}", file=sys.stderr)
        return 2
    _print(summary)
    if args.write:
        out = root / args.write
        out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {out.as_posix()}")
    return 0 if all(r["matches_committed_report"] for r in summary["runs"]) else 1


if __name__ == "__main__":
    sys.exit(main())
