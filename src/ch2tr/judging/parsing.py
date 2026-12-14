"""Strict parsing of judge replies, with failure codes that never carry model or item text.

Every failure raises `JudgeReplyError` whose `code` is one of `REPLY_ERROR_CODES`. Only the code (and the exception
class of a client error) is ever printed, logged, or written to a manifest: a reply, a provider error body or an
exception message may echo FLORES+ text or an API key, so none of them leaves the process.

Fence policy (documented in docs/contracts/judgments.md): a reply that is exactly one fenced block (```json ... ```
or ``` ... ```) is unwrapped; anything else around or after the JSON object is invalid.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, NoReturn

from ch2tr.schemas.validators import judgment_json_schema, validate_judgment_record

REPLY_ERROR_CODES = (
    "empty_reply",
    "invalid_json",
    "duplicate_key",
    "non_finite_number",
    "not_an_object",
    "unexpected_key",
    "schema_invalid",
    "refusal",
    "truncated",
    "provider_error",
)

_FENCE = re.compile(r"\A```(?:json|JSON)?[ \t]*\n(?P<body>.*)\n```\Z", re.DOTALL)
# A closed reasoning block some NIM models put before the answer; an unclosed one stays and fails to parse.
_THINK = re.compile(r"\A<think>.*?</think>\s*", re.DOTALL)
# A schema-valid reply whose rationale is a refusal is not a judgment (English patterns; the judges answer in English).
_REFUSAL = re.compile(
    r"\b(I\s*(?:can(?:no|')t|cannot|am\s+unable\s+to|won't|will\s+not)\s+(?:help|assist|comply|provide|evaluate|"
    r"complete|judge)|I'?m\s+sorry,?\s+but|as\s+an\s+AI(?:\s+language\s+model)?)\b",
    re.IGNORECASE,
)


class JudgeReplyError(ValueError):
    """A reply that is not a valid judgment. `code` is safe to print; `str()` stays local (may name keys)."""

    def __init__(self, code: str, message: str) -> None:
        if code not in REPLY_ERROR_CODES:
            raise AssertionError(f"unknown reply error code {code!r}")
        super().__init__(message)
        self.code = code


def _refuse_constant(name: str) -> NoReturn:
    raise JudgeReplyError("non_finite_number", f"Judge returned invalid JSON: non-standard constant {name}")


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise JudgeReplyError("duplicate_key", "Judge returned invalid JSON: an object repeats a key")
        seen[key] = value
    return seen


def unwrap_fence(text: str) -> str:
    match = _FENCE.match(text)
    return match.group("body").strip() if match else text


def looks_like_refusal(rationale: str) -> bool:
    return bool(_REFUSAL.search(rationale))


def parse_strict_json(raw_text: str, round_num: int, version: str = "v1") -> dict[str, Any]:
    """Parse one judge reply and validate it against the round schema of the given prompt version."""
    return check_judgment(load_strict_json(raw_text), round_num, version)


def load_strict_json(raw_text: str) -> Any:
    """Strict JSON of one reply (closed <think> block and a single fence removed); no schema check."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise JudgeReplyError("empty_reply", "Judge returned invalid JSON: empty reply")
    text = unwrap_fence(_THINK.sub("", raw_text.strip(), count=1).strip())
    try:
        obj = json.loads(text, parse_constant=_refuse_constant, object_pairs_hook=_no_duplicate_keys)
    except JudgeReplyError:
        raise
    except ValueError as exc:  # JSONDecodeError: truncated, trailing prose, bad syntax
        # an object that opens but never closes is a cut-off reply; trailing prose after a full object is not
        cut_off = text.lstrip().startswith("{") and not text.rstrip().endswith("}")
        code = "truncated" if cut_off and getattr(exc, "msg", "") != "Extra data" else "invalid_json"
        raise JudgeReplyError(code, f"Judge returned invalid JSON ({code}) at char {getattr(exc, 'pos', '?')}") from None
    return obj


def check_judgment(obj: Any, round_num: int, version: str = "v1") -> dict[str, Any]:
    """Validate one parsed judgment object against the round schema of the given prompt version."""
    if not isinstance(obj, dict):
        raise JudgeReplyError("not_an_object", "Judge JSON must be an object")
    allowed = set(judgment_json_schema(round_num, version)["properties"])
    unexpected = sorted(set(obj) - allowed)
    errs = validate_judgment_record(obj, round_num=round_num, version=version)
    if errs:
        raise JudgeReplyError("schema_invalid", f"Judge JSON failed schema validation: {'; '.join(errs)}")
    if unexpected:
        shown = [k[:40] for k in unexpected[:5]]
        raise JudgeReplyError("unexpected_key", f"Judge JSON failed schema validation: Unexpected keys {shown}")
    if looks_like_refusal(obj["rationale"]):
        raise JudgeReplyError("refusal", "Judge reply is a refusal, not a judgment")
    return obj


def failure_code(exc: BaseException) -> str:
    """Safe one-token description of a failed call: a reply error code, or provider_error:<ExceptionClass>."""
    if isinstance(exc, JudgeReplyError):
        return exc.code
    return f"provider_error:{type(exc).__name__}"


_KEY_PATTERNS = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"nvapi-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{12,}"),
)
SECRET_ENV_VARS = ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "TYPESAFE_API_KEY", "JEV_API_KEY")


def redact_secrets(text: str) -> str:
    """Remove API-key-shaped tokens and the values of the judge key variables from text before it is shown."""
    for var in SECRET_ENV_VARS:
        value = os.environ.get(var)
        if value and len(value) >= 8:
            text = text.replace(value, "[REDACTED]")
    for pattern in _KEY_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def quotes_input(rationale: str, texts: list[str], cjk_window: int = 6, latin_window: int = 24) -> bool:
    """True when the rationale copies a run of any input text (6 CJK characters, or 24 other characters).

    Used to redact rationales of restricted (FLORES+) items in the local raw rows; rationales are never exported.
    """
    for text in texts:
        if not text:
            continue
        window = cjk_window if any("一" <= ch <= "鿿" for ch in text) else latin_window
        if len(text) < window:
            if len(text) >= max(4, window // 2) and text in rationale:
                return True
            continue
        for start in range(0, len(text) - window + 1):
            if text[start:start + window] in rationale:
                return True
    return False
