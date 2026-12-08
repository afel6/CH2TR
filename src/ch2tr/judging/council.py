"""Judge council runner (stateless Rounds 1–3), strict JSON parsing, and aggregation.

NIM and Claude judge every item; Gemini judges team diagnostics only, never FLORES+ (Raouf, 2026-12-08).
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Collection, Protocol

from ch2tr.data.diagnostics import is_diagnostic_id
from ch2tr.judging.prompts import format_round1_prompt, format_round3_prompt
from ch2tr.schemas.validators import judgment_json_schema, validate_judgment_record
from ch2tr.utils.hashing import sha256_file, sha256_text, write_jsonl
from ch2tr.utils.logging import die


class JudgeClient(Protocol):
    name: str
    flores_allowed: bool  # may this judge see FLORES+ text? A client without it gets team diagnostics only.

    def judge(self, prompt: str, round_num: int) -> str: ...


def parse_strict_json(raw_text: str, round_num: int) -> dict[str, Any]:
    """Parse strict JSON judge output and validate against the round schema."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Judge returned invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError("Judge JSON must be an object")
    errs = validate_judgment_record(obj, round_num=round_num)
    if errs:
        raise ValueError(f"Judge JSON failed schema validation: {'; '.join(errs)}")
    return obj


def remap_verdict_to_system(verdict: str, mapping: dict[str, str]) -> str:
    """Map positional A/B verdicts back to system identities (DIRECT/PIVOT). TIE/REVIEW unchanged."""
    if verdict in ("TIE", "REVIEW"):
        return verdict
    if verdict in mapping:
        return mapping[verdict].upper()
    raise ValueError(f"Cannot remap verdict {verdict!r} with mapping {mapping!r}")


def aggregate_council_round(system_verdicts: list[str]) -> str:
    """Majority of 2 (of 3, or of 2 on FLORES+ items); REVIEW on any split or 2+ REVIEW votes; 1 vote (dry run) passes."""
    if not system_verdicts:
        return "REVIEW"
    counts = Counter(system_verdicts)
    if counts.get("REVIEW", 0) >= 2:
        return "REVIEW"
    top_label, top_count = counts.most_common(1)[0]
    if len(system_verdicts) >= 2 and top_count < 2:
        return "REVIEW"  # 3-way split, or a 1-1 split on the 2-judge FLORES+ panel (Gemini never sees FLORES+)
    return top_label


def aggregate_round1_round2(r1_majority: str, r2_majority: str) -> str:
    """Escalate to REVIEW if Round 1 and Round 2 system-remapped majorities flip."""
    if r1_majority != r2_majority:
        return "REVIEW"
    return r1_majority


class MockJudgeClient:
    """Deterministic offline judge for 10-item schema dry-runs and unit tests."""

    def __init__(self, name: str = "mock_judge", flores_allowed: bool = True) -> None:
        self.name = name
        self.flores_allowed = flores_allowed

    def judge(self, prompt: str, round_num: int) -> str:
        if round_num in (1, 2):
            payload = {
                "verdict": "A" if round_num == 1 else "B",
                "target_lang_ok_A": True,
                "target_lang_ok_B": True,
                "errors_A": [],
                "errors_B": ["minor register shift"],
                "rationale": "Candidate preserves meaning and Turkish morphology cleanly. Alternative shows minor register flattening.",
            }
        else:
            payload = {
                "verdict": "A",
                "source_ref_conflict": False,
                "conflict_note": "none",
                "rationale": "Reference aligns with source. Candidate A matches both source and reference more faithfully.",
            }
        return json.dumps(payload, ensure_ascii=False)


SDK_MAX_RETRIES = 6  # SDK-native exponential backoff on 429/5xx (rate-limited free tiers)
CLAUDE_MAX_TOKENS = 1024
MIN_HUMAN_LABELS = 50  # judge-calibration floor; labels are locked before any full judge run
GEMINI_ITEMS = "team_diagnostics_only"  # Raouf, 2026-12-08: no billed Gemini; FLORES+ never sent to Gemini (any tier)


