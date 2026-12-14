"""Optional Jev (TypeSafe AI) judge: disabled by default, isolated from the council, hard-capped spend.

Jev answers typed questions through the TypeSafe System One API (POST {base_url}/v1/systemone,
https://docs.typesafe.ai/api/system-one.md, checked 2026-12-10 and 2026-12-14): the verdict as a choice over
A/B/TIE/REVIEW, the language and conflict flags as yes/no probabilities (mapping in docs/contracts/judgments.md).

  * `jev_blockers(cfg)` refuses construction unless the config says enabled, records a verified API contract (doc
    URL, date, who verified), a model id, an upper-bound cost per call, a budget no larger than the $5 credit, and
    Raouf's authorization;
  * `BudgetGuard` keeps a local, gitignored spend ledger and refuses any call whose worst-case cost would cross the
    budget; spend that cannot be bounded means no call;
  * `flores_allowed = True` since the dated Jev data-use decision (BLOCKED.md, Decided item 11, 2026-12-11); the
    live gates in council.live_authorization_blockers still apply;
  * `role` is "supplementary" beside a council (its votes never enter the council, Fleiss' kappa or the headline,
    kappa.py); only a run whose sole judge is Jev uses it as that run's single judge (an exploratory run, never the
    headline).
"""

from __future__ import annotations

import http.client
import json
import math
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ch2tr.judging.council import SDK_MAX_RETRIES
from ch2tr.schemas.validators import VALID_VERDICTS
from ch2tr.utils.logging import die

JEV_CREDIT_LIMIT_USD = 5.0
JEV_LEDGER_DEFAULT = "outputs/judgments/jev_spend_ledger.jsonl"  # gitignored (outputs/judgments/)
JEV_USAGE_LOG_DEFAULT = "outputs/judgments/jev_usage.jsonl"  # per-call model, tokens, attempts; no text
REQUIRED_CONTRACT_KEYS = ("doc_url", "verified_on", "verified_by")

TYPESAFE_TIMEOUT_SEC = 60
TYPESAFE_RETRY_STATUSES = (429, 529)  # rate limited / overloaded: the docs say retry with exponential backoff
TYPESAFE_BACKOFF_BASE_SEC = 1.0
TYPESAFE_DETAIL_MAX_CHARS = 300
NOUL_TRUE_THRESHOLD = 0.5
JEV_VERDICT_CRITERIA = {  # label wording of prompts.round1_blind in configs/judges.yaml
    "A": "Translation A is clearly better overall.",
    "B": "Translation B is clearly better overall.",
    "TIE": "Both translations are equally acceptable or equally flawed overall.",
    "REVIEW": (
        "Insufficient evidence, unresolved ambiguity, or close trade-offs where confident preference is unsafe. "
        "Do not force a choice."
    ),
}


def jev_blockers(cfg: dict[str, Any] | None) -> list[str]:
    """Every reason the Jev judge must not be built. Empty list only when all human decisions are recorded."""
    if not cfg or cfg.get("enabled") is not True:
        return ["jev_judge: disabled (enabled: false); optional bonus judge, docs/open-items.md item 12"]
    problems = []
    contract = cfg.get("api_contract") or {}
    missing = [k for k in REQUIRED_CONTRACT_KEYS if not str(contract.get(k) or "").strip()]
    if missing:
        problems.append(f"jev_judge: api_contract needs {missing} from the official Jev documentation")
    for key in ("model", "endpoint", "api_key_env", "authorized_by"):
        if not str(cfg.get(key) or "").strip():
            problems.append(f"jev_judge: '{key}' not recorded")
    cost = cfg.get("max_cost_per_call_usd")
    if not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost <= 0:
        problems.append("jev_judge: max_cost_per_call_usd must be a positive upper bound (unbounded spend = no call)")
    budget = cfg.get("budget_usd")
    if not isinstance(budget, (int, float)) or isinstance(budget, bool) or not 0 < budget <= JEV_CREDIT_LIMIT_USD:
        problems.append(f"jev_judge: budget_usd must be > 0 and <= {JEV_CREDIT_LIMIT_USD} (the Jev credit)")
    return problems


