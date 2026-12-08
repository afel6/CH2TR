"""Diagnostics IO and schema validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ch2tr.schemas.validators import validate_diagnostic_record
from ch2tr.utils.hashing import read_jsonl


DIAGNOSTIC_ID_PREFIXES = ("diag_", "rev_")


def is_diagnostic_id(item_id: str) -> bool:
    """Diagnostics (Chinese-original) are a separate stratum, never pooled into devtest headline results."""
    return str(item_id).startswith(DIAGNOSTIC_ID_PREFIXES)


def load_diagnostics(path: str | Path) -> list[dict[str, Any]]:
    """Load and validate a diagnostic JSONL file."""
    records = read_jsonl(path)
    seen_ids: set[str] = set()
    for idx, rec in enumerate(records, start=1):
        errs = validate_diagnostic_record(rec)
        if errs:
            raise ValueError(f"Diagnostic record #{idx} ({rec.get('id')}) invalid: {'; '.join(errs)}")
        rec_id = rec["id"]
        if rec_id in seen_ids:
            raise ValueError(f"Duplicate diagnostic id: {rec_id}")
        seen_ids.add(rec_id)
    return records
