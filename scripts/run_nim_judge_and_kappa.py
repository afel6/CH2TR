#!/usr/bin/env python3
"""One command for the live NIM judge run and the κ report.

Checks that the judge input exists and that its SHA-256 equals inputs.paired_sha256 in
results/human_blind_reconstruction.json, then runs scripts/05_run_judges.py (nim_judge, prompt v1) and
scripts/06_compute_kappa.py on the run directory that call created. --dry-run passes --dry-run to 05 and skips 06.
Prints only the input's line count and hash, never its content. Children run from the repo root.

Exit codes: 3 judge input missing or unreadable; 4 hash mismatch or locked hash unreadable; 5 the new run
directory cannot be identified; otherwise the exit code of 05 (when non-zero, or 0 after a --dry-run) or 06.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = "outputs/judgments/paired_test_300.jsonl"
OUTPUT_DIR = "outputs/judgments"
LOCK_FILE = "results/human_blind_reconstruction.json"
EXPECTED_IDS = "data/splits/test_300.ids.jsonl"
EXIT_INPUT_UNAVAILABLE = 3
EXIT_HASH_BLOCKED = 4
EXIT_RUN_DIR_UNKNOWN = 5


class Blocked(Exception):
    """The run cannot go on: the message is printed as one line and the runner exits with `code`."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def judge_argv(input_arg: str, dry_run: bool) -> list[str]:
    argv = [sys.executable, "scripts/05_run_judges.py", "--judges", "nim_judge", "--prompt-version", "v1",
            "--input", input_arg, "--output-dir", OUTPUT_DIR]
    return [*argv, "--dry-run"] if dry_run else argv


def kappa_argv(run_dir: str) -> list[str]:
    return [sys.executable, "scripts/06_compute_kappa.py", "--judgments-dir", run_dir, "--expected-ids", EXPECTED_IDS]


def read_input(input_arg: str) -> bytes:
    try:
        with open(ROOT / input_arg, "rb") as f:
            return f.read()
    except FileNotFoundError:
        raise Blocked(EXIT_INPUT_UNAVAILABLE, f"BLOCKED: judge input {input_arg} not found; place paired_test_300.jsonl "
                      "there (docs/open-items.md)") from None
    except OSError:
        raise Blocked(EXIT_INPUT_UNAVAILABLE, f"BLOCKED: judge input {input_arg} is not a readable file") from None


def locked_sha256() -> object:
    try:
        with open(ROOT / LOCK_FILE, encoding="utf-8") as f:
            return json.load(f)["inputs"]["paired_sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: cannot read inputs.paired_sha256 from {LOCK_FILE}") from None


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
    parser = argparse.ArgumentParser(description="Live NIM judge run (05) and kappa report (06) on the locked judge input.")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="judge input, relative to the repo root")
    parser.add_argument("--dry-run", action="store_true", help="pass --dry-run to 05 (10 items) and skip 06")
    args = parser.parse_args(argv)
    try:
        data = read_input(args.input)
        got = hashlib.sha256(data).hexdigest()
        want = locked_sha256()
        if got != want:
            raise Blocked(EXIT_HASH_BLOCKED, f"BLOCKED: sha256 {got} != locked paired_sha256 {want}")
        print(f"Judge input: {len(data.splitlines())} lines, sha256 {got}")
        before = run_dir_names()
        code = run_child(judge_argv(args.input, args.dry_run))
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
