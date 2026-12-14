"""Offline checks of the TypeSafe (Jev) judge client: mocked HTTP layer, placeholder key, no network."""

from __future__ import annotations

import email.message
import http.client
import io
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest
import yaml

from ch2tr.judging.council import (
    SDK_MAX_RETRIES,
    live_authorization_blockers,
    live_judge_blockers,
    parse_strict_json,
)
from ch2tr.judging.jev import (
    NOUL_TRUE_THRESHOLD,
    TYPESAFE_BACKOFF_BASE_SEC,
    TYPESAFE_DETAIL_MAX_CHARS,
    TYPESAFE_TIMEOUT_SEC,
    BudgetExceeded,
    JevJudge,
    LiveTypeSafeJudge,
    jev_blockers,
)
from ch2tr.schemas.validators import VALID_VERDICTS
from ch2tr.utils.env import load_env_file

ROOT = Path(__file__).resolve().parent.parent
KEY = "test-key-not-real"
BASE_URL = "https://api.typesafe.ai"
ALL_ROUNDS = [1, 2, 3]
NOUL_NAMES = {
    1: ["target_lang_ok_A", "target_lang_ok_B"],
    2: ["target_lang_ok_A", "target_lang_ok_B"],
    3: ["source_ref_conflict"],
}
PROBS = {"A": 0.8, "B": 0.1, "TIE": 0.05, "REVIEW": 0.05}


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def http_error(code: int, body: Any = None, retry_after: str | None = None) -> urllib.error.HTTPError:
    hdrs = email.message.Message()
    if retry_after is not None:
        hdrs["Retry-After"] = retry_after
    raw = json.dumps(body if body is not None else {"detail": "x"}).encode()
    return urllib.error.HTTPError(f"{BASE_URL}/v1/systemone", code, "msg", hdrs, io.BytesIO(raw))


def official_reply(round_num: int, choice: Any = "A", noul: float = 0.97) -> dict[str, Any]:
    answers: dict[str, Any] = {
        "verdict": {"type": "choice", "choice": choice, "confidence": 0.8, "probabilities": dict(PROBS)}
    }
    for name in NOUL_NAMES[round_num]:
        answers[name] = {"type": "noul", "noul": noul}
    return {"model": "jev-1.14.0", "answers": answers, "usage": {"input_tokens": 812, "output_tokens": 3}}


def ok(reply: dict[str, Any] | bytes) -> FakeResponse:
    return FakeResponse(reply if isinstance(reply, bytes) else json.dumps(reply).encode())


class Http:
    """Scripted urlopen: returns or raises the outcomes in order (last one repeats), recording every call."""

    def __init__(self, *outcomes: Any) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[tuple[urllib.request.Request, dict[str, Any]]] = []

    def __call__(self, request: urllib.request.Request, **kwargs: Any) -> FakeResponse:
        self.calls.append((request, kwargs))
        if len(self.calls) > 3 * SDK_MAX_RETRIES:
            raise AssertionError("urlopen called without a cap")
        outcome = self.outcomes[min(len(self.calls), len(self.outcomes)) - 1]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    @property
    def body(self) -> dict[str, Any]:
        return json.loads(self.calls[0][0].data)


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    monkeypatch.setenv("TYPESAFE_API_KEY", KEY)
    recorded: list[float] = []
    monkeypatch.setattr(time, "sleep", recorded.append)
    return recorded


def install(monkeypatch: pytest.MonkeyPatch, *outcomes: Any) -> Http:
    http = Http(*outcomes)
    monkeypatch.setattr(urllib.request, "urlopen", http)
    return http


def make_judge() -> LiveTypeSafeJudge:
    return LiveTypeSafeJudge("jev_judge", "jev-latest", BASE_URL)


def run(monkeypatch: pytest.MonkeyPatch, reply: Any, round_num: int = 1, prompt: str = "PROMPT") -> Http:
    http = install(monkeypatch, ok(reply))
    make_judge().judge(prompt, round_num)
    return http