def live_judge_blockers(name: str, cfg: dict[str, Any]) -> list[str]:
    """Reasons a live judge must not run yet (human-owned decisions recorded in configs/judges.yaml)."""
    problems: list[str] = []
    if name == "nim_judge" and (cfg.get("slug_status") != "verified" or not cfg.get("slug_verified_on")):
        problems.append("NIM slug not verified live: set model, slug_status: verified, slug_verified_on")
    if "data_use_decision" in cfg and not str(cfg.get("data_use_decision") or "").strip():
        problems.append(f"{name}: FLORES+ data-use decision pending (Raouf)")
    if name == "gemini_judge" and cfg.get("items") != GEMINI_ITEMS:
        problems.append(f"gemini_judge: items must stay '{GEMINI_ITEMS}' (FLORES+ never goes to Gemini; Raouf, 2026-12-08)")
    return problems


def items_for_judge(
    judge: JudgeClient, items: list[dict[str, Any]], team_items: Collection[tuple[str, str]]
) -> list[dict[str, Any]]:
    """Items one judge may see. Fails closed: a judge without flores_allowed True (Gemini) gets team diagnostics only,
    i.e. diag_/rev_ ids whose (source_zh, reference_tr) pair is in data/diagnostics/ (an id prefix alone is not trusted)."""
    if getattr(judge, "flores_allowed", False) is True:
        return items
    diagnostics = [i for i in items if is_diagnostic_id(i["id"])]
    stray = [str(i["id"]) for i in diagnostics if (i["source_zh"], i["reference_tr"]) not in team_items]
    if stray:
        die(
            f"Items {stray[:3]} have diagnostic ids but text that is not in data/diagnostics/; "
            f"refusing to send them to {judge.name} (FLORES+ never goes to Gemini)",
            exit_code=2,
        )
    return diagnostics


def human_label_lock_problem(labels_path: str | Path, lock_path: str | Path) -> str | None:
    """None when >= MIN_HUMAN_LABELS human labels exist and match their recorded sha256 lock."""
    labels, lock = Path(labels_path), Path(lock_path)
    if not labels.is_file() or not lock.is_file():
        return f"need {labels} and its sha256 lock {lock} before a full judge run"
    n = sum(1 for ln in labels.read_text(encoding="utf-8").splitlines() if ln.strip())
    if n < MIN_HUMAN_LABELS:
        return f"{labels} has {n} labels; need >= {MIN_HUMAN_LABELS} before a full judge run"
    if lock.read_text(encoding="utf-8").strip() != sha256_file(labels):
        return f"{labels} changed after it was locked ({lock}); labels must be final before judges run"
    return None


def build_anthropic_request(model: str, prompt: str, round_num: int) -> dict[str, Any]:
    """Messages.create kwargs for the Claude judge.

    No temperature/top_p/top_k: anthropic>=2 (API version 2026-10-21) rejects them, so Claude runs
    at default sampling; judge consistency is measured by the Round 1<->2 swap instead.
    """
    return {
        "model": model,
        "max_tokens": CLAUDE_MAX_TOKENS,
        "thinking": {"type": "disabled"},
        "output_config": {"format": {"type": "json_schema", "schema": judgment_json_schema(round_num)}},
        "messages": [{"role": "user", "content": prompt}],
    }


def extract_anthropic_text(msg: Any) -> str:
    """Return the text of a Claude reply; a refused or truncated reply is an error, never a verdict."""
    stop = getattr(msg, "stop_reason", None)
    if stop in ("refusal", "max_tokens"):
        raise ValueError(f"Claude judge stopped with stop_reason={stop!r}")
    return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")


def build_gemini_config(round_num: int) -> dict[str, Any]:
    """GenerateContentConfig kwargs: schema-constrained JSON, no sampling params (ignored on Gemini 3.x)."""
    return {"response_mime_type": "application/json", "response_json_schema": judgment_json_schema(round_num)}


class LiveOpenAICompatibleJudge:
    """NVIDIA NIM judge via OpenAI-compatible client (temperature=0; the only judge with a fixed temperature)."""

    flores_allowed = True  # live runs still wait for nim_judge.data_use_decision (BLOCKED.md item 3)

    def __init__(self, name: str, model: str, base_url: str, api_key_env: str = "NVIDIA_API_KEY") -> None:
        self.name = name
        self.model = model
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        try:
            from openai import OpenAI  # type: ignore
        except ImportError:
            die("Package 'openai' is required for NVIDIA NIM judge.", exit_code=2)
        self.client = OpenAI(api_key=api_key, base_url=base_url, max_retries=SDK_MAX_RETRIES)

    def judge(self, prompt: str, round_num: int) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        return str(resp.choices[0].message.content or "")


