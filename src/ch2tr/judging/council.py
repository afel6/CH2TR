"""3-Judge Council runner (stateless Rounds 1–3), strict JSON parsing, and aggregation."""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from ch2tr.judging.prompts import format_round1_prompt, format_round3_prompt
from ch2tr.schemas.validators import validate_judgment_record
from ch2tr.utils.hashing import write_jsonl
from ch2tr.utils.logging import die


class JudgeClient(Protocol):
    name: str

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
    """2-of-3 majority vote; escalate to REVIEW on 3-way split or 2+ REVIEW votes."""
    if not system_verdicts:
        return "REVIEW"
    counts = Counter(system_verdicts)
    if counts.get("REVIEW", 0) >= 2:
        return "REVIEW"
    top_label, top_count = counts.most_common(1)[0]
    if len(system_verdicts) >= 3 and top_count < 2:
        return "REVIEW"
    return top_label


def aggregate_round1_round2(r1_majority: str, r2_majority: str) -> str:
    """Escalate to REVIEW if Round 1 and Round 2 system-remapped majorities flip."""
    if r1_majority != r2_majority:
        return "REVIEW"
    return r1_majority


class MockJudgeClient:
    """Deterministic offline judge for 10-item schema dry-runs and unit tests."""

    def __init__(self, name: str = "mock_judge") -> None:
        self.name = name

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


class LiveOpenAICompatibleJudge:
    """NVIDIA NIM judge via OpenAI-compatible client (temperature=0)."""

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
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def judge(self, prompt: str, round_num: int) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        return str(resp.choices[0].message.content or "")


class LiveAnthropicJudge:
    """Claude judge via Anthropic SDK (temperature=0)."""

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
        self.client = anthropic.Anthropic(api_key=api_key)

    def judge(self, prompt: str, round_num: int) -> str:
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=512,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(getattr(block, "text", "") for block in msg.content)


class LiveGeminiJudge:
    """Gemini 2.5 Flash-Lite judge via google-genai SDK (temperature=0)."""

    def __init__(self, name: str, model: str = "gemini-2.5-flash-lite", api_key_env: str = "GEMINI_API_KEY") -> None:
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
        self.client = genai.Client(api_key=api_key)
        self._types = types

    def judge(self, prompt: str, round_num: int) -> str:
        resp = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self._types.GenerateContentConfig(temperature=0.0),
        )
        return str(resp.text or "")


def run_judge_rounds(
    items: list[dict[str, Any]],
    judges: list[JudgeClient],
    output_dir: str | Path,
    rounds: tuple[int, ...] = (1, 2, 3),
) -> dict[str, Any]:
    """Run stateless Rounds 1–3 across judges; write dated JSONLs (never overwrite)."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(output_dir) / f"run_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)

    written_files: list[str] = []
    total_records = 0

    for round_num in rounds:
        # Round 1 & 3: A=DIRECT, B=PIVOT; Round 2: swapped (A=PIVOT, B=DIRECT)
        mapping = {"A": "PIVOT", "B": "DIRECT"} if round_num == 2 else {"A": "DIRECT", "B": "PIVOT"}
        for judge in judges:
            rows: list[dict[str, Any]] = []
            for item in items:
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
                parsed["verdict_system"] = remap_verdict_to_system(parsed["verdict"], mapping)
                rows.append(parsed)

            if len(rows) != len(items):
                die(f"Dropped rows detected in round {round_num} for judge {judge.name}", exit_code=2)
            out_file = run_dir / f"round{round_num}_{judge.name}.jsonl"
            write_jsonl(out_file, rows)
            written_files.append(str(out_file.as_posix()))
            total_records += len(rows)

    return {"run_dir": str(run_dir.as_posix()), "files": written_files, "total_records": total_records}
