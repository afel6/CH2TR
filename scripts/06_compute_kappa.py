#!/usr/bin/env python3
"""Compute swap-remapped Cohen's kappa, Fleiss' kappa, agreement and conflict rates, and human-vs-LLM kappa for one
complete judge run; also write the ID-only review queue, the allowlisted safe export and (optionally) figures.

Refuses (exit 2): a stopped run (partial_* files), a run without a complete manifest, outputs changed since the run,
rows that do not cover exactly the manifest's items, and a mock run written anywhere under results/ or figures/.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ch2tr.judging.calibration import (
    MIN_HUMAN_LABELS,
    TARGET_HUMAN_LABELS,
    calibration_summary,
    construct_statement,
    label_problems,
)
from ch2tr.judging.council import COUNCIL_FILE, PARTIAL_PREFIX
from ch2tr.judging.export import build_safe_export, write_review_queue, write_safe_export
from ch2tr.judging.kappa import compute_kappa_report
from ch2tr.judging.manifest import SYNTHETIC_BANNER, manifest_problems, read_manifest
from ch2tr.utils.hashing import read_jsonl, sha256_file, write_json
from ch2tr.utils.logging import die

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED_DIRS = ("results", "figures")


def _load_round_files(run_dir: Path, prefix: str) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for p in sorted(run_dir.glob(f"{prefix}_*.jsonl")):
        judge_name = p.stem[len(prefix) + 1 :]
        out[judge_name] = read_jsonl(p)
    return out


def _under_published(path: Path) -> bool:
    resolved = path.resolve()
    return any(resolved.is_relative_to((ROOT / d).resolve()) for d in PUBLISHED_DIRS)


def _check_coverage(manifest: dict[str, Any], rounds: dict[int, dict[str, list[dict[str, Any]]]],
                    council: list[dict[str, Any]], expected_ids: set[str] | None) -> None:
    """Every judge-round has exactly the manifest's expected count of unique ids drawn from the run's items."""
    items = list(manifest.get("expected_item_ids") or [])
    if len(set(items)) != len(items):
        die("Manifest lists a duplicate item id", exit_code=2)
    if [str(r["id"]) for r in council] != items:
        die("council.jsonl does not hold exactly one row per run item, in run order", exit_code=2)
    if expected_ids is not None and set(items) != expected_ids:
        missing, extra = sorted(expected_ids - set(items)), sorted(set(items) - expected_ids)
        die(f"Run items differ from --expected-ids (missing {missing[:3]}, extra {extra[:3]})", exit_code=2)
    for name, per_round in (manifest.get("expected_counts") or {}).items():
        for rkey, n in per_round.items():
            rows = rounds.get(int(rkey[len("round"):]), {}).get(name)
            if n == 0:
                continue
            ids = [str(r["id"]) for r in rows or []]
            if rows is None or len(ids) != n or len(set(ids)) != n or not set(ids) <= set(items):
                die(f"{rkey} of judge '{name}': {len(ids)} row(s), expected {n} unique run items", exit_code=2)


def _human_labels(
    args: argparse.Namespace, manifest: dict[str, Any], run_ids: set[str] | None
) -> tuple[list | None, dict]:
    path, lock = Path(args.human_labels), Path(args.human_labels_lock)
    info: dict[str, Any] = {"labels_file": path.as_posix(), "used": False}
    if not path.is_file():
        info["reason"] = "no human labels file"
        return None, info
    if manifest["mode"] == "live":
        problems = label_problems(path, lock, args.min_human_labels, args.target_human_labels, run_ids)
        recorded = manifest.get("human_labels_sha256")
        if recorded is None:
            problems.append("the judge run did not record a human-label lock (labels were not final when judges ran)")
        elif recorded != sha256_file(path):
            problems.append("labels differ from the ones locked when the judge run started")
        if problems:
            die("Human-vs-judge comparison refused: " + "; ".join(problems[:3]), exit_code=2)
        info["lock_verified"] = True
    else:
        info["lock_verified"] = False
        info["note"] = "mock run: labels are not checked against a lock and the comparison is synthetic"
    rows = read_jsonl(path)
    info |= {"used": True, "n_labels": len(rows), "sha256": sha256_file(path),
             "counts": calibration_summary(rows, args.min_human_labels, args.target_human_labels),
             "construct": construct_statement(rows, args.professor_approval)}
    return rows, info


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute CH2TR judge agreement and Kappa report.")
    parser.add_argument("--judgments-dir", required=True, help="One complete run dir written by 05_run_judges.py")
    parser.add_argument("--human-labels", default="evals/human_blind_labels.jsonl")
    parser.add_argument("--human-labels-lock", default="results/human_blind_labels.sha256")
    parser.add_argument("--min-human-labels", type=int, default=MIN_HUMAN_LABELS,
                        help="Floor a live comparison needs (team rule: 50)")
    parser.add_argument("--target-human-labels", type=int, default=TARGET_HUMAN_LABELS,
                        help="Planned label count, also the maximum (100 blind slots)")
    parser.add_argument("--professor-approval", default=None, help="Recorded approval of a non-bilingual construct")
    parser.add_argument("--expected-ids", default=None, help="ids JSONL the run must cover exactly (data/splits/...)")
    parser.add_argument("--output", default=None, help="Default: results/kappa_report[_tr-zh].json (live), "
                        "<run dir>/kappa_report.MOCK.json (mock)")
    parser.add_argument("--review-queue", default=None)
    parser.add_argument("--safe-export", default=None)
    parser.add_argument("--figures-dir", default=None)
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args()

    jdir = Path(args.judgments_dir)
    if not jdir.is_dir():
        die(f"Judgments directory not found: {jdir}", exit_code=2)
    partials = sorted(p.name for p in jdir.glob(f"{PARTIAL_PREFIX}*"))
    if partials:
        die(
            f"{jdir} is a stopped judge run ({len(partials)} {PARTIAL_PREFIX}* file(s), e.g. {partials[0]}); "
            "agreement is computed on complete runs only",
            exit_code=2,
        )
    manifest = read_manifest(jdir)
    problems = manifest_problems(manifest, jdir)
    if problems:
        die(f"{jdir} cannot be reported: {'; '.join(problems[:3])}", exit_code=2)
    assert manifest is not None
    mock = manifest["mode"] == "mock"
    direction = str(manifest.get("direction", "zh-tr"))
    suffix = "" if direction == "zh-tr" else f"_{direction}"

    output = Path(args.output or (jdir / "kappa_report.MOCK.json" if mock else ROOT / f"results/kappa_report{suffix}.json"))
    queue = Path(args.review_queue or (jdir / "review_queue.MOCK.csv" if mock else ROOT / f"results/review_queue{suffix}.csv"))
    export = Path(args.safe_export or (jdir / "safe_export.MOCK.json" if mock
                                       else ROOT / f"results/judgments_safe/{manifest['run_id']}.json"))
    figdir = Path(args.figures_dir or (jdir / "figures" if mock else ROOT / f"figures/judging{suffix}"))
    if mock:
        bad = [p.as_posix() for p in (output, queue, export, figdir) if _under_published(p)]
        if bad:
            die(f"Mock (synthetic) run: refusing to write under results/ or figures/ ({bad[0]})", exit_code=2)

    rounds = {rnd: _load_round_files(jdir, f"round{rnd}") for rnd in (1, 2, 3)}
    council = read_jsonl(jdir / COUNCIL_FILE)
    expected = {str(r["id"]) for r in read_jsonl(args.expected_ids)} if args.expected_ids else None
    _check_coverage(manifest, rounds, council, expected)
    supplementary = [j["name"] for j in manifest.get("judges", []) if j.get("role") == "supplementary"]
    # The blind labels are zh-tr items (PR #8); only a zh-tr run can check that every label id is a run item.
    run_ids = {str(c["id"]) for c in council} if direction == "zh-tr" else None
    human, human_info = _human_labels(args, manifest, run_ids)
    if human is not None:
        human = [h for h in human if (str(h["id"]).startswith("rev_")) == (direction == "tr-zh")]

    report = compute_kappa_report(rounds[1], rounds[2], round3_by_judge=rounds[3] or None, human_labels=human,
                                  supplementary_judges=supplementary)
    header: dict[str, Any] = {
        "synthetic": mock,
        "run_id": manifest["run_id"],
        "mode": manifest["mode"],
        "direction": direction,
        "prompt_version": manifest.get("prompt_version"),
        "protocol_version": manifest.get("protocol_version"),
        "git_commit": manifest.get("git_commit"),
        "items_sha256": manifest.get("items_sha256"),
        "human_calibration": human_info,
    }
    if mock:
        header = {"banner": SYNTHETIC_BANNER, **header}
    report = {**header, **report}
    write_json(output, report)
    n_queue = write_review_queue(queue, council, synthetic=mock)
    write_safe_export(export, build_safe_export(manifest, {f"round{r}_{j}": rows for r, by in rounds.items()
                                                           for j, rows in by.items()}, council))
    figures: list[str] = []
    if not args.no_figures:
        from ch2tr.judging.figures import render_report_figures

        figures = render_report_figures(report, figdir, synthetic=mock, direction=direction)
    tag = f" [{SYNTHETIC_BANNER}]" if mock else ""
    print(
        f"Wrote {output.as_posix()}{tag} | swap_kappa={report['swap_remapped_cohens_kappa']} "
        f"| fleiss_kappa={report['council_fleiss_kappa']} | review_queue={n_queue} item(s) -> {queue.as_posix()} "
        f"| safe_export -> {export.as_posix()} | figures={len(figures)}"
    )


if __name__ == "__main__":
    main()
