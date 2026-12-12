#!/usr/bin/env python3
"""Run stateless Rounds 1–3 LLM-as-a-Judge council (with 10-item dry-run mode)."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from ch2tr.judging.council import (
    JudgeClient,
    LiveAnthropicJudge,
    LiveGeminiJudge,
    LiveOpenAICompatibleJudge,
    MockJudgeClient,
    human_label_lock_problem,
    live_judge_blockers,
    max_attempts_from_config,
    run_judge_rounds,
)
from ch2tr.utils.env import load_env_file
from ch2tr.utils.hashing import read_jsonl
from ch2tr.utils.logging import die


STOP_NOTE = "Agents stop here and record it in BLOCKED.md; never request, paste or store keys."
ROOT = Path(__file__).resolve().parents[1]
LIVE_BUILDER_KEYS = {
    "nim_judge": ("model", "base_url", "api_key_env"),
    "claude_judge": ("model", "api_key_env"),
    "gemini_judge": ("model", "api_key_env"),
}
TEAM_DIAGNOSTICS = tuple(
    ROOT / "data/diagnostics" / f for f in ("zh_tr_diagnostics.jsonl", "zh_tr_diagnostics_reverse.jsonl")
)


def _one_line(exc: BaseException) -> str:
    return " ".join(str(getattr(exc, "strerror", None) or exc).split())


def _load_config(config_path: str) -> dict[str, Any]:
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
    except OSError as exc:
        die(f"Cannot read judge config {config_path}: {_one_line(exc)}", exit_code=2)
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        die(f"Judge config {config_path} is not valid YAML: {_one_line(exc)}", exit_code=2)
    if not isinstance(cfg, dict):
        die(f"Judge config {config_path} must be a YAML mapping", exit_code=2)
    return cfg


def _read_items(input_path: str) -> list[dict[str, Any]]:
    try:
        return read_jsonl(input_path)
    except OSError as exc:
        die(f"Cannot read judge input {input_path}: {_one_line(exc)}", exit_code=2)
    except ValueError as exc:  # a line that is not valid JSON or not a JSON object, or bytes that are not UTF-8
        die(f"Judge input {input_path} is not valid JSONL: {_one_line(exc)}", exit_code=2)


def _live_judge_configs(cfg: dict[str, Any], names: list[str], config_path: str) -> dict[str, dict[str, Any]]:
    """Each named judge's settings, with the keys its client builder reads; exit 2 naming the first gap."""
    jcfg = cfg.get("judges")
    if not isinstance(jcfg, dict):
        die(f"Judge config {config_path}: section 'judges' must be a mapping", exit_code=2)
    for name in names:
        entry = jcfg.get(name)
        if not isinstance(entry, dict):
            die(f"Judge config {config_path}: 'judges.{name}' must be a mapping", exit_code=2)
        missing = [k for k in LIVE_BUILDER_KEYS[name] if not isinstance(entry.get(k), str) or not entry.get(k)]
        if missing:
            die(f"Judge config {config_path}: 'judges.{name}' needs non-empty {', '.join(missing)}", exit_code=2)
    return {name: jcfg[name] for name in names}


def _build_live_judges(cfg: dict[str, Any], dry_run: bool, config_path: str) -> list[JudgeClient]:
    """Build live judges; a live --dry-run builds only the NIM judge (needs only NVIDIA_API_KEY)."""
    names = ["nim_judge"] if dry_run else ["nim_judge", "claude_judge", "gemini_judge"]
    jcfg = _live_judge_configs(cfg, names, config_path)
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
    cfg = _load_config(args.config)
    max_attempts = max_attempts_from_config(cfg)

    if not args.mock:
        load_env_file(".env")  # keys live only in the gitignored local .env (Raouf fills it)
        if not args.dry_run:
            problem = human_label_lock_problem(args.human_labels, args.human_labels_lock)
            if problem:
                die(f"Full judge run blocked: {problem}. {STOP_NOTE}", exit_code=2)

    items = _read_items(args.input)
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
        judges = _build_live_judges(cfg, dry_run=args.dry_run, config_path=args.config)

    team_items = {(str(r["source_zh"]), str(r["reference_tr"])) for path in TEAM_DIAGNOSTICS for r in read_jsonl(path)}
    result = run_judge_rounds(
        items=items, judges=judges, output_dir=args.output_dir, team_items=team_items, max_attempts=max_attempts
    )
    for name, n in result["withheld_items"].items():
        print(f"{name}: {n} FLORES+ item(s) withheld; it judges team diagnostics only (FLORES+ never goes to Gemini)")
    print(f"Judge run complete: dir={result['run_dir']} records={result['total_records']}")
    finals = Counter(str(r["final"]) for r in read_jsonl(result["council_file"]))
    print("Council final labels: " + " ".join(f"{label}={n}" for label, n in sorted(finals.items())))


if __name__ == "__main__":
    main()
