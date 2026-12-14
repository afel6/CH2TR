"""Judge council runner (stateless Rounds 1–3), strict JSON parsing, aggregation, manifests and resume.

NIM and Claude judge every item; Gemini judges team diagnostics only, never FLORES+ (Raouf, 2026-12-08).

Layers (each in its own module where it is more than a few lines):
  input validation ........ validate_judge_items (this module)
  provenance / authorization ch2tr.judging.provenance (TrustedInventory, provider_authorization_problems)
  prompt construction ..... ch2tr.judging.prompts.build_prompt (v1 frozen, v2 proposed)
  provider adapters ....... Live*Judge classes (this module), ch2tr.judging.jev (optional, disabled)
  reply validation ........ ch2tr.judging.parsing.parse_strict_json
  retry / failure ......... _judge_with_retries, _stop_judge_round (safe failure codes only)
  orchestration ........... run_judge_rounds (checkpointed partial files, resume, run manifest)
  council aggregation ..... aggregate_council_round, build_council_rows (review reasons)
  statistics .............. ch2tr.judging.kappa
  safe export ............. ch2tr.judging.export
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import threading
import time
from collections import Counter
from collections.abc import Callable, Collection
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn, Protocol

from ch2tr.data.diagnostics import is_diagnostic_id
from ch2tr.judging.manifest import (
    MANIFEST_FILE,
    MANIFEST_SCHEMA_VERSION,
    PROTOCOL_VERSION,
    atomic_write_json,
    git_commit,
    output_hashes,
    read_manifest,
    utc_now,
)
from ch2tr.judging.parsing import (
    JudgeReplyError,
    check_judgment,
    failure_code,
    load_strict_json,
    quotes_input,
)
from ch2tr.judging.parsing import parse_strict_json as _parse_reply
from ch2tr.judging.prompts import (
    BATCH_INSTRUCTION,
    BATCH_VERSIONS,
    BOUNDARY_PREFIX,
    TERSE_BATCH_VERSION,
    TERSE_FIELDS,
    TERSE_PREFIX,
    build_batch_prompt,
    build_prompt,
    contains_boundary_marker,
    prompt_template_hashes,
    split_batch_prompt,
)
from ch2tr.judging.provenance import (
    DIRECTION_FIELDS,
    TEAM,
    TrustedInventory,
    provider_authorization_problems,
)
from ch2tr.schemas.validators import judgment_json_schema
from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text, write_jsonl
from ch2tr.utils.logging import die

ITEM_FIELDS = ("id", "source_zh", "reference_tr", "direct_tr", "pivot_tr")
DEFAULT_MAX_ATTEMPTS = 3  # configs/judges.yaml council.max_attempts when the key is absent
COUNCIL_FILE = "council.jsonl"
# Judge-rounds are written as partial_round<n>_<judge>.jsonl until the whole run succeeds: gitignored like every
# outputs/**/*.jsonl, never matched by 06_compute_kappa's round<n>_*.jsonl, and refused by 06 when present.
PARTIAL_PREFIX = "partial_"
REDACTED_RATIONALE = "[redacted: the rationale quoted input text]"
MOCK_MODEL = "mock-deterministic-v2"


class JudgeClient(Protocol):
    name: str
    flores_allowed: bool  # may this judge see FLORES+ text? A client without it gets team diagnostics only.

    def judge(self, prompt: str, round_num: int) -> str: ...


def parse_strict_json(raw_text: str, round_num: int, version: str = "v1") -> dict[str, Any]:
    """Parse strict JSON judge output and validate against the round schema (see ch2tr.judging.parsing)."""
    return _parse_reply(raw_text, round_num, version)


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


# ---------------------------------------------------------------------------------------------------------------------
# Mock judge (offline, synthetic)
# ---------------------------------------------------------------------------------------------------------------------

def _h(*parts: str) -> int:
    return int(hashlib.sha256("\x00".join(parts).encode("utf-8")).hexdigest()[:12], 16)


def _v1_fields(prompt: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in prompt.splitlines():
        for key, tag in (("source", "SOURCE (zho_Hans): "), ("reference", "REFERENCE (tur_Latn): "),
                         ("a", "Translation A (tur_Latn): "), ("b", "Translation B (tur_Latn): ")):
            if line.startswith(tag):
                out[key] = line[len(tag):]
    return out


def _v2_fields(prompt: str) -> dict[str, str]:
    out: dict[str, str] = {}
    lines = prompt.splitlines()
    names = {"SOURCE": "source", "REFERENCE": "reference", "TRANSLATION_A": "a", "TRANSLATION_B": "b"}
    for i, line in enumerate(lines):
        if line.startswith(BOUNDARY_PREFIX) and " END " not in line:
            label = line.split(" ")[1]
            body = []
            for nxt in lines[i + 1:]:
                if nxt.startswith(BOUNDARY_PREFIX) and f" END {label}>>>" in nxt:
                    break
                body.append(nxt)
            if label in names:
                out[names[label]] = "\n".join(body)
    return out


class MockJudgeClient:
    """Deterministic offline judge for dry runs, tests and the synthetic end-to-end benchmark. Never real results.

    Its preference is a hash of the candidate *text* salted with the judge name, so it is swap-consistent by
    construction, varies across items and across judges, and is unrelated to translation quality. One item in ten
    triggers a simulated position bias (always "A") so the swap metrics have something to detect.
    """

    model = MOCK_MODEL
    provider = "mock"

    def __init__(self, name: str = "mock_judge", flores_allowed: bool = True) -> None:
        self.name = name
        self.flores_allowed = flores_allowed

    def judge(self, prompt: str, round_num: int) -> str:
        if BATCH_INSTRUCTION in prompt:  # v1-batch: answer every item as its own v1 prompt, keyed by id
            answers = {
                i: json.loads(MockJudgeClient.judge(self, one, round_num)) for i, one in split_batch_prompt(prompt)
            }
            if TERSE_PREFIX in prompt:
                answers = {i: {k: a[k] for k in TERSE_FIELDS[round_num]} for i, a in answers.items()}
            return json.dumps(answers, ensure_ascii=False)
        v2 = BOUNDARY_PREFIX in prompt
        f = _v2_fields(prompt) if v2 else _v1_fields(prompt)
        a, b, src = f.get("a", ""), f.get("b", ""), f.get("source", "")
        if a == b:
            verdict = "TIE"
        elif _h(self.name, "bias", src) % 10 == 0:
            verdict = "A"
        else:
            verdict = "A" if _h(self.name, a) > _h(self.name, b) else "B"
        rationale = "SYNTHETIC mock judgment derived from a hash; it says nothing about translation quality."
        if round_num in (1, 2):
            payload: dict[str, Any] = {"verdict": verdict, "target_lang_ok_A": True, "target_lang_ok_B": True}
            if v2:
                payload |= {"error_codes_A": [], "error_codes_B": ["fluency_error"] if verdict == "A" else []}
            else:
                payload |= {"errors_A": [], "errors_B": ["minor register shift"]}
        else:
            conflict = _h("conflict", src, f.get("reference", "")) % 8 == 0
            payload = {"verdict": verdict, "source_ref_conflict": conflict}
            if v2:
                payload["conflict_types"] = ["reference_omission"] if conflict else []
            else:
                payload["conflict_note"] = "synthetic conflict" if conflict else "none"
        payload["rationale"] = rationale
        return json.dumps(payload, ensure_ascii=False)


# ---------------------------------------------------------------------------------------------------------------------
# Live configuration gates and provider adapters
# ---------------------------------------------------------------------------------------------------------------------

DEFAULT_SDK_MAX_RETRIES = 6
SDK_RETRIES_ENV = "CH2TR_SDK_MAX_RETRIES"


def _sdk_max_retries() -> int:
    """SDK retries per call: CH2TR_SDK_MAX_RETRIES (a whole number, 0 or more) or DEFAULT_SDK_MAX_RETRIES.

    Read once, when this module is imported, from the process environment (set it in the shell); the .env file,
    which 05 loads later, is not consulted for it.
    """
    raw = os.environ.get(SDK_RETRIES_ENV, str(DEFAULT_SDK_MAX_RETRIES))
    if not (raw.isascii() and raw.isdigit()):
        die(f"{SDK_RETRIES_ENV} must be a whole number 0 or more, got {raw[:20]!r}", exit_code=2)
    return int(raw)


SDK_MAX_RETRIES = _sdk_max_retries()  # SDK-native exponential backoff on 429/5xx (rate-limited free tiers)
CLAUDE_MAX_TOKENS = 1024
MIN_HUMAN_LABELS = 50  # judge-calibration floor; labels are locked before any full judge run
GEMINI_ITEMS = "team_diagnostics_only"  # Raouf, 2026-12-08: no billed Gemini; FLORES+ never sent to Gemini (any tier)
# Free NIM endpoints that build.nvidia.com showed as deprecated on 2026-12-10
# (mistralai/mistral-large-4-1t-a52b: shuts down 2026-12-15). A tuple, so `in` compares by == and never hashes.
DEPRECATED_NIM_MODELS = (
    "deepseek-ai/deepseek-v3.2",
    "deepseek-ai/deepseek-v4.1-flash",
    "meta/muse-glimmer-30b",
    "mistralai/mistral-large-4-1t-a52b",
)
FLORES_JUDGES = ("nim_judge", "claude_judge", "jev_judge")  # judges whose class may receive FLORES+ text once authorized
SLUG_PINNED_JUDGES = ("nim_judge", "jev_judge")  # model id must be checked against the provider before a live run


def live_judge_blockers(name: str, cfg: dict[str, Any]) -> list[str]:
    """Reasons a live judge must not run yet (human-owned decisions recorded in configs/judges.yaml)."""
    problems: list[str] = []
    if name in SLUG_PINNED_JUDGES and (cfg.get("slug_status") != "verified" or not cfg.get("slug_verified_on")):
        problems.append(f"{name}: model slug not verified live: set model, slug_status: verified, slug_verified_on")
    if name == "nim_judge" and cfg.get("model") in DEPRECATED_NIM_MODELS:
        problems.append(
            f"NIM model {cfg['model']} is a deprecated/shut-down free endpoint (build.nvidia.com, checked 2026-12-10); "
            "replace it before any live run"
        )
    if "data_use_decision" in cfg and not str(cfg.get("data_use_decision") or "").strip():
        problems.append(f"{name}: FLORES+ data-use decision pending (Raouf)")
    if name == "gemini_judge" and cfg.get("items") != GEMINI_ITEMS:
        problems.append(f"gemini_judge: items must stay '{GEMINI_ITEMS}' (FLORES+ never goes to Gemini; Raouf, 2026-12-08)")
    return problems


def live_authorization_blockers(name: str, cfg: dict[str, Any]) -> list[str]:
    """Stricter gates for sending FLORES+ text (Mohamed, 2026-12-10): dated data-use decision + non-free access tier.

    Claude additionally needs a recorded API access arrangement: a Claude or ChatGPT subscription does not include
    API credits, and no paid call starts without Raouf's recorded authorization.
    """
    problems = provider_authorization_problems(name, cfg, sees_restricted=name in FLORES_JUDGES)
    if name == "claude_judge" and not str(cfg.get("access_arrangement") or "").strip():
        problems.append("claude_judge: access_arrangement not recorded (who pays, which key, approved by Raouf, date)")
    return problems


def items_for_judge(
    judge: JudgeClient,
    items: list[dict[str, Any]],
    team_items: Collection[tuple[str, str]] | TrustedInventory,
    direction: str = "zh-tr",
) -> list[dict[str, Any]]:
    """Items one judge may see. Fails closed: a judge without flores_allowed True (Gemini) gets team diagnostics only.

    With a TrustedInventory, an item is a team diagnostic only when its id, source and reference match the committed
    record for that id, no text hashes to a FLORES+ split record, and (when loaded) both candidates are known
    hypotheses for that id. A legacy collection of (source, reference) pairs checks pair membership only.
    """
    if getattr(judge, "flores_allowed", False) is True:
        return items
    fields = DIRECTION_FIELDS[direction]
    diagnostics = [i for i in items if is_diagnostic_id(i["id"])]
    if isinstance(team_items, TrustedInventory):
        stray = [str(i["id"]) for i in diagnostics if team_items.classify(i, direction) != TEAM]
    else:
        stray = [str(i["id"]) for i in diagnostics if (i[fields["source"]], i[fields["reference"]]) not in team_items]
    if stray:
        die(
            f"Items {stray[:3]} have diagnostic ids but content that is not trusted team diagnostics; "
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


def build_anthropic_request(model: str, prompt: str, round_num: int, version: str = "v1") -> dict[str, Any]:
    """Messages.create kwargs for the Claude judge.

    No temperature/top_p/top_k: anthropic>=2 (API version 2026-10-21) rejects them, so Claude runs
    at default sampling; judge consistency is measured by the Round 1<->2 swap instead.
    """
    return {
        "model": model,
        "max_tokens": CLAUDE_MAX_TOKENS,
        "thinking": {"type": "disabled"},
        "output_config": {"format": {"type": "json_schema", "schema": judgment_json_schema(round_num, version)}},
        "messages": [{"role": "user", "content": prompt}],
    }


def extract_anthropic_text(msg: Any) -> str:
    """Return the text of a Claude reply; a refused or truncated reply is an error, never a verdict."""
    stop = getattr(msg, "stop_reason", None)
    if stop == "refusal":
        raise JudgeReplyError("refusal", f"Claude judge stopped with stop_reason={stop!r}")
    if stop == "max_tokens":
        raise JudgeReplyError("truncated", f"Claude judge stopped with stop_reason={stop!r}")
    return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")


def build_gemini_config(round_num: int, version: str = "v1") -> dict[str, Any]:
    """GenerateContentConfig kwargs: schema-constrained JSON, no sampling params (ignored on Gemini 3.x)."""
    return {"response_mime_type": "application/json", "response_json_schema": judgment_json_schema(round_num, version)}


def _api_key(api_key_env: str, name: str) -> str:
    api_key = os.environ.get(api_key_env)
    if not api_key:
        die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
    return api_key


NIM_MAX_TOKENS_ENV = "CH2TR_NIM_MAX_TOKENS"
NIM_EXTRA_BODY_ENV = "CH2TR_NIM_EXTRA_BODY"


def nim_request_options() -> dict[str, Any]:
    """Optional NIM request fields read from the shell when the client is built: max_tokens (a positive whole
    number) and extra_body (a JSON object). Unset means the request carries neither."""
    options: dict[str, Any] = {}
    raw = os.environ.get(NIM_MAX_TOKENS_ENV)
    if raw is not None:
        if not (raw.isascii() and raw.isdigit() and int(raw) > 0):
            die(f"{NIM_MAX_TOKENS_ENV} must be a whole number above 0, got {raw[:20]!r}", exit_code=2)
        options["max_tokens"] = int(raw)
    body = os.environ.get(NIM_EXTRA_BODY_ENV)
    if body is not None:
        try:
            extra = json.loads(body)
        except ValueError:
            extra = None
        if not isinstance(extra, dict):
            die(f"{NIM_EXTRA_BODY_ENV} must be a JSON object", exit_code=2)
        options["extra_body"] = extra
    return options


class LiveOpenAICompatibleJudge:
    """NVIDIA NIM judge via OpenAI-compatible client (temperature=0; the only judge with a fixed temperature)."""

    flores_allowed = True  # live runs still wait for data_use_decision + access_tier (docs/open-items.md item 3)
    provider = "nvidia_nim"

    def __init__(
        self, name: str, model: str, base_url: str, api_key_env: str = "NVIDIA_API_KEY", prompt_version: str = "v1"
    ) -> None:
        self.name = name
        self.model = model
        self.prompt_version = prompt_version
        self.request_options = nim_request_options()
        self.settings = {"temperature": 0, "base_url": base_url, **self.request_options}
        api_key = _api_key(api_key_env, name)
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
            **self.request_options,
        )
        choice = resp.choices[0]
        if getattr(choice, "finish_reason", None) == "length":
            raise JudgeReplyError("truncated", "NIM judge reply hit the length limit")
        return str(choice.message.content or "")


class LiveAnthropicJudge:
    """Claude judge via Anthropic SDK: default sampling, structured outputs (see build_anthropic_request)."""

    flores_allowed = True
    provider = "anthropic"

    def __init__(self, name: str, model: str, api_key_env: str = "ANTHROPIC_API_KEY", prompt_version: str = "v1") -> None:
        self.name = name
        self.model = model
        self.prompt_version = prompt_version
        self.settings = {"sampling": "provider default", "thinking": "disabled", "max_tokens": CLAUDE_MAX_TOKENS}
        api_key = _api_key(api_key_env, name)
        try:
            import anthropic  # type: ignore
        except ImportError:
            die("Package 'anthropic' is required for Claude judge.", exit_code=2)
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=SDK_MAX_RETRIES)

    def judge(self, prompt: str, round_num: int) -> str:
        msg = self.client.messages.create(**build_anthropic_request(self.model, prompt, round_num, self.prompt_version))
        return extract_anthropic_text(msg)


class LiveGeminiJudge:
    """Gemini judge via google-genai SDK: schema-constrained JSON, default sampling (model id from configs/judges.yaml)."""

    # Raouf, 2026-12-08: no billed Gemini project, and FLORES+ text never goes to Gemini on any tier.
    # Deliberately not configurable: run_judge_rounds hands this judge team diagnostics only (items_for_judge).
    flores_allowed = False
    provider = "google_genai"

    def __init__(self, name: str, model: str, api_key_env: str = "GEMINI_API_KEY", prompt_version: str = "v1") -> None:
        self.name = name
        self.model = model
        self.prompt_version = prompt_version
        self.settings = {"sampling": "provider default", "items": GEMINI_ITEMS}
        api_key = _api_key(api_key_env, name)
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
            config=self._types.GenerateContentConfig(**build_gemini_config(round_num, self.prompt_version)),
        )
        return str(resp.text or "")


# ---------------------------------------------------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------------------------------------------------

def item_fields(direction: str) -> tuple[str, ...]:
    if direction not in DIRECTION_FIELDS:
        die(f"Unsupported direction {direction!r} (expected one of {list(DIRECTION_FIELDS)})", exit_code=2)
    f = DIRECTION_FIELDS[direction]
    return ("id", f["source"], f["reference"], f["direct"], f["pivot"])


def validate_judge_items(items: list[dict[str, Any]], direction: str = "zh-tr", prompt_version: str = "v1") -> None:
    """Exit 2 naming the first item whose required field is not a non-empty string, or the first repeated id.

    v2 prompts also refuse text that already holds the data-boundary marker (prompt-injection guard).
    """
    fields = item_fields(direction)
    seen: dict[str, int] = {}
    for pos, item in enumerate(items, start=1):
        item_id = item.get("id")
        where = f"'{item_id}'" if isinstance(item_id, str) and item_id else f"#{pos}"
        for field in fields:
            value = item.get(field)
            if not isinstance(value, str) or not value:
                die(f"Judge input item {where}: field '{field}' must be a non-empty string", exit_code=2)
        if prompt_version != "v1" and any(contains_boundary_marker(item[f]) for f in fields[1:]):
            die(f"Judge input item {where}: text holds the reserved marker '{BOUNDARY_PREFIX}'", exit_code=2)
        if item_id in seen:
            die(f"Judge input has duplicate id '{item_id}' (items #{seen[item_id]} and #{pos})", exit_code=2)
        seen[item_id] = pos


def _check_max_attempts(value: object) -> int:
    if type(value) is not int or value < 1:  # bool is an int subclass: refused here too
        die(f"council.max_attempts must be an integer >= 1, got {value!r}", exit_code=2)
    return value


def max_attempts_from_config(cfg: dict[str, Any]) -> int:
    """council.max_attempts from the parsed configs/judges.yaml.

    DEFAULT_MAX_ATTEMPTS when the `council` section or its `max_attempts` key is absent, or the section is null.
    """
    council = cfg.get("council")
    if council is None:
        return DEFAULT_MAX_ATTEMPTS
    if not isinstance(council, dict):
        die(f"Judge config section 'council' must be a mapping, got {council!r}", exit_code=2)
    return _check_max_attempts(council.get("max_attempts", DEFAULT_MAX_ATTEMPTS))


def check_written_ids(rows: list[dict[str, Any]], given_ids: list[str], scope: str) -> None:
    """Exit 2 unless the rows carry exactly the given ids, each once (no missing, extra or repeated row)."""
    written = Counter(str(r["id"]) for r in rows)
    missing = sorted(set(given_ids) - written.keys())
    unexpected = sorted(written.keys() - set(given_ids))
    repeated = sorted(i for i, n in written.items() if n > 1)
    if missing or unexpected or repeated:
        die(
            f"{scope}: rows do not match the items given (missing {missing[:3]}, unexpected {unexpected[:3]}, "
            f"repeated {repeated[:3]})",
            exit_code=2,
        )


# ---------------------------------------------------------------------------------------------------------------------
# Calls, retries, checkpointing
# ---------------------------------------------------------------------------------------------------------------------

class JudgeCallFailed(Exception):
    """Every attempt of one stateless judge call failed; holds the last failure's safe code."""

    def __init__(self, code: str, attempts: int) -> None:
        super().__init__(code)
        self.code = code
        self.attempts = attempts


