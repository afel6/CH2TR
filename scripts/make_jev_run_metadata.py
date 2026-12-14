#!/usr/bin/env python3
"""Build results/exploratory_judges/jev/run_metadata.json from committed, text-free inputs only.

Inputs (all committed):
- results/judgments_safe/run_20261214T074301Z.json: safe run manifest (times, hashes, counts) and judge metadata;
- results/exploratory_judges/jev/usage.jsonl: one row per Jev call (round, start time, model, ok, attempts, tokens;
  no ids and no text), copied from the run's local usage log with these keys only;
- configs/judges.yaml (jev_judge): endpoint, budget_usd and max_cost_per_call_usd;
- results/exploratory_judges/jev/kappa_report.json and evals/human_blind_labels.jsonl.
The run's --workers value is not stored in any of these; it is the 4 recorded in docs/decisions.md (2026-12-14, Run).

--check compares the built file byte for byte with the committed one (exit 1 on a difference, line endings
included). Exit 2 on a missing, unreadable or malformed input, or an incomplete run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from ch2tr.utils.hashing import read_jsonl

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "run_20261214T074301Z"
OUT = "results/exploratory_judges/jev/run_metadata.json"
KAPPA_REPORT = "results/exploratory_judges/jev/kappa_report.json"
WORKERS = 4  # docs/decisions.md, 2026-12-14 entry, "Run": --workers 4
USD_PER_MILLION_INPUT_TOKENS = 0.042  # output tokens free; docs.typesafe.ai/models.md, checked 2026-12-14
PRICE_BASIS = "USD 0.042 per million input tokens, output tokens free (docs.typesafe.ai/models.md, checked 2026-12-14)"
WHAT = ("Live Jev (TypeSafe AI) exploratory judge run on the 100 human-labelled items: a late addendum made after the "
        "09:00 (UTC+3) 14 December 2026 submission deadline; not part of tag submission-2026-12-14")
ROUND_WORDS = ("zero", "one", "two", "three")


def _tst_note(created_utc: str) -> str:
    tst = datetime.strptime(created_utc, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=3)
    return f"UTC; Istanbul (TST) is UTC+3, so the run took place at {tst:%H:%M} TST on {tst:%Y-%m-%d}"


def _exclusions(manifest: dict[str, Any], items: int, calls_failed: int, human: list[dict[str, Any]]) -> str:
    if manifest["completed_counts"] != manifest["expected_counts"] or calls_failed:
        raise ValueError("incomplete run: completed_counts differ from expected_counts or a call failed")
    n_review = sum(1 for h in human if h.get("verdict_system") == "REVIEW")
    return (f"none: every one of the {items} items has all {ROUND_WORDS[len(manifest['rounds'])]} rounds; REVIEW "
            f"verdicts are kept and count as disagreement with a decided human label (the humans gave {n_review} "
            "REVIEW)")


def build(root: Path) -> dict[str, Any]:
    export = json.loads((root / f"results/judgments_safe/{RUN_ID}.json").read_text(encoding="utf-8"))
    manifest, judge = export["manifest"], export["judges"][0]
    usage = read_jsonl(root / "results/exploratory_judges/jev/usage.jsonl")
    cfg = yaml.safe_load((root / "configs/judges.yaml").read_text(encoding="utf-8"))["judges"]["jev_judge"]
    kappa = json.loads((root / KAPPA_REPORT).read_text(encoding="utf-8"))
    human = read_jsonl(root / "evals/human_blind_labels.jsonl")
    main_kappa = kappa["human_vs_llm_kappa"]["by_council_decision"]["reference_free_final"]

    calls_ok = sum(1 for u in usage if u["ok"])
    input_tokens = sum(int(u["input_tokens"]) for u in usage)
    items = len(export["council"])
    return {
        "what": WHAT,
        "run_id": manifest["run_id"],
        "created_utc": manifest["created_utc"],
        "finished_utc": manifest["finished_utc"],
        "timezone_note": _tst_note(manifest["created_utc"]),
        "duration_sec": manifest["duration_sec"],
        "git_commit": manifest["git_commit"],
        "mode": manifest["mode"],
        "direction": manifest["direction"],
        "prompt_version": manifest["prompt_version"],
        "protocol_version": manifest["protocol_version"],
        "judge": {
            **{k: judge[k] for k in ("name", "provider", "model", "role", "flores_allowed")},
            "settings": {k: cfg[k] for k in ("budget_usd", "endpoint", "max_cost_per_call_usd")},
        },
        "model_reported_by_service": dict(Counter(u["model"] for u in usage)),
        "input_file_sha256": manifest["input_file_sha256"],
        "human_labels_sha256": manifest["human_labels_sha256"],
        "config_sha256": manifest["config_sha256"],
        "items": items,
        "expected_counts": manifest["expected_counts"],
        "completed_counts": manifest["completed_counts"],
        "calls": len(usage),
        "calls_ok": calls_ok,
        "calls_failed": len(usage) - calls_ok,
        "attempts_histogram": {str(k): v for k, v in sorted(Counter(int(u["attempts"]) for u in usage).items())},
        "retries": sum(int(u["attempts"]) - 1 for u in usage),
        "workers": WORKERS,
        "input_tokens_total": input_tokens,
        "output_tokens_total": sum(int(u["output_tokens"]) for u in usage),
        "cost_usd_at_list_price": round(input_tokens * USD_PER_MILLION_INPUT_TOKENS / 1e6, 5),
        "price_basis": PRICE_BASIS,
        "worst_case_reserved_usd": round(len(usage) * cfg["max_cost_per_call_usd"], 4),
        "exclusions": _exclusions(manifest, items, len(usage) - calls_ok, human),
        "kappa_report": KAPPA_REPORT,
        "human_vs_jev_devtest": {k: main_kappa[k] for k in ("kappa", "po", "pe", "n", "ci95")},
    }


def render(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or check the Jev run metadata file.")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--check", action="store_true", help="Compare with the committed file instead of writing")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        text = render(build(root))
    except (OSError, ValueError) as exc:  # a missing, unreadable or malformed input, or an incomplete run
        print(f"make_jev_run_metadata: {exc}", file=sys.stderr)
        return 2
    target = root / OUT
    if args.check:
        same = target.is_file() and target.read_bytes() == text.encode("utf-8")
        print(f"{OUT}: {'MATCH' if same else 'DIFFERS'} (rebuilt from committed inputs)")
        return 0 if same else 1
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
