#!/usr/bin/env python3
"""Run stateless Rounds 1–3 LLM-as-a-Judge council (with 10-item dry-run mode)."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from ch2tr.judging.council import (
    JudgeClient,
    LiveAnthropicJudge,
    LiveGeminiJudge,
    LiveOpenAICompatibleJudge,
    MockJudgeClient,
    human_label_lock_problem,
    live_judge_blockers,
    run_judge_rounds,
)
from ch2tr.utils.env import load_env_file
from ch2tr.utils.hashing import read_jsonl
from ch2tr.utils.logging import die


STOP_NOTE = "Agents stop here and record it in BLOCKED.md; never request, paste or store keys."
ROOT = Path(__file__).resolve().parents[1]
TEAM_DIAGNOSTICS = tuple(
    ROOT / "data/diagnostics" / f for f in ("zh_tr_diagnostics.jsonl", "zh_tr_diagnostics_reverse.jsonl")
)


def _build_live_judges(config_path: str, dry_run: bool) -> list[JudgeClient]:
    """Build live judges; a live --dry-run builds only the NIM judge (needs only NVIDIA_API_KEY)."""
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    jcfg = cfg["judges"]
    names = ["nim_judge"] if dry_run else ["nim_judge", "claude_judge", "gemini_judge"]
    problems = [p for n in names for p in live_judge_blockers(n, jcfg[n])]
    if problems:
        die("Live judges blocked: " + "; ".join(problems) + ". " + STOP_NOTE, exit_code=2)
    builders = {
        "nim_judge": lambda c: LiveOpenAICompatibleJudge(
            name="nim_judge", model=c["model"], base_url=c["base_url"], api_key_env=c["api_key_env"]
        ),
        "claude_judge": lambda c: LiveAnthropicJudge(name="claude_judge", model=c["model"], api_key_env=c["api_key_env"]),
        "gemini_judge": lambda c: LiveGeminiJudge(name="gemini_judge", model=c["model"], api_key_env=c["api_key_env"]),
    }
    return [builders[n](jcfg[n]) for n in names]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CH2TR LLM-as-a-Judge council.")
    parser.add_argument(
        "--input",
        default="outputs/judgments/paired_test_300.jsonl",
        help="Paired JSONL (id, source_zh, reference_tr, direct_tr, pivot_tr); keep under gitignored outputs/",
    )
    parser.add_argument("--config", default="configs/judges.yaml")
    parser.add_argument("--output-dir", default="outputs/judgments")
    parser.add_argument("--dry-run", action="store_true", help="10 items, 1 judge, end-to-end schema check")
    parser.add_argument("--mock", action="store_true", help="Offline deterministic mock judge(s)")
    parser.add_argument("--human-labels", default="evals/human_blind_labels.jsonl")
    parser.add_argument("--human-labels-lock", default="results/human_blind_labels.sha256")
    args = parser.parse_args()

    if not args.mock:
        load_env_file(".env")  # keys live only in the gitignored local .env (Raouf fills it)
        if not args.dry_run:
            problem = human_label_lock_problem(args.human_labels, args.human_labels_lock)
            if problem:
                die(f"Full judge run blocked: {problem}. {STOP_NOTE}", exit_code=2)

    items = read_jsonl(args.input)
    if args.dry_run:
        items = items[:10]
    if not items:
        die(f"No judge items found in {args.input}", exit_code=2)

    if args.mock:
        judges: list[JudgeClient] = [MockJudgeClient("mock_judge_1")] if args.dry_run else [
            MockJudgeClient("mock_nim"),
            MockJudgeClient("mock_claude"),
            MockJudgeClient("mock_gemini", flores_allowed=False),
        ]
    else:
        judges = _build_live_judges(args.config, dry_run=args.dry_run)

    team_items = {(str(r["source_zh"]), str(r["reference_tr"])) for path in TEAM_DIAGNOSTICS for r in read_jsonl(path)}
    result = run_judge_rounds(items=items, judges=judges, output_dir=args.output_dir, team_items=team_items)
    for name, n in result["withheld_items"].items():
        print(f"{name}: {n} FLORES+ item(s) withheld; it judges team diagnostics only (FLORES+ never goes to Gemini)")
    print(f"Judge run complete: dir={result['run_dir']} records={result['total_records']}")


if __name__ == "__main__":
    main()
