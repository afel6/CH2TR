#!/usr/bin/env python3
"""One command for the live NIM judge run and the κ report.

1. The locked pairs file (--pairs, the direct/pivot candidates without source text) must exist and its SHA-256
   must equal inputs.paired_sha256 in results/human_blind_reconstruction.json.
2. The FLORES+ source file (--sources, id / source_zh / reference_tr) must exist; every source and reference must
   hash to its sha256_src / sha256_ref in data/splits/test_300.ids.jsonl, and every pairs id must be one of its ids.
3. Pairs and sources are joined by id into the judge input outputs/judgments/judge_input_test_300.jsonl (git-ignored,
   written atomically), which is passed to scripts/05_run_judges.py (nim_judge, prompt v1); then
   scripts/06_compute_kappa.py runs on the run directory that call created. --dry-run passes --dry-run to 05 and
   skips 06; --workers N (default 1) is passed to 05 as --workers N.
Prints only file names, line counts, hashes and counts, never text. Children run from the repo root.

Exit codes: 3 pairs or sources file missing or unreadable, or the judge input cannot be written; 4 pairs hash
mismatch, locked hash unreadable, or the sources fail the split-hash or id check; 5 the new run directory cannot be
identified; otherwise the exit code of 05 (when non-zero, or 0 after a --dry-run) or 06.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from ch2tr.judging.pairs import PairBuildError, _atomic_write, _sources
from ch2tr.utils.hashing import read_jsonl

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PAIRS = "outputs/judgments/paired_test_300.jsonl"
DEFAULT_SOURCES = "data/raw/test_300.jsonl"
JUDGE_INPUT = "outputs/judgments/judge_input_test_300.jsonl"
OUTPUT_DIR = "outputs/judgments"
LOCK_FILE = "results/human_blind_reconstruction.json"
EXPECTED_IDS = "data/splits/test_300.ids.jsonl"
DIRECTION = "zh-tr"
EXIT_INPUT_UNAVAILABLE = 3
EXIT_HASH_BLOCKED = 4
EXIT_RUN_DIR_UNKNOWN = 5


class Blocked(Exception):
    """The run cannot go on: the message is printed as one line and the runner exits with `code`."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def judge_argv(input_arg: str, dry_run: bool, workers: int = 1) -> list[str]:
    argv = [sys.executable, "scripts/05_run_judges.py", "--judges", "nim_judge", "--prompt-version", "v1",
            "--input", input_arg, "--output-dir", OUTPUT_DIR]
    if workers != 1:
        argv = [*argv, "--workers", str(workers)]
    return [*argv, "--dry-run"] if dry_run else argv


def kappa_argv(run_dir: str) -> list[str]:
    return [sys.executable, "scripts/06_compute_kappa.py", "--judgments-dir", run_dir, "--expected-ids", EXPECTED_IDS]


def read_pairs(pairs_arg: str) -> bytes:
    try:
        with open(ROOT / pairs_arg, "rb") as f:
            return f.read()
    except FileNotFoundError:
        raise Blocked(EXIT_INPUT_UNAVAILABLE, f"BLOCKED: pairs file {pairs_arg} not found; place "
                      "paired_test_300.jsonl there (docs/open-items.md)") from None
    except OSError:
        raise Blocked(EXIT_INPUT_UNAVAILABLE, f"BLOCKED: pairs file {pairs_arg} is not a readable file") from None


def locked_sha256() -> object:
    try:
        with open(ROOT / LOCK_FILE, encoding="utf-8") as f:
            return json.load(f)["inputs"]["paired_sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: cannot read inputs.paired_sha256 from {LOCK_FILE}") from None


def pair_rows(data: bytes) -> list[dict[str, Any]]:
    """The rows of the hash-checked bytes (split on LF only; blank lines skipped)."""
    try:
        rows = [json.loads(line) for line in data.decode("utf-8").split("\n") if line.strip()]
    except ValueError:  # bytes that are not UTF-8, or a line that is not JSON
        raise Blocked(EXIT_HASH_BLOCKED, "BLOCKED: the pairs file is not JSONL") from None
    if not all(isinstance(r, dict) for r in rows):
        raise Blocked(EXIT_HASH_BLOCKED, "BLOCKED: the pairs file has a line that is not a JSON object")
    return rows