class BudgetExceeded(RuntimeError):
    """A call would cross the recorded budget; raised before the call is made."""


class BudgetGuard:
    """Worst-case spend ledger: every call reserves `max_cost_per_call_usd` before it is sent."""

    def __init__(self, budget_usd: float, max_cost_per_call_usd: float, ledger_path: str | Path) -> None:
        if not 0 < budget_usd <= JEV_CREDIT_LIMIT_USD:
            raise ValueError(f"budget must be in (0, {JEV_CREDIT_LIMIT_USD}]")
        if max_cost_per_call_usd <= 0:
            raise ValueError("max_cost_per_call_usd must be positive")
        self.budget = float(budget_usd)
        self.per_call = float(max_cost_per_call_usd)
        self.ledger = Path(ledger_path)

    def spent(self) -> float:
        if not self.ledger.is_file():
            return 0.0
        return sum(float(json.loads(ln)["reserved_usd"]) for ln in self.ledger.read_text("utf-8").splitlines() if ln.strip())

    def remaining_calls(self) -> int:
        return max(0, int((self.budget - self.spent()) // self.per_call + 1e-9))

    def reserve(self, note: str) -> None:
        """Record the worst-case cost of one call, or raise BudgetExceeded without recording anything."""
        if self.spent() + self.per_call > self.budget + 1e-9:
            raise BudgetExceeded(f"Jev budget ${self.budget:.2f} would be exceeded; no call made")
        _append_jsonl(self.ledger, {"reserved_usd": self.per_call, "note": note[:40]})


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())


# ---- TypeSafe System One client (stdlib HTTP) ----


def _noul_question(true: str, false: str) -> dict[str, Any]:
    return {"type": "noul", "criteria": {"true": true, "false": false}}


def build_typesafe_questions(round_num: int) -> dict[str, Any]:
    """Jev questions for one round: the verdict as a typed choice plus the round's yes/no flags."""
    questions: dict[str, Any] = {"verdict": {"type": "choice", "criteria": dict(JEV_VERDICT_CRITERIA)}}
    if round_num in (1, 2):
        for side in ("A", "B"):
            questions[f"target_lang_ok_{side}"] = _noul_question(
                f"Translation {side} is genuinely in Turkish.",
                f"Translation {side} copies the Chinese source or is in another language.",
            )
    elif round_num == 3:
        questions["source_ref_conflict"] = _noul_question(
            "The REFERENCE omits information, mistranslates, or conflicts with the SOURCE.",
            "The REFERENCE renders the SOURCE faithfully.",
        )
    else:
        raise ValueError(f"Unsupported round number: {round_num}")
    return questions


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _typed_answer(answers: dict[str, Any], name: str, kind: str) -> dict[str, Any]:
    answer = answers.get(name)
    if not isinstance(answer, dict) or answer.get("type") != kind:
        raise ValueError(f"Jev reply needs answer {name!r} of type {kind!r}")
    return answer


def _noul(answers: dict[str, Any], name: str) -> float:
    value = _typed_answer(answers, name, "noul").get("noul")
    if not _is_number(value) or not 0 <= value <= 1:
        raise ValueError(f"Jev answer {name!r}: noul must be a number in [0, 1], got {value!r:.80}")
    return float(value)


def typesafe_answers_to_judgment(reply: Any, round_num: int) -> dict[str, Any]:
    """Map a Jev reply to the strict judgment JSON of the round; a malformed answer is an error, never a verdict."""
    answers = reply.get("answers") if isinstance(reply, dict) else None
    if not isinstance(answers, dict):
        raise ValueError("Jev reply has no 'answers' object")
    verdict = _typed_answer(answers, "verdict", "choice")
    choice, confidence, probs = verdict.get("choice"), verdict.get("confidence"), verdict.get("probabilities")
    if not isinstance(choice, str) or choice not in VALID_VERDICTS:
        raise ValueError(f"Jev choice {choice!r:.80} is not one of {sorted(VALID_VERDICTS)}")
    if not _is_number(confidence) or not isinstance(probs, dict) or not all(map(_is_number, probs.values())):
        raise ValueError("Jev answer 'verdict' needs a numeric confidence and an object of numeric probabilities")
    spread = " ".join(f"{label}={p:.2f}" for label, p in probs.items())
    rationale = f"Jev choice {choice} (p={confidence:.2f}; {spread}); model {reply.get('model')}"
    if round_num in (1, 2):
        return {
            "verdict": choice,
            "target_lang_ok_A": _noul(answers, "target_lang_ok_A") >= NOUL_TRUE_THRESHOLD,
            "target_lang_ok_B": _noul(answers, "target_lang_ok_B") >= NOUL_TRUE_THRESHOLD,
            "errors_A": [],  # Jev answers typed questions only; it writes no error list
            "errors_B": [],
            "rationale": rationale,
        }
    if round_num == 3:
        p_conflict = _noul(answers, "source_ref_conflict")
        conflict = p_conflict >= NOUL_TRUE_THRESHOLD
        note = f"Jev flags a source/reference conflict (p={p_conflict:.2f})." if conflict else "none"
        return {"verdict": choice, "source_ref_conflict": conflict, "conflict_note": note, "rationale": rationale}
    raise ValueError(f"Unsupported round number: {round_num}")


def _typesafe_retry_delay(retry_after: str | None, retry_num: int) -> float:
    """Seconds before retry `retry_num` (1-based): a numeric Retry-After header wins, else exponential backoff."""
    try:
        seconds = float(retry_after or "")
    except ValueError:  # absent or an HTTP date: fall back to backoff
        seconds = math.nan
    if math.isfinite(seconds) and seconds >= 0:
        return seconds
    return TYPESAFE_BACKOFF_BASE_SEC * 2 ** (retry_num - 1)


class LiveTypeSafeJudge:
    """HTTP client for the TypeSafe AI System One API: typed choice and yes/no answers, no free text.

    Ungated on its own: runs go through JevJudge, which adds the config gate and the spend ledger.
    """

    flores_allowed = True  # data use decided 2026-12-11 (BLOCKED.md, Decided item 11)

    def __init__(self, name: str, model: str, base_url: str, api_key_env: str = "TYPESAFE_API_KEY") -> None:
        self.name = name
        self.model = model
        self.url = base_url + "/v1/systemone"
        api_key = os.environ.get(api_key_env)
        if not api_key:
            die(f"Missing environment variable '{api_key_env}' for judge '{name}'.", exit_code=2)
        self._api_key = api_key

    def judge(self, prompt: str, round_num: int) -> str:
        return self.judge_with_meta(prompt, round_num)[0]

    def judge_with_meta(self, prompt: str, round_num: int) -> tuple[str, dict[str, Any]]:
        """The strict judgment JSON plus call metadata (model the service named, token usage, attempts; no text)."""
        body = {"model": self.model, "state": prompt, "questions": build_typesafe_questions(round_num)}
        reply, attempts = self._post(body)
        out = json.dumps(typesafe_answers_to_judgment(reply, round_num), ensure_ascii=False)
        usage = reply.get("usage") if isinstance(reply.get("usage"), dict) else {}
        meta = {
            "model": reply.get("model"),
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "attempts": attempts,
        }
        return out, meta

    def _post(self, body: dict[str, Any]) -> tuple[Any, int]:
        """One POST per attempt; only 429/529 are retried, at most SDK_MAX_RETRIES attempts in total."""
        data = json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        for attempt in range(1, SDK_MAX_RETRIES + 1):
            started = time.monotonic()
            try:
                request = urllib.request.Request(self.url, data=data, headers=headers, method="POST")
                with urllib.request.urlopen(request, timeout=TYPESAFE_TIMEOUT_SEC) as resp:
                    raw = resp.read()
            except urllib.error.HTTPError as exc:
                if exc.code not in TYPESAFE_RETRY_STATUSES or attempt == SDK_MAX_RETRIES:
                    raise RuntimeError(f"TypeSafe API HTTP {exc.code}: {self._error_detail(exc)}") from exc
                time.sleep(_typesafe_retry_delay(exc.headers.get("Retry-After"), attempt))
                continue
            except (OSError, http.client.HTTPException) as exc:  # URLError, timeout, reset, cut-off body: not retried
                raise RuntimeError(f"TypeSafe API request failed: {exc}") from exc
            except ValueError:  # bad URL or header value; http.client quotes the header, key included
                raise RuntimeError("TypeSafe API request could not be sent (invalid URL or header value)") from None
            # The socket timeout bounds each read, not the whole reply; the total is checked once read
            if time.monotonic() - started > TYPESAFE_TIMEOUT_SEC:
                raise RuntimeError(f"TypeSafe API reply took longer than {TYPESAFE_TIMEOUT_SEC} s")
            try:
                reply = json.loads(raw)
            except ValueError as exc:
                raise ValueError(f"TypeSafe API returned invalid JSON: {exc}") from exc
            if not isinstance(reply, dict):
                raise ValueError("Jev reply has no 'answers' object")
            return reply, attempt
        raise RuntimeError("TypeSafe API: no attempt made (SDK_MAX_RETRIES < 1)")

    def _error_detail(self, exc: urllib.error.HTTPError) -> str:
        """The error body's `detail` (else the raw body) on one line, key redacted, truncated."""
        try:
            text = exc.read().decode("utf-8", errors="replace")
        except (OSError, http.client.HTTPException) as read_exc:
            text = f"<error body unreadable: {type(read_exc).__name__}>"
        try:
            parsed = json.loads(text)
        except ValueError:  # not JSON: report the raw body
            parsed = None
        detail = parsed.get("detail", text) if isinstance(parsed, dict) else text
        one_line = " ".join(str(detail).replace(self._api_key, "[redacted]").split())
        return one_line[:TYPESAFE_DETAIL_MAX_CHARS]


class JevJudge:
    """Gated Jev judge: built only when jev_blockers(cfg) is empty; every call reserves its worst-case cost first
    and appends its model id, token usage and attempt count (no text) to a gitignored usage log."""

    flores_allowed = True  # data use decided 2026-12-11 (BLOCKED.md, Decided item 11)
    provider = "jev_typesafe_ai"

    def __init__(self, name: str, cfg: dict[str, Any], role: str = "supplementary") -> None:
        problems = jev_blockers(cfg)
        if problems:
            die("Jev judge blocked: " + "; ".join(problems), exit_code=2)
        endpoint = str(cfg["endpoint"])
        if not endpoint.endswith("/v1/systemone"):
            die(f"Jev judge blocked: endpoint must be <base_url>/v1/systemone, got {endpoint!r}", exit_code=2)
        self.name = name
        self.role = role
        self.model = str(cfg["model"])
        self.settings = {
            "endpoint": endpoint,
            "budget_usd": cfg["budget_usd"],
            "max_cost_per_call_usd": cfg["max_cost_per_call_usd"],
        }
        self.guard = BudgetGuard(cfg["budget_usd"], cfg["max_cost_per_call_usd"], cfg.get("ledger", JEV_LEDGER_DEFAULT))
        self.usage_log = Path(cfg.get("usage_log", JEV_USAGE_LOG_DEFAULT))
        self._lock = threading.Lock()  # ledger check-then-append and log appends from --workers threads
        self._client = LiveTypeSafeJudge(name, self.model, endpoint.removesuffix("/v1/systemone"), str(cfg["api_key_env"]))

    def judge(self, prompt: str, round_num: int) -> str:
        with self._lock:
            self.guard.reserve(f"{self.name} round {round_num}")
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            out, meta = self._client.judge_with_meta(prompt, round_num)
        except Exception as exc:
            self._log({"started_utc": started, "round": round_num, "ok": False, "error": type(exc).__name__})
            raise
        self._log({"started_utc": started, "round": round_num, "ok": True, **meta})
        return out

    def _log(self, row: dict[str, Any]) -> None:
        with self._lock:
            _append_jsonl(self.usage_log, row)
