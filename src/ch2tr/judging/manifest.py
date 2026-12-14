"""Judge-run manifest: non-sensitive metadata for reproducibility, resume checks and report gating.

`run_manifest.json` sits in each run dir. It is written atomically (temp file + os.replace) at the start of a run
(`status: in_progress`), after a stop (`status: incomplete`, with the failure's safe code) and after success
(`status: complete`, with output hashes). It never holds item text, prompts, rationales or keys.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ch2tr.utils.hashing import sha256_file

MANIFEST_FILE = "run_manifest.json"
MANIFEST_SCHEMA_VERSION = 1
PROTOCOL_VERSION = "1.1"  # experiments/PROTOCOL.md; v2 prompts are the proposed v1.2 amendment
STATUSES = ("in_progress", "incomplete", "complete")
MODES = ("mock", "live")
SYNTHETIC_BANNER = "MOCK / SYNTHETIC - NOT EXPERIMENTAL RESULTS"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_commit(cwd: str | Path | None = None) -> str | None:
    """HEAD commit SHA, or None outside a git checkout. A dirty tree is reported with a '-dirty' suffix."""
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, check=True, timeout=10
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=cwd, capture_output=True, text=True, check=True, timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return f"{sha}-dirty" if dirty else sha


def atomic_write_json(path: str | Path, payload: Any) -> None:
    """Write JSON so that readers see either the old file or the complete new one, never a torn write."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_manifest(run_dir: str | Path) -> dict[str, Any] | None:
    path = Path(run_dir) / MANIFEST_FILE
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def output_hashes(run_dir: str | Path, names: list[str]) -> dict[str, str]:
    return {name: sha256_file(Path(run_dir) / name) for name in sorted(names)}


def manifest_problems(manifest: dict[str, Any] | None, run_dir: str | Path) -> list[str]:
    """Reasons a run must not feed a report: missing/incomplete manifest, or outputs changed since the run."""
    if manifest is None:
        return [f"{Path(run_dir).as_posix()} has no {MANIFEST_FILE}; only runs written by 05_run_judges.py are reported"]
    problems = []
    if manifest.get("status") != "complete":
        problems.append(f"run status is {manifest.get('status')!r}, not 'complete'")
    if manifest.get("mode") not in MODES:
        problems.append(f"run mode {manifest.get('mode')!r} is not one of {list(MODES)}")
    outputs = manifest.get("output_sha256") or {}
    if manifest.get("status") == "complete" and not outputs:
        problems.append("complete run lists no output hashes")
    for name, digest in outputs.items():
        path = Path(run_dir) / name
        if not path.is_file():
            problems.append(f"output {name} is missing")
        elif sha256_file(path) != digest:
            problems.append(f"output {name} changed after the run (sha256 mismatch)")
    return problems