def checked_sources(sources_arg: str) -> dict[str, tuple[str, str]]:
    """id -> (source_zh, reference_tr), after every row is checked against the committed split hashes."""
    path = ROOT / sources_arg
    try:
        path.open("rb").close()
    except FileNotFoundError:
        raise Blocked(EXIT_INPUT_UNAVAILABLE, f"BLOCKED: FLORES+ source file {sources_arg} not found; Omar Alzyod "
                      "(Phase-3 runner) or Almutesim (FLORES+ access) places it there (docs/open-items.md)") from None
    except OSError:
        raise Blocked(EXIT_INPUT_UNAVAILABLE, f"BLOCKED: source file {sources_arg} is not a readable file") from None
    try:
        expected = read_jsonl(ROOT / EXPECTED_IDS)
    except (OSError, ValueError):
        raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: cannot read {EXPECTED_IDS}") from None
    try:
        return _sources(path, DIRECTION, expected)
    except PairBuildError as exc:
        raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: {sources_arg}: {exc}") from None


def joined_rows(pairs: list[dict[str, Any]], sources: dict[str, tuple[str, str]]) -> list[dict[str, Any]]:
    missing = sum(not (isinstance(p.get("id"), str) and p["id"] in sources) for p in pairs)
    if missing:
        raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: {missing} of {len(pairs)} pairs ids are not in the source file "
                      f"and {EXPECTED_IDS}")
    return [p | {"source_zh": sources[p["id"]][0], "reference_tr": sources[p["id"]][1]} for p in pairs]


def prepare_judge_input(pairs_arg: str, sources_arg: str) -> None:
    """Check the pairs and sources, then write the joined judge input; prints counts and hashes only."""
    data = read_pairs(pairs_arg)
    got = hashlib.sha256(data).hexdigest()
    want = locked_sha256()
    if got != want:
        raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: sha256 {got} != locked paired_sha256 {want}")
    pairs = pair_rows(data)
    print(f"Pairs: {len(pairs)} rows, sha256 {got} (locked paired_sha256)")
    sources = checked_sources(sources_arg)
    print(f"Sources: {len(sources)} ids checked against {EXPECTED_IDS}, 0 mismatches")
    rows = joined_rows(pairs, sources)
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    try:
        (ROOT / OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
        _atomic_write(ROOT / JUDGE_INPUT, payload)
    except OSError as exc:  # the OS reason only: str(exc) can carry a full temp path
        raise Blocked(EXIT_INPUT_UNAVAILABLE,
                      f"BLOCKED: cannot write {JUDGE_INPUT}: {exc.strerror or type(exc).__name__}") from None
    print(f"Judge input: {JUDGE_INPUT}, {len(rows)} lines, sha256 {hashlib.sha256(payload).hexdigest()}")


def run_dir_names() -> set[str]:
    return {p.name for p in (ROOT / OUTPUT_DIR).glob("run_*") if p.is_dir()}


def new_run_dir(before: set[str]) -> str:
    created = sorted(run_dir_names() - before)
    if len(created) != 1:
        raise Blocked(EXIT_RUN_DIR_UNKNOWN, f"ERROR: expected one new {OUTPUT_DIR}/run_* directory from "
                      f"05_run_judges.py, found {len(created)}")
    return f"{OUTPUT_DIR}/{created[0]}"


def run_child(argv: list[str]) -> int:
    return subprocess.run(argv, cwd=ROOT, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Live NIM judge run (05) and kappa report (06) on the locked pairs "
                                     "joined with the checked FLORES+ sources.")
    parser.add_argument("--pairs", default=DEFAULT_PAIRS, help="locked pairs file, relative to the repo root")
    parser.add_argument("--sources", default=DEFAULT_SOURCES, help="FLORES+ source file, relative to the repo root")
    parser.add_argument("--dry-run", action="store_true", help="pass --dry-run to 05 (10 items) and skip 06")
    parser.add_argument("--workers", type=int, default=1, help="concurrent judge calls, passed to 05 (default 1)")
    args = parser.parse_args(argv)
    try:
        prepare_judge_input(args.pairs, args.sources)
        before = run_dir_names()
        code = run_child(judge_argv(JUDGE_INPUT, args.dry_run, args.workers))
        if code != 0:
            return code
        run_dir = new_run_dir(before)
    except Blocked as exc:
        print(exc)
        return exc.code
    print(f"Run directory: {run_dir}")
    if args.dry_run:
        print("06_compute_kappa.py skipped (--dry-run)")
        return 0
    return run_child(kappa_argv(run_dir))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")  # a path outside the console code page prints escaped
    sys.exit(main())
