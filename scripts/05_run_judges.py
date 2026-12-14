#!/usr/bin/env python3
"""Run stateless Rounds 1–3 LLM-as-a-Judge council (with 10-item dry-run mode, mock mode and resume)."""

from __future__ import annotations

import argparse
import glob
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from ch2tr.judging.calibration import MIN_HUMAN_LABELS, TARGET_HUMAN_LABELS, calibration_summary, label_problems
from ch2tr.judging.council import (
    JudgeClient,
    LiveAnthropicJudge,
    LiveGeminiJudge,
    LiveOpenAICompatibleJudge,
    MockJudgeClient,
    live_authorization_blockers,
    live_judge_blockers,
    max_attempts_from_config,
    run_judge_rounds,
)
from ch2tr.judging.manifest import SYNTHETIC_BANNER
from ch2tr.judging.provenance import DATED_DECISION, load_candidate_inventory, load_trusted_inventory
from ch2tr.schemas.validators import RUN_PROMPT_VERSIONS
from ch2tr.utils.env import load_env_file
from ch2tr.utils.hashing import read_jsonl, sha256_file
from ch2tr.utils.logging import die


STOP_NOTE = ("Stop here and record the open item in docs/open-items.md (stop rule: BLOCKED.md); "
             "never request, paste or store keys.")
ROOT = Path(__file__).resolve().parents[1]
LIVE_BUILDER_KEYS = {
    "nim_judge": ("model", "base_url", "api_key_env"),
    "claude_judge": ("model", "api_key_env"),
    "gemini_judge": ("model", "api_key_env"),
    "jev_judge": ("model", "endpoint", "api_key_env"),  # opt-in only (--judges jev_judge); never a default
}
TEAM_DIAGNOSTICS = tuple(
    ROOT / "data/diagnostics" / f for f in ("zh_tr_diagnostics.jsonl", "zh_tr_diagnostics_reverse.jsonl")
)
SPLIT_FILES = tuple(ROOT / "data/splits" / f for f in ("dev_997.ids.jsonl", "devtest_1012.ids.jsonl"))
DEFAULT_INPUT = {"zh-tr": "outputs/judgments/paired_test_300.jsonl", "tr-zh": "outputs/judgments/paired_reverse.jsonl"}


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


def selected_judges(judge_names: list[str] | None, dry_run: bool) -> list[str]:
    """Live judges of this run: --judges (deduplicated), else all three; a --dry-run defaults to NIM only."""
    if judge_names:
        return list(dict.fromkeys(judge_names))
    return ["nim_judge"] if dry_run else ["nim_judge", "claude_judge", "gemini_judge"]


def prompt_version_from_config(cfg: dict[str, Any], direction: str, override: str | None = None) -> str:
    version = override or cfg.get("prompt_version", "v1")
    if version not in RUN_PROMPT_VERSIONS:
        die(f"prompt_version must be one of {', '.join(RUN_PROMPT_VERSIONS)}, got {version!r}", exit_code=2)
    if direction == "tr-zh" and version in ("v1", "v1-batch", "v1-batch-terse"):
        die("tr-zh runs need prompt_version v2 (the frozen v1 prompts are zh->tr only)", exit_code=2)
    return version


def prompt_blockers(cfg: dict[str, Any], version: str) -> list[str]:
    if version == "v2" and not DATED_DECISION.search(str(cfg.get("prompt_v2_approval") or "")):
        return ["prompt v2 is a proposed PROTOCOL v1.2 amendment: record prompt_v2_approval "
                "'<approved>, Raouf, <YYYY-MM-DD>' or set prompt_version: v1"]
    return []


