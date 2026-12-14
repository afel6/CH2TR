"""Offline checks of the live judge request payloads (no network, no API keys)."""

from __future__ import annotations

import inspect
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ch2tr.judging.council import (
    MockJudgeClient,
    build_anthropic_request,
    build_gemini_config,
    extract_anthropic_text,
    human_label_lock_problem,
    live_judge_blockers,
)
from ch2tr.schemas.validators import judgment_json_schema, validate_judgment_record
from ch2tr.utils.env import load_env_file
from ch2tr.utils.hashing import sha256_file

SAMPLING_PARAMS = {"temperature", "top_p", "top_k"}


@pytest.mark.parametrize("round_num", [1, 2, 3])
def test_claude_request_has_no_sampling_params_and_strict_schema(round_num: int) -> None:
    req = build_anthropic_request("claude-haiku-5-5", "PROMPT", round_num)
    assert not SAMPLING_PARAMS & req.keys()
    fmt = req["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    assert fmt["schema"] == judgment_json_schema(round_num)
    assert req["messages"] == [{"role": "user", "content": "PROMPT"}]


@pytest.mark.parametrize("round_num", [1, 2, 3])
def test_claude_request_binds_to_installed_sdk(round_num: int) -> None:
    anthropic = pytest.importorskip("anthropic")
    sig = inspect.signature(anthropic.resources.messages.Messages.create)
    assert not SAMPLING_PARAMS & sig.parameters.keys()
    sig.bind(None, **build_anthropic_request("claude-haiku-5-5", "PROMPT", round_num))


@pytest.mark.parametrize("round_num", [1, 2, 3])
def test_json_schema_matches_validator(round_num: int) -> None:
    schema = judgment_json_schema(round_num)
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    mock = json.loads(MockJudgeClient().judge("p", round_num))
    assert set(mock) == set(schema["required"])
    assert validate_judgment_record(mock, round_num) == []


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_claude_bad_stop_reason_raises(stop: str) -> None:
    msg = SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text="{}")])
    with pytest.raises(ValueError, match=stop):
        extract_anthropic_text(msg)


def test_claude_text_skips_non_text_blocks() -> None:
    msg = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="thinking", thinking="x"), SimpleNamespace(type="text", text='{"a":1}')],
    )
    assert extract_anthropic_text(msg) == '{"a":1}'


READY_NIM = {"slug_status": "verified", "slug_verified_on": "2026-12-09", "data_use_decision": "ok, Raouf, 2026-12-09"}


@pytest.mark.parametrize(
    ("name", "cfg", "blocked"),
    [
        ("nim_judge", READY_NIM, False),
        ("nim_judge", READY_NIM | {"slug_status": "unverified"}, True),
        ("nim_judge", READY_NIM | {"slug_verified_on": None}, True),
        ("nim_judge", READY_NIM | {"data_use_decision": None}, True),
        ("jev_judge", READY_NIM, False),
        ("jev_judge", READY_NIM | {"slug_status": "unverified"}, True),
        ("jev_judge", READY_NIM | {"slug_verified_on": None}, True),
        ("jev_judge", READY_NIM | {"data_use_decision": None}, True),
        ("gemini_judge", {"data_use_decision": None, "items": "team_diagnostics_only"}, True),
        ("gemini_judge", {"data_use_decision": "   ", "items": "team_diagnostics_only"}, True),
        ("gemini_judge", {"data_use_decision": "decided, Raouf, 2026-12-08", "items": "team_diagnostics_only"}, False),
        ("gemini_judge", {"data_use_decision": "decided, Raouf, 2026-12-08"}, True),  # items missing
        ("gemini_judge", {"data_use_decision": "decided, Raouf, 2026-12-08", "items": "all"}, True),
        ("claude_judge", {"model": "claude-haiku-5-5"}, False),
    ],
)
def test_live_judge_blockers(name: str, cfg: dict, blocked: bool) -> None:
    assert bool(live_judge_blockers(name, cfg)) is blocked


