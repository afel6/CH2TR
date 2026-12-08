#!/usr/bin/env python3
"""Run stateless Rounds 1–3 LLM-as-a-Judge council (with 10-item dry-run mode)."""

from __future__ import annotations

import argparse

import yaml

from ch2tr.judging.council import (
    JudgeClient,
    LiveAnthropicJudge,
    LiveGeminiJudge,
    LiveOpenAICompatibleJudge,
    MockJudgeClient,
    run_judge_rounds,
)
from ch2tr.utils.hashing import read_jsonl
from ch2tr.utils.logging import die


def _build_live_judges(config_path: str, dry_run: bool) -> list[JudgeClient]:
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    jcfg = cfg["judges"]
    judges: list[JudgeClient] = [
        LiveOpenAICompatibleJudge(
            name="nim_judge",
            model=jcfg["nim_judge"]["model"],
            base_url=jcfg["nim_judge"]["base_url"],
            api_key_env=jcfg["nim_judge"]["api_key_env"],
        ),
        LiveAnthropicJudge(
            name="claude_judge",
            model=jcfg["claude_judge"]["model"],
            api_key_env=jcfg["claude_judge"]["api_key_env"],
        ),
        LiveGeminiJudge(
            name="gemini_judge",
            model=jcfg["gemini_judge"]["model"],
            api_key_env=jcfg["gemini_judge"]["api_key_env"],
        ),
    ]
    return judges[:1] if dry_run else judges


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CH2TR LLM-as-a-Judge council.")
    parser.add_argument("--input", required=True, help="Paired JSONL with id, source_zh, reference_tr, direct_tr, pivot_tr")
    parser.add_argument("--config", default="configs/judges.yaml")
    parser.add_argument("--output-dir", default="outputs/judgments")
    parser.add_argument("--dry-run", action="store_true", help="10 items, 1 judge, end-to-end schema check")
    parser.add_argument("--mock", action="store_true", help="Offline deterministic mock judge(s)")
    args = parser.parse_args()

    items = read_jsonl(args.input)
    if args.dry_run:
        items = items[:10]
    if not items:
        die(f"No judge items found in {args.input}", exit_code=2)

    if args.mock:
        judges: list[JudgeClient] = [MockJudgeClient("mock_judge_1")] if args.dry_run else [
            MockJudgeClient("mock_nim"),
            MockJudgeClient("mock_claude"),
            MockJudgeClient("mock_gemini"),
        ]
    else:
        judges = _build_live_judges(args.config, dry_run=args.dry_run)

    result = run_judge_rounds(items=items, judges=judges, output_dir=args.output_dir)
    print(f"Judge run complete: dir={result['run_dir']} records={result['total_records']}")


if __name__ == "__main__":
    main()