# ---- request shape ----


def test_request_url_is_exact_and_post(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: wrong path, GET, or base_url with a stray slash/suffix
    req = run(monkeypatch, official_reply(1)).calls[0][0]
    assert req.full_url == "https://api.typesafe.ai/v1/systemone"
    assert req.get_method() == "POST"


def test_headers_bearer_and_json(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: missing "Bearer " prefix or wrong content type
    req = run(monkeypatch, official_reply(1)).calls[0][0]
    assert req.get_header("Authorization") == f"Bearer {KEY}"
    assert req.get_header("Content-type") == "application/json"


@pytest.mark.parametrize("round_num", ALL_ROUNDS)
def test_body_keys_exact_and_state_is_prompt(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, round_num: int
) -> None:
    # catches: sampling/format fields sent, state altered or wrapped, wrong model
    prompt = "SOURCE 博物馆 \n Translation A"
    body = run(monkeypatch, official_reply(round_num), round_num, prompt).body
    assert set(body) == {"model", "state", "questions"}
    assert body["model"] == "jev-latest"
    assert body["state"] == prompt


@pytest.mark.parametrize("round_num", ALL_ROUNDS)
def test_verdict_criteria_keys_exact(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, round_num: int) -> None:
    # catches: REVIEW (or TIE) missing from the choice criteria
    verdict = run(monkeypatch, official_reply(round_num), round_num).body["questions"]["verdict"]
    assert verdict["type"] == "choice"
    assert set(verdict["criteria"]) == {"A", "B", "TIE", "REVIEW"}


def test_criteria_descriptions_come_from_round1_rubric(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: invented criteria wording that drifts from the configured rubric
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text("utf-8"))
    rubric = cfg["prompts"]["round1_blind"]
    criteria = run(monkeypatch, official_reply(1)).body["questions"]["verdict"]["criteria"]
    for key, text in criteria.items():
        assert isinstance(text, str) and text.strip(), key
        assert text in rubric, key


@pytest.mark.parametrize("round_num", ALL_ROUNDS)
def test_question_sets_per_round(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, round_num: int) -> None:
    # catches: round 3 asking the language flags, or rounds 1/2 asking source_ref_conflict
    questions = run(monkeypatch, official_reply(round_num), round_num).body["questions"]
    assert set(questions) == {"verdict", *NOUL_NAMES[round_num]}
    assert all(questions[n]["type"] == "noul" for n in NOUL_NAMES[round_num])


@pytest.mark.parametrize("round_num", [0, 4])
def test_unsupported_round_raises_before_http(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, round_num: int
) -> None:
    # catches: sending a request (or defaulting to round 1) for an unknown round
    http = install(monkeypatch, ok(official_reply(1)))
    with pytest.raises(ValueError):
        make_judge().judge("p", round_num)
    assert http.calls == []


def test_timeout_passed_to_urlopen(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: no timeout, or a different value
    assert run(monkeypatch, official_reply(1)).calls[0][1] == {"timeout": TYPESAFE_TIMEOUT_SEC}


# ---- reply mapping ----


@pytest.mark.parametrize("round_num", ALL_ROUNDS)
def test_official_reply_maps_to_strict_json(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, round_num: int
) -> None:
    # catches: output the strict parser rejects, wrong field values
    install(monkeypatch, ok(official_reply(round_num)))
    out = parse_strict_json(make_judge().judge("p", round_num), round_num)
    assert out["verdict"] == "A"
    assert "A" in out["rationale"] and "jev-1.14.0" in out["rationale"]
    if round_num == 3:
        assert out["source_ref_conflict"] is True
        assert out["conflict_note"] not in ("", "none")
    else:
        assert out["target_lang_ok_A"] is True and out["target_lang_ok_B"] is True
        assert out["errors_A"] == [] and out["errors_B"] == []


@pytest.mark.parametrize(("noul", "expected"), [(NOUL_TRUE_THRESHOLD, True), (0.49, False), (0.0, False), (1.0, True)])
@pytest.mark.parametrize("round_num", [1, 3])
def test_noul_threshold(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, round_num: int, noul: float, expected: bool
) -> None:
    # catches: `>` instead of `>=` at 0.5, inverted flag
    install(monkeypatch, ok(official_reply(round_num, noul=noul)))
    out = json.loads(make_judge().judge("p", round_num))
    flag = "source_ref_conflict" if round_num == 3 else "target_lang_ok_A"
    assert out[flag] is expected
    if round_num == 3:
        assert (out["conflict_note"] != "none") is expected


@pytest.mark.parametrize("choice", sorted(VALID_VERDICTS))
def test_every_valid_choice_passes_through(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, choice: str) -> None:
    # catches: choices remapped or dropped
    install(monkeypatch, ok(official_reply(1, choice=choice)))
    assert json.loads(make_judge().judge("p", 1))["verdict"] == choice


@pytest.mark.parametrize("choice", ["MAYBE", "tie", "C", "", None, 1])
def test_choice_outside_valid_verdicts_raises(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, choice: Any
) -> None:
    # catches: coercion of an unknown choice to TIE or to a default
    install(monkeypatch, ok(official_reply(1, choice=choice)))
    with pytest.raises(ValueError):
        make_judge().judge("p", 1)


def _drop(name: str) -> Any:
    return lambda r: r["answers"].pop(name)


def _set(name: str, field: str, value: Any) -> Any:
    return lambda r: r["answers"][name].__setitem__(field, value)


MALFORMED: dict[str, Any] = {
    "no_answers": lambda r: r.pop("answers"),
    "answers_not_object": lambda r: r.__setitem__("answers", ["x"]),
    "missing_verdict": _drop("verdict"),
    "missing_noul_answer": _drop("target_lang_ok_B"),
    "verdict_wrong_type": _set("verdict", "type", "noul"),
    "noul_wrong_type": _set("target_lang_ok_A", "type", "choice"),
    "noul_string": _set("target_lang_ok_A", "noul", "0.9"),
    "noul_null": _set("target_lang_ok_A", "noul", None),
    "noul_bool": _set("target_lang_ok_A", "noul", True),
    "noul_above_one": _set("target_lang_ok_A", "noul", 1.5),
    "noul_negative": _set("target_lang_ok_A", "noul", -0.1),
    "confidence_string": _set("verdict", "confidence", "high"),
    "probabilities_list": _set("verdict", "probabilities", [0.8]),
    "probabilities_non_number": _set("verdict", "probabilities", {"A": "x"}),
}


@pytest.mark.parametrize("case", sorted(MALFORMED))
def test_malformed_reply_raises_value_error(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    # catches: a malformed answer turned into a verdict or a KeyError/TypeError
    reply = official_reply(1)
    MALFORMED[case](reply)
    install(monkeypatch, ok(reply))
    with pytest.raises(ValueError):
        make_judge().judge("p", 1)


@pytest.mark.parametrize("body", [b"not json", b"[1, 2]", b'"text"', b"null"])
def test_non_object_body_raises_value_error(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, body: bytes) -> None:
    # catches: accepting a non-object reply or leaking a raw decode error type
    install(monkeypatch, ok(body))
    with pytest.raises(ValueError):
        make_judge().judge("p", 1)


def test_round3_missing_conflict_answer_raises(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: round 3 reading the round 1/2 question names
    reply = official_reply(3)
    del reply["answers"]["source_ref_conflict"]
    install(monkeypatch, ok(reply))
    with pytest.raises(ValueError):
        make_judge().judge("p", 3)


# ---- retries ----


def test_retry_after_header_is_slept_exactly(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: ignoring Retry-After, or sleeping the backoff instead
    http = install(monkeypatch, http_error(429, retry_after="7"), ok(official_reply(1)))
    assert json.loads(make_judge().judge("p", 1))["verdict"] == "A"
    assert len(http.calls) == 2
    assert sleeps == [7.0]


def test_backoff_doubles_on_429_then_529(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: 529 not retried, constant or non-exponential backoff
    http = install(monkeypatch, http_error(429), http_error(529), ok(official_reply(1)))
    make_judge().judge("p", 1)
    assert len(http.calls) == 3
    assert sleeps == [TYPESAFE_BACKOFF_BASE_SEC, TYPESAFE_BACKOFF_BASE_SEC * 2]


@pytest.mark.parametrize("code", [429, 529])
def test_exhausted_retries_are_capped(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    # catches: uncapped retry loop, off-by-one in attempts
    http = install(monkeypatch, http_error(code))
    with pytest.raises(RuntimeError, match=str(code)):
        make_judge().judge("p", 1)
    assert len(http.calls) == SDK_MAX_RETRIES
    assert len(sleeps) == SDK_MAX_RETRIES - 1


# ---- errors ----


@pytest.mark.parametrize("code", [400, 401, 413, 415, 422, 500])
def test_other_http_errors_not_retried(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    # catches: retrying non-429/529 errors, losing status or detail, leaking key/header
    http = install(monkeypatch, http_error(code, {"detail": "bad thing happened"}))
    with pytest.raises(RuntimeError) as info:
        make_judge().judge("p", 1)
    msg = str(info.value)
    assert f"TypeSafe API HTTP {code}: bad thing happened" in msg
    assert KEY not in msg and "Bearer" not in msg
    assert len(http.calls) == 1 and sleeps == []


def test_422_list_detail_is_stringified(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: crash on a non-string detail
    detail = [{"loc": ["body", "state"], "msg": "field required"}]
    install(monkeypatch, http_error(422, {"detail": detail}))
    with pytest.raises(RuntimeError, match="field required"):
        make_judge().judge("p", 1)


def test_detail_echoing_key_is_redacted(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: server-echoed key leaking into the message
    install(monkeypatch, http_error(401, {"detail": f"invalid key {KEY} given"}))
    with pytest.raises(RuntimeError) as info:
        make_judge().judge("p", 1)
    assert KEY not in str(info.value) and "[redacted]" in str(info.value)


def test_detail_is_truncated(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: unbounded server text in the error
    install(monkeypatch, http_error(400, {"detail": "x" * (TYPESAFE_DETAIL_MAX_CHARS * 3)}))
    with pytest.raises(RuntimeError) as info:
        make_judge().judge("p", 1)
    assert "x" * TYPESAFE_DETAIL_MAX_CHARS in str(info.value)
    assert "x" * (TYPESAFE_DETAIL_MAX_CHARS + 1) not in str(info.value)


@pytest.mark.parametrize(
    "failure", [urllib.error.URLError("down"), TimeoutError("slow"), http.client.IncompleteRead(b"cut off")]
)
def test_network_failures_are_not_retried(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, failure: BaseException
) -> None:
    # catches: retrying or leaking raw network exceptions
    http = install(monkeypatch, failure)
    with pytest.raises(RuntimeError) as info:
        make_judge().judge("p", 1)
    assert KEY not in str(info.value)
    assert len(http.calls) == 1 and sleeps == []


def test_unsendable_request_hides_the_key(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: http.client's header ValueError (it quotes "Bearer <key>") escaping raw or chained
    http = install(monkeypatch, ValueError(f"Invalid header value {('Bearer ' + KEY + chr(10)).encode()!r}"))
    with pytest.raises(RuntimeError) as info:
        make_judge().judge("p", 1)
    assert KEY not in str(info.value)
    assert info.value.__cause__ is None and info.value.__suppress_context__
    assert len(http.calls) == 1 and sleeps == []


def test_slow_attempt_over_limit_fails_without_retry(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: relying only on the socket timeout, not elapsed time after the body is read
    ticks = iter([0.0, TYPESAFE_TIMEOUT_SEC + 1.0, TYPESAFE_TIMEOUT_SEC + 2.0])
    monkeypatch.setattr(time, "monotonic", lambda: next(ticks))
    http = install(monkeypatch, ok(official_reply(1)))
    with pytest.raises(RuntimeError):
        make_judge().judge("p", 1)
    assert len(http.calls) == 1 and sleeps == []


# ---- key handling ----


@pytest.mark.parametrize("value", [None, ""])
def test_missing_or_empty_key_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str | None
) -> None:
    # catches: constructing with no key, or a different exit code/message
    monkeypatch.setenv("TYPESAFE_API_KEY", "x")
    monkeypatch.delenv("TYPESAFE_API_KEY")
    if value is not None:
        monkeypatch.setenv("TYPESAFE_API_KEY", value)
    with pytest.raises(SystemExit) as info:
        make_judge()
    assert info.value.code == 2
    assert "Missing environment variable 'TYPESAFE_API_KEY' for judge 'jev_judge'." in capsys.readouterr().err


def test_key_not_in_repr_or_str(sleeps: list[float]) -> None:
    # catches: default repr/str exposing the stored key
    judge = make_judge()
    assert KEY not in repr(judge) and KEY not in str(judge)


def test_flores_allowed_flag() -> None:
    # catches: flag missing or false (matches the other live clients)
    assert LiveTypeSafeJudge.flores_allowed is True


def test_env_file_key_reaches_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # catches: loader not delivering TYPESAFE_API_KEY, or client not reading it at construction
    monkeypatch.setenv("TYPESAFE_API_KEY", "x")
    monkeypatch.delenv("TYPESAFE_API_KEY")
    env = tmp_path / "keys.env"
    env.write_text("TYPESAFE_API_KEY=test-key-not-real\n", encoding="utf-8")
    assert load_env_file(env) == 1
    assert os.environ["TYPESAFE_API_KEY"] == KEY
    judge = make_judge()
    http = install(monkeypatch, ok(official_reply(1)))
    judge.judge("p", 1)
    assert http.calls[0][0].get_header("Authorization") == f"Bearer {KEY}"


# ---- shipped config ----


def test_shipped_jev_entry_is_pinned_and_decided() -> None:
    # catches: reverting to the jev-latest alias, losing the 2026-12-11 pin or data-use decision,
    # or the wrong key variable/provider/url (BLOCKED.md, Decided item 11)
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text("utf-8"))["judges"]["jev_judge"]
    assert cfg["provider"] == "typesafe"
    assert cfg["base_url"] == BASE_URL
    assert cfg["api_key_env"] == "TYPESAFE_API_KEY"
    assert cfg["model"] == "jev-1.14.0"
    assert cfg["slug_status"] == "verified"
    assert cfg["slug_verified_on"] == "2026-12-11"
    assert cfg["data_use_decision"].startswith("yes") and cfg["data_use_decision"].endswith("2026-12-11")
    assert live_judge_blockers("jev_judge", cfg) == []
    assert live_authorization_blockers("jev_judge", cfg) == []
    assert jev_blockers(cfg) == []
    assert cfg["endpoint"] == f"{BASE_URL}/v1/systemone"
    # worst case = 64k-token request limit x USD 0.042 per Mtok; the budget stays inside the USD 5 credit
    assert 64_000 * 0.042 / 1e6 <= cfg["max_cost_per_call_usd"] <= 0.01 and cfg["budget_usd"] <= 5.0


# ---- gated judge (spend ledger, usage log) and the 05 opt-in ----


def gated_cfg(tmp_path: Path, budget: float = 0.006) -> dict[str, Any]:
    return {
        "enabled": True, "model": "jev-1.14.0", "endpoint": f"{BASE_URL}/v1/systemone", "api_key_env": "TYPESAFE_API_KEY",
        "authorized_by": "Raouf, 2026-12-14", "max_cost_per_call_usd": 0.003, "budget_usd": budget,
        "api_contract": {"doc_url": "u", "verified_on": "2026-12-14", "verified_by": "x"},
        "ledger": str(tmp_path / "ledger.jsonl"), "usage_log": str(tmp_path / "usage.jsonl"),
    }


def test_gated_judge_reserves_before_every_call_and_stops_at_budget(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # catches: reserving after the call, not reserving at all, or calling past the budget
    http = install(monkeypatch, ok(official_reply(1)))
    judge = JevJudge("jev_judge", gated_cfg(tmp_path))
    assert judge.role == "supplementary"
    judge.judge("p", 1)
    judge.judge("p", 1)
    with pytest.raises(BudgetExceeded):
        judge.judge("p", 1)
    assert len(http.calls) == 2
    assert len((tmp_path / "ledger.jsonl").read_text("utf-8").splitlines()) == 2


def test_gated_judge_logs_model_tokens_attempts_and_failures_without_text(
    sleeps: list[float], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # catches: missing usage metadata, prompt text in the log, or a failed call that is not logged
    install(monkeypatch, http_error(429), ok(official_reply(1)))
    judge = JevJudge("jev_judge", gated_cfg(tmp_path, budget=1.0))
    judge.judge("SECRET-PROMPT", 1)
    install(monkeypatch, ok(official_reply(1, choice="MAYBE")))
    with pytest.raises(ValueError):
        judge.judge("SECRET-PROMPT", 1)
    text = (tmp_path / "usage.jsonl").read_text("utf-8")
    first, second = (json.loads(line) for line in text.splitlines())
    assert first["ok"] is True and first["model"] == "jev-1.14.0" and first["attempts"] == 2
    assert (first["input_tokens"], first["output_tokens"]) == (812, 3)
    assert second == {"started_utc": second["started_utc"], "round": 1, "ok": False, "error": "ValueError"}
    assert "SECRET-PROMPT" not in text and KEY not in text


def test_gated_judge_refuses_a_wrong_endpoint(sleeps: list[float], tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        JevJudge("jev_judge", gated_cfg(tmp_path) | {"endpoint": f"{BASE_URL}/v1/other"})


def test_05_builds_jev_only_when_named(sleeps: list[float], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # catches: Jev joining a default council run, or a Jev-only run without a council judge for 06
    from types import SimpleNamespace

    from judge_stubs import load_script

    mod = load_script("05_run_judges.py")
    monkeypatch.setattr(mod, "LiveOpenAICompatibleJudge", lambda **kw: SimpleNamespace(**kw))
    jev = gated_cfg(tmp_path) | {"slug_status": "verified", "slug_verified_on": "2026-12-11", "access_tier": "paid",
                                 "data_use_decision": "yes, Raouf, 2026-12-11"}
    nim = {"model": "acme/m", "base_url": "https://nim.invalid/v1", "api_key_env": "NVIDIA_API_KEY",
           "slug_status": "verified", "slug_verified_on": "2026-12-11", "access_tier": "paid",
           "data_use_decision": "ok, Raouf, 2026-12-11"}
    cfg = {"prompt_version": "v1", "judges": {"nim_judge": nim, "jev_judge": jev}}

    def build(names: list[str]) -> list[Any]:
        return mod._build_live_judges(cfg, dry_run=False, config_path="c.yaml", judge_names=names)

    assert [j.name for j in build(["nim_judge"])] == ["nim_judge"]
    (alone,) = build(["jev_judge"])
    assert isinstance(alone, JevJudge) and alone.role == "council"
    assert [getattr(j, "role", None) for j in build(["nim_judge", "jev_judge"])] == [None, "supplementary"]
    cfg["judges"]["jev_judge"] = jev | {"budget_usd": None}
    with pytest.raises(SystemExit):
        build(["jev_judge"])