def _write_labels(path: Path, n: int) -> None:
    path.write_text("".join(json.dumps({"id": f"x{i}", "verdict_system": "DIRECT"}) + "\n" for i in range(n)))


def test_human_label_lock(tmp_path: Path) -> None:
    labels, lock = tmp_path / "labels.jsonl", tmp_path / "labels.sha256"
    assert human_label_lock_problem(labels, lock)  # missing file
    _write_labels(labels, 49)
    lock.write_text(sha256_file(labels))
    assert "49" in human_label_lock_problem(labels, lock)  # too few
    _write_labels(labels, 50)
    assert human_label_lock_problem(labels, lock)  # lock is stale after edit
    lock.write_text(sha256_file(labels) + "\n")
    assert human_label_lock_problem(labels, lock) is None


def test_load_env_file_sets_only_missing_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = tmp_path / ".env"
    env.write_text('# comment\nCH2TR_T_A="one"\nCH2TR_T_B=two\nnot a pair\nCH2TR_T_C=\n', encoding="utf-8")
    monkeypatch.setenv("CH2TR_T_B", "kept")
    monkeypatch.delenv("CH2TR_T_A", raising=False)
    monkeypatch.delenv("CH2TR_T_C", raising=False)
    assert load_env_file(env) == 1
    assert os.environ["CH2TR_T_A"] == "one"
    assert os.environ["CH2TR_T_B"] == "kept"
    assert "CH2TR_T_C" not in os.environ
    assert load_env_file(tmp_path / "missing.env") == 0


ROOT = Path(__file__).resolve().parent.parent
PAIRED_ITEM = {
    "id": "diag_01",
    "source_zh": "博物馆把这幅画借给了市政府。",
    "reference_tr": "Müze bu tabloyu belediyeye ödünç verdi.",
    "direct_tr": "Müze tabloyu belediyeye ödünç verdi.",
    "pivot_tr": "Belediye tabloyu müzeye verdi.",
}


def _run_judges_cli(tmp_path: Path, *flags: str) -> subprocess.CompletedProcess[str]:
    paired = tmp_path / "paired.jsonl"
    paired.write_text(json.dumps(PAIRED_ITEM, ensure_ascii=False) + "\n", encoding="utf-8")
    cmd = [sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--input", str(paired)]
    cmd += ["--config", str(ROOT / "configs/judges.yaml"), "--output-dir", str(tmp_path / "out"), *flags]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=tmp_path, check=False)


def test_mock_dry_run_writes_hash_not_prompt(tmp_path: Path) -> None:
    proc = _run_judges_cli(tmp_path, "--dry-run", "--mock")
    assert proc.returncode == 0, proc.stderr
    rows = [json.loads(ln) for f in (tmp_path / "out").rglob("*.jsonl") for ln in f.read_text("utf-8").splitlines()]
    assert len(rows) == 3
    for row in rows:
        assert len(row["prompt_sha256"]) == 64
        dumped = json.dumps(row, ensure_ascii=False)
        assert PAIRED_ITEM["source_zh"] not in dumped and PAIRED_ITEM["reference_tr"] not in dumped


@pytest.mark.parametrize("flags", [("--dry-run",), ()])
def test_live_runs_stop_cleanly_until_unblocked(tmp_path: Path, flags: tuple[str, ...]) -> None:
    proc = _run_judges_cli(tmp_path, *flags)
    assert proc.returncode == 2
    assert "blocked" in proc.stderr and "BLOCKED.md" in proc.stderr
    assert "Traceback" not in proc.stderr


@pytest.mark.parametrize("round_num", [1, 3])
def test_gemini_config_has_no_sampling_params(round_num: int) -> None:
    kwargs = build_gemini_config(round_num)
    assert not SAMPLING_PARAMS & kwargs.keys()
    assert kwargs["response_mime_type"] == "application/json"
    assert kwargs["response_json_schema"] == judgment_json_schema(round_num)
    types = pytest.importorskip("google.genai.types")
    types.GenerateContentConfig(**kwargs)  # pydantic extra='forbid' rejects unknown fields
