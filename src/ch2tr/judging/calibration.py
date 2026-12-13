"""Human calibration gate: verify the blind human labels before any judge result is shown or compared.

The labels file (`evals/human_blind_labels.jsonl`) and its SHA-256 lock (`results/human_blind_labels.sha256`) are
produced by the blind export of Rasit's labels (PR #8, `scripts/human_blind_labels.py export`). This module never
writes, edits or generates labels; it only checks them:

  * every row has exactly the contract fields with the right types and a valid system label;
  * ids are unique, and (when an expected id list is given) cover exactly the expected items;
  * the count is between the operational minimum (50, Raouf's `MIN_HUMAN_LABELS` floor from PR #6 and the
    `TEAM_TASKS.md` / `BLOCKED.md` item 6 rule "at least 50 locked labels before a full judge run") and the
    target (100 = the 60 devtest + 40 diagnostic blind slots of PR #8);
  * the file's SHA-256 equals the lock;
  * independence: a full judge run records the lock hash in its manifest when it starts, and the report step
    (`06_compute_kappa.py`) compares human and judge labels only when the labels file still has that hash, i.e.
    the labels were final before the judges ran and have not changed since.

Construct: the labels are blind monolingual Turkish judgements (the planned hop-2 EN->TR pass was not run), not bilingual zh->tr
adequacy. `construct_statement` says so unless a professor approval of that alternative is recorded.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Collection

from ch2tr.utils.hashing import read_jsonl, sha256_file

LABEL_FIELDS = {"id": str, "annotator": str, "scope": str, "verdict_system": str, "notes": str}
VALID_LABELS = ("DIRECT", "PIVOT", "TIE", "REVIEW")
HOP2_SCOPE = "hop2_en_to_tr_and_monolingual_tr"
BILINGUAL_SCOPES = ("bilingual_zh_tr", "bilingual_tr_zh")
MIN_HUMAN_LABELS = 50  # operational floor before a full judge run (PR #6 MIN_HUMAN_LABELS; TEAM_TASKS Phase 4/5)
TARGET_HUMAN_LABELS = 100  # the plan: 60 devtest + 40 diagnostic blind slots (PR #8 template)


def label_problems(
    labels_path: str | Path,
    lock_path: str | Path,
    minimum: int = MIN_HUMAN_LABELS,
    target: int = TARGET_HUMAN_LABELS,
    expected_ids: Collection[str] | None = None,
) -> list[str]:
    """Every reason the human labels are not a valid, locked calibration set. Empty list = verified.

    `minimum` is the floor a full judge run needs; `target` is the planned count and also the maximum (more rows
    than blind slots means the file is not one export). `expected_ids` is the set the labels may come from (the
    run's items): every label id must be in it, but fewer than all of them is allowed (the human sample is a
    subset)."""
    if not 1 <= minimum <= target:
        return [f"invalid calibration thresholds: need 1 <= minimum ({minimum}) <= target ({target})"]
    labels, lock = Path(labels_path), Path(lock_path)
    if not labels.is_file():
        return [f"human labels {labels.as_posix()} not found"]
    if not lock.is_file():
        return [f"human-label lock {lock.as_posix()} not found (labels must be hash-locked before judges run)"]
    try:
        rows = read_jsonl(labels)
    except (OSError, ValueError) as exc:
        return [f"human labels are not valid JSONL: {type(exc).__name__}"]
    problems: list[str] = []
    for pos, row in enumerate(rows, start=1):
        where = f"row {pos}"
        if set(row) != set(LABEL_FIELDS):
            problems.append(f"{where}: fields {sorted(row)} differ from the contract {sorted(LABEL_FIELDS)}")
            continue
        bad = [k for k, t in LABEL_FIELDS.items() if not isinstance(row[k], t)]
        if bad:
            problems.append(f"{where}: fields {bad} have the wrong type")
        elif not row["id"].strip() or not row["annotator"].strip():
            problems.append(f"{where}: empty id or annotator")
        elif row["verdict_system"] not in VALID_LABELS:
            problems.append(f"{where}: verdict_system is not one of {list(VALID_LABELS)}")
        if len(problems) >= 10:
            break
    ids = [str(r.get("id")) for r in rows]
    dupes = sorted(i for i, c in Counter(ids).items() if c > 1)
    if dupes:
        problems.append(f"duplicate ids {dupes[:3]}")
    if len(rows) < minimum:
        problems.append(f"{len(rows)} labels; need at least {minimum} before a full judge run (target {target})")
    elif len(rows) > target:
        problems.append(f"{len(rows)} labels; more than the {target} planned blind slots")
    if expected_ids is not None:
        extra = sorted(set(ids) - set(expected_ids))
        if extra:
            problems.append(f"{len(extra)} label id(s) are not items of this run (e.g. {extra[:3]})")
    if lock.read_text(encoding="utf-8").strip() != sha256_file(labels):
        problems.append("labels changed after they were locked (sha256 differs from the lock)")
    return problems


def calibration_summary(
    rows: list[dict[str, Any]], minimum: int = MIN_HUMAN_LABELS, target: int = TARGET_HUMAN_LABELS
) -> dict[str, Any]:
    """Minimum, target and actual counts, coverage per stratum, and the limitations a report must state.

    `decided` counts labels with a preference or a tie (DIRECT/PIVOT/TIE); REVIEW labels are kept and reported but
    carry no preference, so they cannot calibrate a judge's choice."""
    labels = Counter(str(r.get("verdict_system")) for r in rows)
    strata = Counter("devtest" if str(r.get("id")).startswith("flores_devtest_")
                     else "tr-zh" if str(r.get("id")).startswith("rev_") else "diagnostics" for r in rows)
    decided = sum(labels[k] for k in ("DIRECT", "PIVOT", "TIE"))
    limitations = []
    if len(rows) < target:
        limitations.append(f"{len(rows)} of the {target} planned labels: wider confidence intervals than planned")
    if decided < minimum:
        limitations.append(f"only {decided} labels carry a decision (the rest are REVIEW), below the {minimum} floor "
                           "in practice; treat human-vs-judge agreement as indicative only")
    return {
        "minimum_required": minimum,
        "target": target,
        "completed": len(rows),
        "meets_minimum": len(rows) >= minimum,
        "coverage_of_target": round(len(rows) / target, 4) if target else None,
        "decided": decided,
        "review": labels["REVIEW"],
        "by_label": {k: labels[k] for k in VALID_LABELS},
        "by_stratum": dict(sorted(strata.items())),
        "limitations": limitations,
    }


def construct_statement(rows: list[dict[str, Any]], professor_approval: str | None) -> dict[str, Any]:
    """What the human labels measure, stated honestly per scope."""
    scopes = sorted({str(r.get("scope")) for r in rows})
    bilingual = all(s in BILINGUAL_SCOPES for s in scopes)
    approved = bool((professor_approval or "").strip())
    if bilingual:
        claim = "bilingual source-based calibration"
    elif approved:
        claim = "alternative calibration construct approved by the professor (see approval)"
    else:
        claim = ("NOT bilingual Chinese-Turkish calibration: the labels are blind monolingual Turkish judgements (no "
                 "hop-2 EN->TR pass was run), a different construct; report as a sanity check only")
    return {"scopes": scopes, "bilingual": bilingual, "professor_approval": professor_approval or None,
            "claim": claim}


def labels_by_direction(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """zh-tr labels (FLORES+ devtest and diag_*) and tr-zh labels (rev_*), reported separately."""
    out: dict[str, list[dict[str, Any]]] = {"zh-tr": [], "tr-zh": []}
    for r in rows:
        out["tr-zh" if str(r["id"]).startswith("rev_") else "zh-tr"].append(r)
    return out