def _build_live_judges(
    cfg: dict[str, Any], dry_run: bool, config_path: str, prompt_version: str | None = None,
    has_candidate_inventory: bool = True, judge_names: list[str] | None = None,
) -> list[JudgeClient]:
    """Build the live judges named in `judge_names` (--judges), else all three; a --dry-run defaults to NIM only."""
    version = prompt_version or str(cfg.get("prompt_version", "v1"))
    names = selected_judges(judge_names, dry_run)
    jcfg = _live_judge_configs(cfg, names, config_path)
    problems = [p for n in names for p in live_judge_blockers(n, jcfg[n])]
    problems += [p for n in names for p in live_authorization_blockers(n, jcfg[n])]
    problems += prompt_blockers(cfg, version)
    if "gemini_judge" in names and not has_candidate_inventory:
        problems.append("gemini_judge needs --candidate-manifests (translation run manifests of the diagnostics) so "
                        "candidate provenance can be verified before anything is sent to Gemini")
    if "jev_judge" in names:
        from ch2tr.judging.jev import jev_blockers

        problems += jev_blockers(jcfg["jev_judge"])
    if problems:
        die("Live judges blocked: " + "; ".join(problems) + ". " + STOP_NOTE, exit_code=2)
    builders = {
        "nim_judge": lambda c: LiveOpenAICompatibleJudge(
            name="nim_judge", model=c["model"], base_url=c["base_url"], api_key_env=c["api_key_env"],
            prompt_version=version,
        ),
        "claude_judge": lambda c: LiveAnthropicJudge(
            name="claude_judge", model=c["model"], api_key_env=c["api_key_env"], prompt_version=version
        ),
        "gemini_judge": lambda c: LiveGeminiJudge(
            name="gemini_judge", model=c["model"], api_key_env=c["api_key_env"], prompt_version=version
        ),
    }
    if "jev_judge" in names:
        from ch2tr.judging.jev import JevJudge

        # Beside a council Jev is supplementary; alone it is that exploratory run's single judge (never the headline)
        role = "council" if names == ["jev_judge"] else "supplementary"
        builders["jev_judge"] = lambda c: JevJudge("jev_judge", c, role=role)
    return [builders[n](jcfg[n]) for n in names]


def human_label_thresholds(cfg: dict[str, Any]) -> tuple[int, int]:
    """(minimum, target) from `calibration`; refuses a missing, non-integer or inverted pair."""
    cal = cfg.get("calibration") or {}
    minimum = cal.get("min_human_labels", MIN_HUMAN_LABELS)
    target = cal.get("target_human_labels", TARGET_HUMAN_LABELS)
    if type(minimum) is not int or type(target) is not int or not 1 <= minimum <= target:
        die(f"calibration.min_human_labels / target_human_labels must be integers with 1 <= min <= target, got "
            f"{minimum!r} / {target!r}", exit_code=2)
    return minimum, target


