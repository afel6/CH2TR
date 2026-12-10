"""Human calibration gate: verify the blind human labels before any judge result is shown or compared.

The labels file (`evals/human_blind_labels.jsonl`) and its SHA-256 lock (`results/human_blind_labels.sha256`) are
produced by Raouf's blind export (PR #8, `scripts/human_blind_labels.py export`). This module never writes, edits
or generates labels; it only checks them:

  * every row has exactly the contract fields with the right types and a valid system label;
  * ids are unique, and (when an expected id list is given) cover exactly the expected items;
  * the count equals the expected count (100 = 60 devtest + 40 diagnostics in the current plan);
  * the file's SHA-256 equals the lock;
  * independence: a full judge run records the lock hash in its manifest when it starts, and the report step
    (`06_compute_kappa.py`) compares human and judge labels only when the labels file still has that hash, i.e.
    the labels were final before the judges ran and have not changed since.

Construct: the planned labels are hop-2 EN->TR adequacy plus monolingual Turkish fluency, not bilingual zh->tr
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
DEFAULT_EXPECTED_LABELS = 100


def label_problems(
    labels_path: str | Path,
    lock_path: str | Path,
    expected_count: int | None = DEFAULT_EXPECTED_LABELS,
    expected_ids: Collection[str] | None = None,
) -> list[str]:
    """Every reason the human labels are not a valid, locked calibration set. Empty list = verified."""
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
    if expected_count is not None and len(rows) != expected_count:
        problems.append(f"{len(rows)} labels; expected exactly {expected_count}")
    if expected_ids is not None:
        missing = sorted(set(expected_ids) - set(ids))
        extra = sorted(set(ids) - set(expected_ids))
        if missing or extra:
            problems.append(f"coverage differs from the expected items (missing {missing[:3]}, extra {extra[:3]})")
    if lock.read_text(encoding="utf-8").strip() != sha256_file(labels):
        problems.append("labels changed after they were locked (sha256 differs from the lock)")
    return problems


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
        claim = ("NOT bilingual Chinese-Turkish calibration: hop-2 EN->TR adequacy and monolingual Turkish fluency "
                 "measure a different construct; report as a sanity check only")
    return {"scopes": scopes, "bilingual": bilingual, "professor_approval": professor_approval or None,
            "claim": claim}


def labels_by_direction(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """zh-tr labels (FLORES+ devtest and diag_*) and tr-zh labels (rev_*), reported separately."""
    out: dict[str, list[dict[str, Any]]] = {"zh-tr": [], "tr-zh": []}
    for r in rows:
        out["tr-zh" if str(r["id"]).startswith("rev_") else "zh-tr"].append(r)
    return out