class LiveAnthropicJudge:
    """Claude judge via Anthropic SDK: default sampling, structured outputs (see build_anthropic_request)."""

    flores_allowed = True

    def __init__(self, name: str, model: str, api_key_env: str = "ANTHROPIC_API_KEY") -> None:
        self.name = name
        self.model = model
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        try:
            import anthropic  # type: ignore
        except ImportError:
            die("Package 'anthropic' is required for Claude judge.", exit_code=2)
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=SDK_MAX_RETRIES)

    def judge(self, prompt: str, round_num: int) -> str:
        msg = self.client.messages.create(**build_anthropic_request(self.model, prompt, round_num))
        return extract_anthropic_text(msg)


class LiveGeminiJudge:
    """Gemini judge via google-genai SDK: schema-constrained JSON, default sampling (model id from configs/judges.yaml)."""

    # Raouf, 2026-12-08: no billed Gemini project, and FLORES+ text never goes to Gemini on any tier.
    # Deliberately not configurable: run_judge_rounds hands this judge team diagnostics only (items_for_judge).
    flores_allowed = False

    def __init__(self, name: str, model: str, api_key_env: str = "GEMINI_API_KEY") -> None:
        self.name = name
        self.model = model
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except ImportError:
            die("Package 'google-genai' is required for Gemini judge.", exit_code=2)
        retry = types.HttpRetryOptions(attempts=SDK_MAX_RETRIES)
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(retry_options=retry))
        self._types = types

    def judge(self, prompt: str, round_num: int) -> str:
        resp = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self._types.GenerateContentConfig(**build_gemini_config(round_num)),
        )
        return str(resp.text or "")


def run_judge_rounds(
    items: list[dict[str, Any]],
    judges: list[JudgeClient],
    output_dir: str | Path,
    rounds: tuple[int, ...] = (1, 2, 3),
    team_items: Collection[tuple[str, str]] = (),
) -> dict[str, Any]:
    """Run stateless Rounds 1–3 across judges; write dated JSONLs (never overwrite).

    team_items: (source_zh, reference_tr) of the committed team diagnostics; a judge without flores_allowed True
    sees only those.
    """
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(output_dir) / f"run_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)

    written_files: list[str] = []
    total_records = 0
    per_judge = {j.name: items_for_judge(j, items, team_items) for j in judges}

    for round_num in rounds:
        # Round 1 & 3: A=DIRECT, B=PIVOT; Round 2: swapped (A=PIVOT, B=DIRECT)
        mapping = {"A": "PIVOT", "B": "DIRECT"} if round_num == 2 else {"A": "DIRECT", "B": "PIVOT"}
        for judge in judges:
            judge_items = per_judge[judge.name]
            if not judge_items:
                continue
            rows: list[dict[str, Any]] = []
            for item in judge_items:
                cand_a = item["pivot_tr"] if round_num == 2 else item["direct_tr"]
                cand_b = item["direct_tr"] if round_num == 2 else item["pivot_tr"]
                if round_num in (1, 2):
                    prompt = format_round1_prompt(item["source_zh"], cand_a, cand_b)
                else:
                    prompt = format_round3_prompt(item["source_zh"], item["reference_tr"], cand_a, cand_b)

                raw = judge.judge(prompt, round_num=round_num)
                parsed = parse_strict_json(raw, round_num=round_num)
                parsed["id"] = str(item["id"])
                parsed["round"] = round_num
                parsed["judge"] = judge.name
                parsed["mapping"] = mapping
                parsed["prompt_sha256"] = sha256_text(prompt)  # hash only: prompts embed FLORES+ text
                parsed["verdict_system"] = remap_verdict_to_system(parsed["verdict"], mapping)
                rows.append(parsed)

            if len(rows) != len(judge_items):
                die(f"Dropped rows detected in round {round_num} for judge {judge.name}", exit_code=2)
            out_file = run_dir / f"round{round_num}_{judge.name}.jsonl"
            write_jsonl(out_file, rows)
            written_files.append(str(out_file.as_posix()))
            total_records += len(rows)

    withheld = {name: len(items) - len(sub) for name, sub in per_judge.items() if len(sub) < len(items)}
    return {
        "run_dir": str(run_dir.as_posix()),
        "files": written_files,
        "total_records": total_records,
        "withheld_items": withheld,
    }