MAX_WORKERS = 64  # upper bound on concurrent judge calls per judge-round
MAX_RPM = 600.0  # upper bound on --max-rpm (judge call starts per minute)
MAX_BATCH_SIZE = 20  # upper bound on --batch-size (items per v1-batch call)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CH2TR LLM-as-a-Judge council.")
    parser.add_argument("--input", default=None, help="Paired JSONL (zh-tr: id, source_zh, reference_tr, direct_tr, "
                        "pivot_tr; tr-zh: id, source_tr, reference_zh, direct_zh, pivot_zh); keep under outputs/")
    parser.add_argument("--direction", choices=("zh-tr", "tr-zh"), default="zh-tr")
    parser.add_argument("--config", default="configs/judges.yaml")
    parser.add_argument("--output-dir", default="outputs/judgments")
    parser.add_argument("--dry-run", action="store_true", help="10 items, 1 judge, end-to-end schema check")
    parser.add_argument("--mock", action="store_true", help="Offline deterministic mock judge(s); synthetic only")
    parser.add_argument("--resume", default=None, help="Continue an incomplete run dir (same input/config/judges)")
    parser.add_argument("--candidate-manifests", nargs="*", default=None,
                        help="Translation run-manifest.json files (globs ok) of the diagnostics runs; required for "
                        "a live Gemini judge")
    parser.add_argument("--judges", nargs="+", choices=tuple(LIVE_BUILDER_KEYS), default=None,
                        help="Live judges to run (default: all three; --dry-run: nim_judge). One judge alone gives a "
                        "swap-consistent single-judge verdict, not a council (record that deviation)")
    parser.add_argument("--prompt-version", choices=RUN_PROMPT_VERSIONS, default=None,
                        help="Override prompt_version in the config; v1 is the frozen zh->tr protocol text and needs no "
                        "amendment approval")
    parser.add_argument("--human-labels", default="evals/human_blind_labels.jsonl")
    parser.add_argument("--human-labels-lock", default="results/human_blind_labels.sha256")
    parser.add_argument("--workers", type=int, default=1,
                        help=f"Concurrent calls per judge-round, 1..{MAX_WORKERS} (default 1); verdicts do not change")
    parser.add_argument("--max-rpm", type=float, default=0.0,
                        help=f"At most this many judge call starts per minute, 0..{MAX_RPM:g} (default 0 = no pacing)")
    parser.add_argument("--batch-size", type=int, default=1,
                        help=f"Items per judge call, 1..{MAX_BATCH_SIZE} (default 1); above 1 needs --prompt-version "
                        "v1-batch")
    args = parser.parse_args()
    if not 1 <= args.batch_size <= MAX_BATCH_SIZE:
        die(f"--batch-size must be between 1 and {MAX_BATCH_SIZE}, got {args.batch_size}", exit_code=2)
    if not 1 <= args.workers <= MAX_WORKERS:
        die(f"--workers must be between 1 and {MAX_WORKERS}, got {args.workers}", exit_code=2)
    if not 0 <= args.max_rpm <= MAX_RPM:
        die(f"--max-rpm must be between 0 and {MAX_RPM:g}, got {args.max_rpm:g}", exit_code=2)
    cfg = _load_config(args.config)
    max_attempts = max_attempts_from_config(cfg)
    version = prompt_version_from_config(cfg, args.direction, args.prompt_version)
    if version.startswith("v1-batch") and not args.mock and selected_judges(args.judges, args.dry_run) != ["nim_judge"]:
        die(f"prompt version {version} runs with nim_judge only: pass --judges nim_judge", exit_code=2)
    input_path = args.input or DEFAULT_INPUT[args.direction]

    metadata: dict[str, Any] = {"config_sha256": sha256_file(args.config)}
    if not args.mock:
        load_env_file(".env")  # keys live only in the gitignored local .env (Raouf fills it)
        if not args.dry_run:
            minimum, target = human_label_thresholds(cfg)
            problems = label_problems(args.human_labels, args.human_labels_lock, minimum, target)
            if problems:
                die(f"Full judge run blocked: {'; '.join(problems[:3])}. {STOP_NOTE}", exit_code=2)
            metadata["human_labels_sha256"] = sha256_file(args.human_labels)
            summary = calibration_summary(read_jsonl(args.human_labels), minimum, target)
            metadata["human_calibration"] = {k: summary[k] for k in
                                             ("minimum_required", "target", "completed", "decided", "review")}

    items = _read_items(input_path)
    metadata["input_file_sha256"] = sha256_file(input_path)
    if args.dry_run:
        items = items[:10]
    if not items:
        die(f"No judge items found in {input_path}", exit_code=2)

    inventory = load_trusted_inventory(TEAM_DIAGNOSTICS, [p for p in SPLIT_FILES if p.is_file()], args.direction)
    if args.candidate_manifests:
        paths = sorted({p for pattern in args.candidate_manifests for p in glob.glob(pattern)})
        if not paths:
            die("--candidate-manifests matched no files", exit_code=2)
        try:
            inventory.candidates = load_candidate_inventory(paths, ROOT)
        except (OSError, ValueError, KeyError) as exc:
            die(f"Candidate provenance refused: {_one_line(exc)}", exit_code=2)

    if args.mock:
        print(f"*** {SYNTHETIC_BANNER} ***")
        judges: list[JudgeClient] = [MockJudgeClient("mock_judge_1")] if args.dry_run else [
            MockJudgeClient("mock_nim"),
            MockJudgeClient("mock_claude"),
            MockJudgeClient("mock_gemini", flores_allowed=False),
        ]
    else:
        judges = _build_live_judges(cfg, dry_run=args.dry_run, config_path=args.config, prompt_version=version,
                                    has_candidate_inventory=inventory.candidates is not None,
                                    judge_names=args.judges)

    result = run_judge_rounds(
        items=items, judges=judges, output_dir=args.output_dir, team_items=inventory, max_attempts=max_attempts,
        direction=args.direction, prompt_version=version, mode="mock" if args.mock else "live",
        run_metadata=metadata, resume_dir=args.resume, workers=args.workers,
        max_rpm=args.max_rpm, batch_size=args.batch_size,
    )
    for name, n in result["withheld_items"].items():
        print(f"{name}: {n} non-diagnostic (restricted) item(s) withheld; it judges trusted team diagnostics only")
    print(f"Judge run complete ({'mock' if args.mock else 'live'}): dir={result['run_dir']} records={result['total_records']}")
    finals = Counter(str(r["final"]) for r in read_jsonl(result["council_file"]))
    print("Council final labels: " + " ".join(f"{label}={n}" for label, n in sorted(finals.items())))


if __name__ == "__main__":
    main()
