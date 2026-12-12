#!/usr/bin/env python3
"""Offline readiness check before the live judge run (ch2tr.judging.readiness).

Prints one line per requirement: READY / BLOCKED / MISSING / INVALID, the owner, and what is needed. Makes no network
or judge call, prints no secret (keys are only reported present/absent) and reads no restricted text. Exit 0 when
every required check is READY, 1 otherwise. --json writes the same result as JSON (no secrets, no text).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ch2tr.judging.readiness import READY, as_json, readiness
from ch2tr.utils.env import load_env_file

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline readiness check for the live CH2TR judge run.")
    parser.add_argument("--config", default=str(ROOT / "configs/judges.yaml"))
    parser.add_argument("--human-labels", default=str(ROOT / "evals/human_blind_labels.jsonl"))
    parser.add_argument("--human-labels-lock", default=str(ROOT / "results/human_blind_labels.sha256"))
    parser.add_argument("--env-file", default=str(ROOT / ".env"), help="read for key presence only (never printed)")
    parser.add_argument("--json", default=None, help="also write the result here")
    args = parser.parse_args(argv)
    load_env_file(args.env_file)
    checks = readiness(ROOT, Path(args.config), Path(args.human_labels), Path(args.human_labels_lock))
    result = as_json(checks)
    width = max(len(c.requirement) for c in checks)
    for c in checks:
        flag = "" if c.required else " (optional)"
        print(f"{c.status:<8} {c.requirement:<{width}}  [{c.owner}]{flag}\n{'':9}{c.detail}")
    verdict = "READY for the full live judge run" if result["ready_for_full_live_run"] else \
        f"NOT READY: {result['n_blocking']} required check(s) are not {READY}"
    print(f"\n{verdict}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["ready_for_full_live_run"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
