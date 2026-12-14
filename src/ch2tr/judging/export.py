"""Allowlist-based safe export of a judge run, and the ID-only queue for bilingual review.

Raw judge rows stay local and gitignored: their free-text fields (rationale, errors_A/B, conflict_note) were written
by a model that saw FLORES+ text and can quote it. The safe export copies only fields named in SAFE_ROW_FIELDS whose
values are ids, labels, booleans, hashes, counts or codes from a closed list (ch2tr.schemas.validators). Any value
that is not of the expected shape is dropped, so a model cannot smuggle text into an exported field.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from ch2tr.judging.manifest import SYNTHETIC_BANNER, atomic_write_json
from ch2tr.schemas.validators import (
    CONFLICT_TYPES,
    ERROR_CODES,
    RUN_PROMPT_VERSIONS,
    VALID_SYSTEM_LABELS,
    VALID_VERDICTS,
)

_SHA = re.compile(r"\A[0-9a-f]{64}\Z")
_ID = re.compile(r"\A[A-Za-z0-9_.\-]{1,64}\Z")
_NAME = re.compile(r"\A[A-Za-z0-9_.:/\-]{1,80}\Z")


def _is_id(v: Any) -> bool:
    return isinstance(v, str) and bool(_ID.match(v))


def _is_name(v: Any) -> bool:
    return isinstance(v, str) and bool(_NAME.match(v))


def _codes(allowed: tuple[str, ...]):
    return lambda v: isinstance(v, list) and all(isinstance(x, str) and x in allowed for x in v)


SAFE_ROW_FIELDS: dict[str, Any] = {
    "id": _is_id,
    "round": lambda v: v in (1, 2, 3),
    "judge": _is_name,
    "model": _is_name,
    "direction": lambda v: v in ("zh-tr", "tr-zh"),
    "prompt_version": lambda v: v in RUN_PROMPT_VERSIONS,
    "verdict": lambda v: v in VALID_VERDICTS,
    "verdict_system": lambda v: v in VALID_SYSTEM_LABELS,
    "target_lang_ok_A": lambda v: isinstance(v, bool),
    "target_lang_ok_B": lambda v: isinstance(v, bool),
    "error_codes_A": _codes(ERROR_CODES),
    "error_codes_B": _codes(ERROR_CODES),
    "source_ref_conflict": lambda v: isinstance(v, bool),
    "conflict_types": _codes(CONFLICT_TYPES),
    "prompt_sha256": lambda v: isinstance(v, str) and bool(_SHA.match(v)),
    "attempts": lambda v: type(v) is int and v >= 1,
    "batch_size": lambda v: type(v) is int and v >= 1,
    "rationale_redacted": lambda v: isinstance(v, bool),
}
REVIEW_REASON_RE = re.compile(r"\A[a-z0-9_]{1,40}\Z")
SAFE_COUNCIL_FIELDS: dict[str, Any] = {
    "id": _is_id,
    "direction": lambda v: v in ("zh-tr", "tr-zh"),
    "stratum": lambda v: v in ("devtest", "diagnostics"),
    "judges": lambda v: isinstance(v, list) and all(_is_name(x) for x in v),
    "r1_council": lambda v: v in VALID_SYSTEM_LABELS,
    "r2_council": lambda v: v in VALID_SYSTEM_LABELS,
    "r3_council": lambda v: v in VALID_SYSTEM_LABELS,
    "final": lambda v: v in VALID_SYSTEM_LABELS,
    "source_ref_conflict_any": lambda v: isinstance(v, bool),
    "r3_preference_change": lambda v: isinstance(v, bool),
    "needs_human_review": lambda v: isinstance(v, bool),
    "review_reasons": lambda v: isinstance(v, list) and all(isinstance(x, str) and REVIEW_REASON_RE.match(x) for x in v),
    "position_inconsistent_judges": lambda v: isinstance(v, list) and all(_is_name(x) for x in v),
}
SAFE_MANIFEST_FIELDS = (
    "run_id", "created_utc", "finished_utc", "duration_sec", "status", "mode", "direction", "protocol_version",
    "prompt_version", "prompt_template_sha256", "items_sha256", "config_sha256", "input_file_sha256", "git_commit",
    "rounds", "max_attempts", "expected_counts", "completed_counts", "retry_counts", "withheld_items",
    "human_labels_sha256", "output_sha256", "total_records",
)  # fmt: skip


def safe_row(row: dict[str, Any], allow: dict[str, Any] = SAFE_ROW_FIELDS) -> dict[str, Any]:
    """Only allowlisted fields whose value has the expected shape."""
    return {k: row[k] for k, ok in allow.items() if k in row and ok(row[k])}


def _vote_map_ok(v: Any) -> bool:
    return isinstance(v, dict) and all(_is_name(k) and x in VALID_SYSTEM_LABELS for k, x in v.items())


def safe_council_row(row: dict[str, Any]) -> dict[str, Any]:
    out = safe_row(row, SAFE_COUNCIL_FIELDS)
    for key in ("r1_votes", "r2_votes", "r3_votes"):
        if _vote_map_ok(row.get(key)):
            out[key] = row[key]
    return out


def build_safe_export(
    manifest: dict[str, Any], rounds: dict[str, list[dict[str, Any]]], council: list[dict[str, Any]],
    judge_meta: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """One JSON document: safe manifest fields, safe judge rows per round file, safe council rows."""
    synthetic = manifest.get("mode") != "live"
    payload: dict[str, Any] = {
        "export_schema_version": 1,
        "synthetic": synthetic,
        "manifest": {k: manifest[k] for k in SAFE_MANIFEST_FIELDS if k in manifest},
        "judges": [
            {k: j[k] for k in ("name", "provider", "model", "role", "flores_allowed") if k in j}
            for j in (judge_meta if judge_meta is not None else manifest.get("judges", []))
        ],
        "rounds": {name: [safe_row(r) for r in rows] for name, rows in sorted(rounds.items())},
        "council": [safe_council_row(r) for r in council],
    }
    if synthetic:
        payload = {"banner": SYNTHETIC_BANNER, **payload}
    return payload


def write_safe_export(path: str | Path, payload: dict[str, Any]) -> None:
    atomic_write_json(path, payload)


REVIEW_QUEUE_FIELDS = ("id", "direction", "stratum", "final", "r3_council", "review_reasons")


def write_review_queue(path: str | Path, council: list[dict[str, Any]], synthetic: bool) -> int:
    """ID-only CSV of items that need bilingual human review (no text, no rationales). Returns the row count."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [safe_council_row(r) for r in council if r.get("needs_human_review") is True]
    with path.open("w", encoding="utf-8", newline="") as f:
        if synthetic:
            f.write(f"# {SYNTHETIC_BANNER}\n")
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(REVIEW_QUEUE_FIELDS)
        for r in rows:
            writer.writerow([r.get("id", ""), r.get("direction", ""), r.get("stratum", ""), r.get("final", ""),
                             r.get("r3_council", ""), ";".join(r.get("review_reasons", []))])
    return len(rows)