SECONDS_PER_MINUTE = 60.0


class _Pacer:
    """Spaces judge call starts at least 60 / max_rpm seconds apart across threads; max_rpm 0 never waits."""

    def __init__(
        self, max_rpm: float, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        self.interval = SECONDS_PER_MINUTE / max_rpm if max_rpm > 0 else 0.0
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._next_start: float | None = None

    def wait(self, stop: threading.Event | None = None) -> bool:
        """Reserve the next start slot under the lock, then wait for it outside the lock.

        Returns False once `stop` is set: set before the call, no slot is reserved; set during the wait, the slot
        was already reserved and stays used, and the caller sends nothing.
        """
        if stop is not None and stop.is_set():
            return False
        if not self.interval:
            return True
        with self._lock:
            if stop is not None and stop.is_set():
                return False
            now = self._clock()
            start = now if self._next_start is None else max(now, self._next_start)
            self._next_start = start + self.interval
        if start <= now:
            return True
        if stop is None:
            self._sleep(start - now)
            return True
        return not stop.wait(start - now)


_NO_PACING = _Pacer(0)
RUN_STOPPED = "run_stopped"  # code of a call cut short because its judge-round already stopped


RATE_LIMIT_ERROR = "RateLimitError"  # HTTP 429 from the openai / anthropic SDKs, matched by class name
RATE_LIMIT_FIRST_WAIT_SEC = 5.0
RATE_LIMIT_MAX_WAIT_SEC = 60.0
RATE_LIMIT_JITTER_MIN, RATE_LIMIT_JITTER_MAX = 1.0, 1.5  # each wait: current delay x jitter, capped at the max wait
RATE_LIMIT_BUDGET_SEC = 20 * SECONDS_PER_MINUTE  # total 429 wait per item call before a 429 counts as an attempt


def _is_rate_limit(exc: BaseException) -> bool:
    return any(cls.__name__ == RATE_LIMIT_ERROR for cls in type(exc).__mro__)


def _judge_with_retries(
    judge: JudgeClient, prompt: str, round_num: int, max_attempts: int, version: str = "v1",
    pacer: _Pacer | None = None, stop: threading.Event | None = None, parse: Callable[[str], Any] | None = None,
) -> tuple[Any, int]:
    """Send the same prompt up to max_attempts times; a reply that never parses is an error, never a verdict.

    A rate-limit reply (429) is no attempt: the same prompt is sent again after a backoff (5 s doubling to 60 s,
    with jitter) until RATE_LIMIT_BUDGET_SEC of such waits is spent for this call; a 429 after that counts as a
    failed attempt. Every send takes a pacer slot. Once `stop` is set no send starts and no slot is taken.
    Returns (parsed reply, attempts used). Only a safe failure code survives a failed attempt.
    """
    last_code = ""
    waited, delay = 0.0, RATE_LIMIT_FIRST_WAIT_SEC
    attempt = 1
    while attempt <= max_attempts:
        if not (pacer or _NO_PACING).wait(stop):
            raise JudgeCallFailed(RUN_STOPPED, attempt - 1)
        try:
            raw = judge.judge(prompt, round_num=round_num)
            return (parse(raw) if parse is not None else _parse_reply(raw, round_num, version)), attempt
        except Exception as exc:  # noqa: BLE001 - invalid JSON, schema failure or any client error: re-send the prompt
            if _is_rate_limit(exc) and waited < RATE_LIMIT_BUDGET_SEC:
                jitter = random.uniform(RATE_LIMIT_JITTER_MIN, RATE_LIMIT_JITTER_MAX)
                pause = min(delay * jitter, RATE_LIMIT_MAX_WAIT_SEC, RATE_LIMIT_BUDGET_SEC - waited)
                if stop is None:
                    time.sleep(pause)
                else:
                    stop.wait(pause)
                waited, delay = waited + pause, min(delay * 2, RATE_LIMIT_MAX_WAIT_SEC)
                continue
            last_code = failure_code(exc)
            attempt += 1
    raise JudgeCallFailed(last_code, max_attempts)


def round_mapping(round_num: int) -> dict[str, str]:
    """Round 1 & 3: A=DIRECT, B=PIVOT; Round 2: swapped (A=PIVOT, B=DIRECT)."""
    return {"A": "PIVOT", "B": "DIRECT"} if round_num == 2 else {"A": "DIRECT", "B": "PIVOT"}


def _round_prompt(item: dict[str, Any], round_num: int, version: str = "v1", direction: str = "zh-tr") -> str:
    f = DIRECTION_FIELDS[direction]
    cand_a = item[f["pivot"]] if round_num == 2 else item[f["direct"]]
    cand_b = item[f["direct"]] if round_num == 2 else item[f["pivot"]]
    reference = item[f["reference"]] if round_num == 3 else None
    return build_prompt(version, direction, round_num, item[f["source"]], cand_a, cand_b, reference)


def _partial_name(round_num: int, judge_name: str) -> str:
    return f"{PARTIAL_PREFIX}round{round_num}_{judge_name}.jsonl"


def _append_row(path: Path, row: dict[str, Any]) -> None:
    """Checkpoint one judged row durably before the next call (resume reads these back)."""
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _publish(partial: Path) -> str:
    """Rename a staged partial_round<n>_<judge>.jsonl to its final round<n>_<judge>.jsonl name."""
    final = partial.with_name(partial.name[len(PARTIAL_PREFIX):])
    os.replace(partial, final)
    return final.as_posix()


class _Run:
    """Mutable state of one run: dir, manifest, counters."""

    def __init__(self, run_dir: Path, manifest: dict[str, Any]) -> None:
        self.run_dir = run_dir
        self.manifest = manifest
        self.started = time.monotonic()

    def save(self) -> None:
        atomic_write_json(self.run_dir / MANIFEST_FILE, self.manifest)

    def count(self, kind: str, judge: str, round_num: int, n: int = 1) -> None:
        bucket = self.manifest[kind].setdefault(judge, {})
        bucket[f"round{round_num}"] = bucket.get(f"round{round_num}", 0) + n


def _stop_judge_round(run: _Run, judge_name: str, round_num: int, item_id: str, failed: JudgeCallFailed) -> NoReturn:
    """Mark the run incomplete (safe failure code only) and exit 2 in one line. Rows judged so far stay checkpointed."""
    partial = run.run_dir / _partial_name(round_num, judge_name)
    if not partial.exists():
        partial.touch()
    kept = sum(1 for ln in partial.read_text(encoding="utf-8").splitlines() if ln.strip())
    run.manifest["status"] = "incomplete"
    run.manifest["failure"] = {
        "judge": judge_name, "round": round_num, "item_id": item_id, "attempts": failed.attempts, "code": failed.code,
    }
    run.manifest["finished_utc"] = utc_now()
    run.manifest["duration_sec"] = round(time.monotonic() - run.started, 3)
    run.save()
    die(
        f"Judge '{judge_name}' failed on item '{item_id}' in round {round_num} after {failed.attempts} attempt(s): "
        f"{failed.code}. Kept {kept} judged row(s) in {partial.as_posix()}; every judge-round of this run stays a "
        f"partial_* file, no verdict was recorded for this item, and the run can be resumed with --resume "
        f"{run.run_dir.as_posix()}",
        exit_code=2,
    )


def _item_texts(item: dict[str, Any], direction: str) -> list[str]:
    f = DIRECTION_FIELDS[direction]
    return [str(item[f[k]]) for k in ("source", "reference", "direct", "pivot")]


def _start_calls(
    executor: ThreadPoolExecutor,
    judge: JudgeClient,
    judge_items: list[dict[str, Any]],
    round_num: int,
    max_attempts: int,
    version: str,
    direction: str,
    done: dict[str, dict[str, Any]],
    pacer: _Pacer | None = None,
    stop: threading.Event | None = None,
) -> list[Future[tuple[dict[str, Any], int]] | None]:
    """Submit the call of every item not yet judged; the futures line up with judge_items (None for a done item)."""
    return [
        None if str(item["id"]) in done else executor.submit(
            _judge_with_retries, judge, _round_prompt(item, round_num, version, direction), round_num, max_attempts,
            version, pacer, stop,
        )
        for item in judge_items
    ]


def _judge_round(
    judge: JudgeClient,
    judge_items: list[dict[str, Any]],
    round_num: int,
    max_attempts: int,
    run: _Run,
    version: str,
    direction: str,
    done: dict[str, dict[str, Any]],
    workers: int = 1,
    pacer: _Pacer | None = None,
    batch_size: int = 1,
) -> list[dict[str, Any]]:
    """One judge's rows for one round, one per item; stops the run cleanly when an item's call keeps failing.

    `done` holds rows already checkpointed by an earlier attempt of this run (resume); they are not re-judged.
    workers > 1 sends up to that many stateless calls at once; rows are still checkpointed and returned in item
    order, and the first failing item (in item order) stops the run with only the rows before it kept.
    """
    if version in BATCH_VERSIONS:
        return _judge_round_batched(
            judge, judge_items, round_num, max_attempts, run, direction, done, workers, pacer, batch_size, version,
        )
    partial = run.run_dir / _partial_name(round_num, judge.name)
    rows: list[dict[str, Any]] = []
    executor = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None
    stop = threading.Event()  # set when this judge-round ends, so calls still running start no new attempt
    futures = _start_calls(
        executor, judge, judge_items, round_num, max_attempts, version, direction, done, pacer, stop,
    ) if executor is not None else []
    try:
        for index, item in enumerate(judge_items):
            item_id = str(item["id"])
            if item_id in done:
                rows.append(done[item_id])
                continue
            prompt = _round_prompt(item, round_num, version, direction)
            try:
                future = futures[index] if futures else None
                parsed, attempts = future.result() if future is not None else _judge_with_retries(
                    judge, prompt, round_num, max_attempts, version, pacer, stop)
            except JudgeCallFailed as exc:
                stop.set()
                if executor is not None:
                    executor.shutdown(wait=False, cancel_futures=True)
                run.count("retry_counts", judge.name, round_num, exc.attempts - 1)
                _stop_judge_round(run, judge.name, round_num, item_id, exc)
            rows.append(_record_row(run, judge, item, prompt, parsed, attempts, round_num, version, direction, partial))
    finally:
        stop.set()
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
    return rows


_TERSE_PROBE = {1: {"rationale": "-", "errors_A": [], "errors_B": []}, 2: {"rationale": "-", "errors_A": [],
                  "errors_B": []}, 3: {"rationale": "-", "conflict_note": "-"}}
_TERSE_FILL = {1: {"rationale": "", "errors_A": [], "errors_B": []}, 2: {"rationale": "", "errors_A": [],
               "errors_B": []}, 3: {"rationale": "", "conflict_note": ""}}


def _check_terse(obj: Any, round_num: int) -> dict[str, Any]:
    """A v1-batch-terse item: only its non-text keys, checked by the v1 schema; text fields are stored empty."""
    if not isinstance(obj, dict):
        raise JudgeReplyError("not_an_object", "Judge JSON must be an object")
    if set(obj) - set(TERSE_FIELDS[round_num]):
        raise JudgeReplyError("unexpected_key", "Terse item holds a key outside its fields")
    check_judgment({**obj, **_TERSE_PROBE[round_num]}, round_num, "v1")
    return {**obj, **_TERSE_FILL[round_num]}


def _batch_reply(
    raw: str, ids: list[str], round_num: int, version: str = "v1-batch"
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Valid v1 objects of a v1-batch reply by id, and a safe failure code for each requested id without one.

    The whole reply is refused when it is not strict JSON, not an object, repeats an id or holds an id not asked for.
    """
    obj = load_strict_json(raw)
    if not isinstance(obj, dict):
        raise JudgeReplyError("not_an_object", "Batch reply must be an object keyed by item id")
    if set(obj) - set(ids):
        raise JudgeReplyError("unexpected_key", "Batch reply holds an id that was not asked for")
    good: dict[str, dict[str, Any]] = {}
    bad: dict[str, str] = {}
    for item_id in ids:
        try:
            if item_id not in obj:
                raise JudgeReplyError("schema_invalid", "Batch reply lacks a requested id")
            good[item_id] = (_check_terse(obj[item_id], round_num) if version == TERSE_BATCH_VERSION
                             else check_judgment(obj[item_id], round_num, "v1"))
        except JudgeReplyError as exc:
            bad[item_id] = exc.code
    return good, bad


def _one_item_reply(item_id: str, round_num: int, version: str) -> Callable[[str], dict[str, Any]]:
    def parse(raw: str) -> dict[str, Any]:
        good, bad = _batch_reply(raw, [item_id], round_num, version)
        if item_id in bad:
            raise JudgeReplyError(bad[item_id], "Batch reply has no valid judgment for the item")
        return good[item_id]
    return parse


# parsed reply, attempts, items in the call, prompt sent, texts of every item in the call (for rationale redaction)
_Judged = tuple[dict[str, Any], int, int, str, list[str]]


def _judge_batch(
    judge: JudgeClient,
    chunk: list[dict[str, Any]],
    round_num: int,
    max_attempts: int,
    direction: str,
    pacer: _Pacer | None,
    stop: threading.Event,
    tried: int = 0,
    version: str = "v1-batch",
) -> dict[str, _Judged | JudgeCallFailed]:
    """Judge a chunk in one v1-batch call. Items left missing or invalid are asked again in chunks of half the size,
    down to single items, which get max_attempts calls each; the first item that still fails ends the chunk."""
    ids = [str(item["id"]) for item in chunk]
    entries = [(i, _round_prompt(it, round_num, "v1", direction)) for i, it in zip(ids, chunk, strict=True)]
    prompt = build_batch_prompt(round_num, entries, terse=version == TERSE_BATCH_VERSION)
    texts = [text for item in chunk for text in _item_texts(item, direction)]
    if len(chunk) == 1:
        try:
            parsed, attempts = _judge_with_retries(judge, prompt, round_num, max_attempts, version, pacer, stop,
                                                   _one_item_reply(ids[0], round_num, version))
        except JudgeCallFailed as exc:
            return {ids[0]: exc}
        return {ids[0]: (parsed, tried + attempts, 1, prompt, texts)}
    good: dict[str, dict[str, Any]] = {}
    try:
        good, _ = _judge_with_retries(judge, prompt, round_num, 1, version, pacer, stop,
                                      lambda raw: _batch_reply(raw, ids, round_num, version)[0])
    except JudgeCallFailed as exc:
        if exc.code == RUN_STOPPED:
            return {ids[0]: exc}
    results: dict[str, _Judged | JudgeCallFailed] = {
        i: (good[i], tried + 1, len(chunk), prompt, texts) for i in good
    }
    again = [item for i, item in zip(ids, chunk, strict=True) if i not in good]
    size = max(1, len(chunk) // 2)
    for start in range(0, len(again), size):
        sub = _judge_batch(judge, again[start:start + size], round_num, max_attempts, direction, pacer, stop, tried + 1,
                           version)
        results |= sub
        if any(isinstance(v, JudgeCallFailed) for v in sub.values()):
            break
    return results


def _judge_round_batched(
    judge: JudgeClient,
    judge_items: list[dict[str, Any]],
    round_num: int,
    max_attempts: int,
    run: _Run,
    direction: str,
    done: dict[str, dict[str, Any]],
    workers: int,
    pacer: _Pacer | None,
    batch_size: int,
    version: str = "v1-batch",
) -> list[dict[str, Any]]:
    """v1-batch rows of one judge-round: items not yet done go out in item order in chunks of batch_size; rows are
    checkpointed in item order once their chunk is judged; the first failing item stops the run as per item."""
    partial = run.run_dir / _partial_name(round_num, judge.name)
    pending = [item for item in judge_items if str(item["id"]) not in done]
    chunks = [pending[i:i + batch_size] for i in range(0, len(pending), batch_size)]
    stop = threading.Event()
    executor = ThreadPoolExecutor(max_workers=workers)
    futures = iter([executor.submit(_judge_batch, judge, c, round_num, max_attempts, direction, pacer, stop, 0,
                                    version) for c in chunks])
    judged: dict[str, _Judged | JudgeCallFailed] = {}
    rows: list[dict[str, Any]] = []
    try:
        for item in judge_items:
            item_id = str(item["id"])
            if item_id in done:
                rows.append(done[item_id])
                continue
            if item_id not in judged:
                judged = next(futures).result()
            outcome = judged[item_id]
            if isinstance(outcome, JudgeCallFailed):
                stop.set()
                executor.shutdown(wait=False, cancel_futures=True)
                run.count("retry_counts", judge.name, round_num, outcome.attempts - 1)
                _stop_judge_round(run, judge.name, round_num, item_id, outcome)
            parsed, attempts, size, prompt, texts = outcome
            rows.append(_record_row(run, judge, item, prompt, parsed, attempts, round_num, version, direction,
                                    partial, size, texts))
    finally:
        stop.set()
        executor.shutdown(wait=False, cancel_futures=True)
    return rows


def _record_row(
    run: _Run,
    judge: JudgeClient,
    item: dict[str, Any],
    prompt: str,
    parsed: dict[str, Any],
    attempts: int,
    round_num: int,
    version: str,
    direction: str,
    partial: Path,
    batch_size: int | None = None,
    texts: list[str] | None = None,
) -> dict[str, Any]:
    """Build one judged row, checkpoint it to `partial` and count it (v1-batch rows also carry batch_size)."""
    mapping = round_mapping(round_num)
    item_id = str(item["id"])
    redacted = quotes_input(parsed["rationale"], texts if texts is not None else _item_texts(item, direction))
    row = {
        **parsed,
        "id": item_id,
        "round": round_num,
        "judge": judge.name,
        "model": str(getattr(judge, "model", "unknown")),
        "direction": direction,
        "prompt_version": version,
        "mapping": mapping,
        "prompt_sha256": sha256_text(prompt),  # hash only: prompts embed FLORES+ text
        "verdict_system": remap_verdict_to_system(parsed["verdict"], mapping),
        "attempts": attempts,
    }
    if batch_size is not None:
        row["batch_size"] = batch_size
    if redacted:
        row["rationale"] = REDACTED_RATIONALE
        row["rationale_redacted"] = True
    _append_row(partial, row)
    run.count("completed_counts", judge.name, round_num)
    run.count("retry_counts", judge.name, round_num, attempts - 1)
    return row


# ---------------------------------------------------------------------------------------------------------------------
# Council aggregation
# ---------------------------------------------------------------------------------------------------------------------

REVIEW_REASON_CODES = (
    "round1_split", "round2_split", "round3_split",
    "round1_review_votes", "round2_review_votes", "round3_review_votes",
    "direct_pivot_reversal", "tie_preference_disagreement", "position_flip_to_review",
    "source_ref_conflict", "reference_aware_disagrees", "missing_votes",
)  # fmt: skip


def _votes_by_item(rows_by_judge: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, str]]:
    votes: dict[str, dict[str, str]] = {}
    for judge_name, rows in rows_by_judge.items():
        for row in rows:
            slot = votes.setdefault(str(row["id"]), {})
            if judge_name in slot:
                die(f"Duplicate judgment: judge '{judge_name}' has two rows for item '{row['id']}'", exit_code=2)
            slot[judge_name] = str(row["verdict_system"])
    return votes


def _round_reason(round_num: int, votes: dict[str, str], council: str) -> str | None:
    """Why a round's council is REVIEW: judges voted REVIEW (2+, or the only vote), or no label reached 2 votes."""
    if council != "REVIEW" or not votes:
        return None
    n_review = Counter(votes.values()).get("REVIEW", 0)
    if n_review >= 2 or n_review == len(votes):
        return f"round{round_num}_review_votes"
    return f"round{round_num}_split"


def _council_row(
    item_id: str,
    votes: dict[int, dict[str, dict[str, str]]],
    conflicts: set[str],
    direction: str,
    expected_panel: Collection[str] | None,
) -> dict[str, Any]:
    r1, r2, r3 = (votes.get(rnd, {}).get(item_id, {}) for rnd in (1, 2, 3))
    c1, c2, c3 = (aggregate_council_round(list(v.values())) for v in (r1, r2, r3))
    final = aggregate_round1_round2(c1, c2)
    reasons: list[str] = []
    if expected_panel is not None:
        for rnd, v in ((1, r1), (2, r2), (3, r3)):
            if rnd in votes and set(v) != set(expected_panel):
                die(f"Item '{item_id}' round {rnd}: votes from {sorted(v)}, expected {sorted(expected_panel)}",
                    exit_code=2)
    if not r1 or not r2:
        reasons.append("missing_votes")
    for rnd, v, c in ((1, r1, c1), (2, r2, c2), (3, r3, c3)):
        reason = _round_reason(rnd, v, c)
        if reason:
            reasons.append(reason)
    if c1 != c2 and "REVIEW" not in (c1, c2):
        reasons.append("direct_pivot_reversal" if {c1, c2} == {"DIRECT", "PIVOT"} else "tie_preference_disagreement")
    elif c1 != c2:
        reasons.append("position_flip_to_review")
    conflict = item_id in conflicts
    if conflict:
        reasons.append("source_ref_conflict")
    r3_change = bool(r3) and c3 != final
    if r3_change:
        reasons.append("reference_aware_disagrees")
    inconsistent = sorted(j for j in r1 if j in r2 and r1[j] != r2[j])
    return {
        "id": item_id,
        "direction": direction,
        "stratum": "diagnostics" if is_diagnostic_id(item_id) else "devtest",
        "judges": list(dict.fromkeys([*r1, *r2, *r3])),
        "r1_votes": r1,
        "r2_votes": r2,
        "r3_votes": r3,
        "r1_council": c1,
        "r2_council": c2,
        "r3_council": c3,
        "final": final,
        "source_ref_conflict_any": conflict,
        "r3_preference_change": r3_change,
        "position_inconsistent_judges": inconsistent,
        "needs_human_review": final == "REVIEW" or conflict or r3_change,
        "review_reasons": reasons,
    }


def build_council_rows(
    items: list[dict[str, Any]],
    rows_by_round: dict[int, dict[str, list[dict[str, Any]]]],
    direction: str = "zh-tr",
    expected_panels: dict[str, Collection[str]] | None = None,
) -> list[dict[str, Any]]:
    """One council verdict per input item, in input order (none dropped), from the judges that saw it.

    rows_by_round[round][judge] = that judge's round rows. FLORES+ items have no Gemini rows, so their panel is
    NIM + Claude and a 1-1 split is REVIEW; diagnostics take 2 of 3. Labels are system labels; no item text.
    `final` is the reference-free decision (Rounds 1+2); `r3_council` is the reference-aware decision, kept beside it
    and never written over it. expected_panels[item_id] (optional) = judges that must have voted: a missing vote is a
    technical error (exit 2), never a REVIEW verdict.
    """
    votes = {rnd: _votes_by_item(by_judge) for rnd, by_judge in rows_by_round.items()}
    conflicts = {
        str(r["id"]) for rows in rows_by_round.get(3, {}).values() for r in rows if r.get("source_ref_conflict") is True
    }
    return [
        _council_row(str(item["id"]), votes, conflicts, direction,
                     None if expected_panels is None else expected_panels[str(item["id"])])
        for item in items
    ]


# ---------------------------------------------------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------------------------------------------------

def _new_run_dir(output_dir: Path) -> Path:
    """A fresh dated run dir; an existing one is never reused, so no run overwrites another's files."""
    run_dir = output_dir / f"run_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"
    try:
        run_dir.mkdir(parents=True)
    except OSError as exc:
        reason = "a run started in the same second already uses it" if run_dir.is_dir() else exc.strerror or str(exc)
        die(f"Cannot create run dir {run_dir.as_posix()}: {reason}", exit_code=2)
    return run_dir


def items_sha256(items: list[dict[str, Any]]) -> str:
    """Order-sensitive hash of the judged items (canonical JSON); identifies the input independent of file layout."""
    blob = "\n".join(json.dumps(i, ensure_ascii=False, sort_keys=True) for i in items)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


ENDPOINT_SETTING = "base_url"  # the one judge setting a resume may change


def _judge_meta(judge: JudgeClient) -> dict[str, Any]:
    return {
        "name": judge.name,
        "provider": str(getattr(judge, "provider", "unknown")),
        "model": str(getattr(judge, "model", "unknown")),
        "flores_allowed": getattr(judge, "flores_allowed", False) is True,
        "settings": dict(getattr(judge, "settings", {}) or {}),
        "role": str(getattr(judge, "role", "council")),
    }


def _settings_key(judge: dict[str, Any]) -> str:
    """Canonical JSON of a judge's settings without the endpoint, which may change between sessions."""
    settings = {k: v for k, v in (judge.get("settings") or {}).items() if k != ENDPOINT_SETTING}
    return json.dumps(settings, sort_keys=True)


def _fingerprint(manifest: dict[str, Any], with_settings: bool = True) -> dict[str, Any]:
    keys = ("direction", "prompt_version", "prompt_template_sha256", "items_sha256", "config_sha256", "rounds", "mode")
    out = {k: manifest.get(k) for k in keys}
    out["judges"] = [
        (j["name"], j["model"], _settings_key(j) if with_settings else None) for j in manifest.get("judges", [])
    ]
    return out


def _session(
    utc: str | None, commit: str | None, workers: Any, max_rpm: Any, batch_size: Any
) -> dict[str, Any]:
    """One session entry; a manifest written before sessions were recorded may lack any of these values."""
    return {"utc": utc, "git_commit": commit, "workers": workers, "max_rpm": max_rpm, "batch_size": batch_size}


def _prior_sessions(old: dict[str, Any]) -> list[dict[str, Any]]:
    """Sessions recorded by the interrupted run; a manifest without the list yields its last session."""
    if "sessions" in old:
        if not isinstance(old["sessions"], list):
            die("Resume refused: the interrupted run's sessions are not a list", exit_code=2)
        return list(old["sessions"])
    resumed = old.get("resumed_utc") or []
    utc = resumed[-1] if resumed else old.get("created_utc")
    commit = old.get("git_commit_at_resume") if resumed else old.get("git_commit")
    return [
        _session(utc, commit, old.get("judge_workers"), old.get("judge_max_rpm"), old.get("judge_batch_size"))
    ]


def _load_checkpoint(
    run: _Run, judge: JudgeClient, round_num: int, judge_items: list[dict[str, Any]], version: str, direction: str
) -> dict[str, dict[str, Any]]:
    """Rows checkpointed by the interrupted run, validated against the items and prompts being resumed."""
    partial = run.run_dir / _partial_name(round_num, judge.name)
    if not partial.exists():
        return {}
    by_id = {str(i["id"]): i for i in judge_items}
    done: dict[str, dict[str, Any]] = {}
    for row in read_jsonl(partial):
        rid = str(row.get("id"))
        if rid not in by_id or rid in done:
            die(f"Resume refused: {partial.name} holds an unexpected or repeated id '{rid}'", exit_code=2)
        if version in BATCH_VERSIONS:  # the batch prompt depends on the chunk; templates are in the fingerprint
            if row.get("prompt_version") != version:
                die(f"Resume refused: {partial.name} row '{rid}' was judged with a different prompt", exit_code=2)
        elif row.get("prompt_sha256") != sha256_text(_round_prompt(by_id[rid], round_num, version, direction)):
            die(f"Resume refused: {partial.name} row '{rid}' was judged with a different prompt", exit_code=2)
        done[rid] = row
    return done


def run_judge_rounds(
    items: list[dict[str, Any]],
    judges: list[JudgeClient],
    output_dir: str | Path,
    rounds: tuple[int, ...] = (1, 2, 3),
    team_items: Collection[tuple[str, str]] | TrustedInventory = (),
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    direction: str = "zh-tr",
    prompt_version: str = "v1",
    mode: str | None = None,
    run_metadata: dict[str, Any] | None = None,
    resume_dir: str | Path | None = None,
    workers: int = 1,
    max_rpm: float = 0,
    batch_size: int = 1,
) -> dict[str, Any]:
    """Run stateless Rounds 1–3 across judges; write dated JSONLs (never overwrite), council.jsonl and a manifest.

    Each judge-round is checkpointed row by row in partial_round<n>_<judge>.jsonl and renamed to
    round<n>_<judge>.jsonl only after every round succeeded and council.jsonl is written, so a stopped run leaves
    nothing 06_compute_kappa loads. team_items: trusted team diagnostics; a judge without flores_allowed True sees
    only those. max_attempts: attempts per judge call before the run stops (exit 2). mode: "mock" or "live"
    (default: mock when every judge is a MockJudgeClient). run_metadata: extra non-sensitive manifest fields
    (config hash, input file hash, human-label lock hash). resume_dir: continue an incomplete run of identical
    input, config, prompts and judges, re-using its checkpointed rows; a resume also needs the same judge settings
    (except base_url; a manifest that recorded no settings is compared on judge name and model). Each session (the
    start and every resume) is appended to manifest "sessions" with its time, git commit, workers, max_rpm and
    batch size. workers: concurrent calls per judge-round
    (1 = one at a time); rows, files and verdicts are the same for any value. max_rpm: at most this many judge call
    starts (attempts included) per minute across all workers; 0 = no pacing. batch_size: items per call with
    prompt version v1-batch (other versions need 1).
    """
    validate_judge_items(items, direction, prompt_version)
    if batch_size != 1 and prompt_version not in BATCH_VERSIONS:
        die(f"A batch size above 1 needs prompt version {' or '.join(BATCH_VERSIONS)}", exit_code=2)
    attempts = _check_max_attempts(max_attempts)
    per_judge = {j.name: items_for_judge(j, items, team_items, direction) for j in judges}
    if len(per_judge) != len(judges):
        die("Judge names must be unique within a run", exit_code=2)
    mode = mode or ("mock" if all(isinstance(j, MockJudgeClient) for j in judges) else "live")

    manifest: dict[str, Any] = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "mode": mode,
        "direction": direction,
        "prompt_version": prompt_version,
        "prompt_template_sha256": prompt_template_hashes(prompt_version, direction),
        "items_sha256": items_sha256(items),
        "rounds": list(rounds),
        "max_attempts": attempts,
        "judge_workers": workers,
        "judge_max_rpm": max_rpm,
        "judge_batch_size": batch_size,
        "judges": [_judge_meta(j) for j in judges],
        "expected_item_ids": [str(i["id"]) for i in items],
        "expected_counts": {j.name: {f"round{r}": len(per_judge[j.name]) for r in rounds} for j in judges},
        "completed_counts": {},
        "retry_counts": {},
        "withheld_items": {n: len(items) - len(s) for n, s in per_judge.items() if len(s) < len(items)},
        **(run_metadata or {}),
    }
    if resume_dir is not None:
        run_dir = Path(resume_dir)
        old = read_manifest(run_dir)
        if old is None or old.get("status") not in ("in_progress", "incomplete"):
            die(f"Resume refused: {run_dir.as_posix()} is not an incomplete judge run", exit_code=2)
        settings_recorded = all("settings" in j for j in old.get("judges", []) if isinstance(j, dict))
        if _fingerprint(old, settings_recorded) != _fingerprint(manifest, settings_recorded):
            die(
                "Resume refused: input, config, prompts, judges, judge settings or mode differ from the"
                " interrupted run",
                exit_code=2,
            )
        now, commit = utc_now(), git_commit()
        manifest.update({k: old[k] for k in ("run_id", "created_utc", "git_commit") if k in old})
        manifest["resumed_utc"] = [*old.get("resumed_utc", []), now]
        manifest["git_commit_at_resume"] = commit
        manifest["sessions"] = [*_prior_sessions(old), _session(now, commit, workers, max_rpm, batch_size)]
        manifest.pop("failure", None)
    else:
        run_dir = _new_run_dir(Path(output_dir))
        created, commit = utc_now(), git_commit()
        manifest |= {
            "run_id": run_dir.name,
            "created_utc": created,
            "git_commit": commit,
            "sessions": [_session(created, commit, workers, max_rpm, batch_size)],
        }
    manifest["status"] = "in_progress"
    run = _Run(run_dir, manifest)
    run.save()
    pacer = _Pacer(max_rpm)

    staged: list[Path] = []
    rows_by_round: dict[int, dict[str, list[dict[str, Any]]]] = {rnd: {} for rnd in rounds}
    for round_num in rounds:
        for judge in judges:
            judge_items = per_judge[judge.name]
            if not judge_items:
                continue
            done = _load_checkpoint(run, judge, round_num, judge_items, prompt_version, direction) if resume_dir else {}
            if done:
                run.count("completed_counts", judge.name, round_num, len(done))
            rows = _judge_round(judge, judge_items, round_num, attempts, run, prompt_version, direction, done, workers,
                                pacer, batch_size)
            partial = run_dir / _partial_name(round_num, judge.name)
            write_jsonl(partial, rows)  # rewritten in item order (resumed rows included) before the id check
            check_written_ids(rows, [str(i["id"]) for i in judge_items], f"Round {round_num}, judge {judge.name}")
            staged.append(partial)
            rows_by_round[round_num][judge.name] = rows
            run.save()

    seen_by = {j.name: {str(i["id"]) for i in per_judge[j.name]} for j in judges}
    panels = {str(i["id"]): [j.name for j in judges if str(i["id"]) in seen_by[j.name]] for i in items}
    council_file = run_dir / COUNCIL_FILE
    write_jsonl(council_file, build_council_rows(items, rows_by_round, direction, expected_panels=panels))
    written_files = [_publish(partial) for partial in staged]
    total = sum(len(rows) for by_judge in rows_by_round.values() for rows in by_judge.values())
    manifest |= {
        "status": "complete",
        "finished_utc": utc_now(),
        "duration_sec": round(time.monotonic() - run.started, 3),
        "total_records": total,
        "output_sha256": output_hashes(run_dir, [Path(f).name for f in written_files] + [COUNCIL_FILE]),
    }
    run.save()
    return {
        "run_dir": str(run_dir.as_posix()),
        "files": written_files,
        "total_records": total,
        "withheld_items": manifest["withheld_items"],
        "council_file": council_file.as_posix(),
        "manifest_file": (run_dir / MANIFEST_FILE).as_posix(),
        "mode": mode,
    }
