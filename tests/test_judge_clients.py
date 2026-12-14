"""Offline checks of the live judge request payloads (no network, no API keys)."""

from __future__ import annotations

import inspect
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
from judge_stubs import load_script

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
from ch2tr.utils.hashing import read_jsonl, sha256_file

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


READY_NIM = {"slug_status": "verified", "slug_verified_on": "2026-12-09", "data_use_decision": "ok, Raouf, 2026-12-09",
             "access_tier": "trial_terms_reviewed"}


@pytest.mark.parametrize(
    ("name", "cfg", "blocked"),
    [
        ("nim_judge", READY_NIM, False),
        ("nim_judge", READY_NIM | {"slug_status": "unverified"}, True),
        ("nim_judge", READY_NIM | {"slug_verified_on": None}, True),
        ("nim_judge", READY_NIM | {"data_use_decision": None}, True),
        ("nim_judge", READY_NIM | {"model": "acme/live-judge-model"}, False),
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


DEPRECATED_NIM_SLUGS = [
    "deepseek-ai/deepseek-v3.2",
    "deepseek-ai/deepseek-v4.1-flash",
    "meta/muse-glimmer-30b",
    "mistralai/mistral-large-4-1t-a52b",
]


@pytest.mark.parametrize("slug", DEPRECATED_NIM_SLUGS)
def test_deprecated_nim_slug_is_the_only_blocker_even_when_verified(slug: str) -> None:
    msg = (
        f"NIM model {slug} is a deprecated/shut-down free endpoint "
        "(build.nvidia.com, checked 2026-12-10); replace it before any live run"
    )
    assert live_judge_blockers("nim_judge", READY_NIM | {"model": slug}) == [msg]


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


def _run_judges_cli(
    tmp_path: Path,
    *flags: str,
    items: tuple[dict, ...] = (PAIRED_ITEM,),
    config: Path = ROOT / "configs/judges.yaml",
    input_path: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    paired = input_path or tmp_path / "paired.jsonl"
    if input_path is None:
        paired.write_text("".join(json.dumps(it, ensure_ascii=False) + "\n" for it in items), encoding="utf-8")
    cmd = [sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--input", str(paired)]
    cmd += ["--config", str(config), "--output-dir", str(tmp_path / "out"), *flags]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=tmp_path, check=False)


def _council_files(out: Path) -> list[Path]:
    return list(out.rglob("council.jsonl"))


def _stdout_label_counts(stdout: str) -> dict[str, int]:
    line = next(ln for ln in stdout.splitlines() if ln.startswith("Council final labels:"))
    tokens = line.split(":", 1)[1].split()
    return {label: int(n) for label, n in (tok.split("=") for tok in tokens)}


def test_mock_dry_run_writes_hash_not_prompt(tmp_path: Path) -> None:
    proc = _run_judges_cli(tmp_path, "--dry-run", "--mock")
    assert proc.returncode == 0, proc.stderr
    rows = [row for f in (tmp_path / "out").rglob("round*.jsonl") for row in read_jsonl(f)]
    assert len(rows) == 3
    for row in rows:
        assert len(row["prompt_sha256"]) == 64
        dumped = json.dumps(row, ensure_ascii=False)
        assert PAIRED_ITEM["source_zh"] not in dumped and PAIRED_ITEM["reference_tr"] not in dumped
    council = _council_files(tmp_path / "out")
    assert len(council) == 1
    council_rows = read_jsonl(council[0])
    assert len(council_rows) == 1


DEVTEST_ITEM = {
    "id": "flores_devtest_0001",
    "source_zh": "孩子们在公园里放了一只红色的风筝。",
    "reference_tr": "Çocuklar parkta kırmızı bir uçurtma uçurdu.",
    "direct_tr": "Çocuklar parkta kırmızı uçurtma uçurdu.",
    "pivot_tr": "Parkta kırmızı bir uçurtma çocuklar tarafından uçuruldu.",
}


def test_mock_run_writes_council_verdicts(tmp_path: Path) -> None:
    proc = _run_judges_cli(tmp_path, "--mock", items=(DEVTEST_ITEM, PAIRED_ITEM))
    assert proc.returncode == 0, proc.stderr
    assert "Traceback" not in proc.stderr
    files = _council_files(tmp_path / "out")
    assert len(files) == 1
    rows = read_jsonl(files[0])
    assert [r["id"] for r in rows] == [DEVTEST_ITEM["id"], PAIRED_ITEM["id"]]
    dev, diag = rows
    assert sorted(dev["judges"]) == ["mock_claude", "mock_nim"]
    assert sorted(diag["judges"]) == ["mock_claude", "mock_gemini", "mock_nim"]
    assert _stdout_label_counts(proc.stdout) == Counter(r["final"] for r in rows)


def test_mock_run_refuses_bad_max_attempts(tmp_path: Path) -> None:
    yaml = pytest.importorskip("yaml")
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text("utf-8"))
    cfg["council"]["max_attempts"] = 0
    bad = tmp_path / "judges.yaml"
    bad.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    proc = _run_judges_cli(tmp_path, "--mock", config=bad)
    assert proc.returncode == 2
    assert "max_attempts" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert _council_files(tmp_path) == []


def _assert_clean_exit_2(proc: subprocess.CompletedProcess[str], out: Path, path: Path) -> None:
    lines = proc.stderr.strip().splitlines()
    assert proc.returncode == 2
    assert len(lines) == 1 and lines[0].startswith("ERROR:") and str(path) in lines[0]
    assert "Traceback" not in proc.stderr
    assert _council_files(out) == []


@pytest.mark.parametrize("kind", ["directory", "malformed-yaml", "list-top-level"])
def test_bad_config_file_is_a_clean_error(tmp_path: Path, kind: str) -> None:
    """Catches a traceback (or a silent default) for a config that is a dir, bad YAML or not a mapping."""
    cfg = tmp_path / "cfg.yaml"
    if kind == "directory":
        cfg.mkdir()
    else:
        cfg.write_text("council: [unclosed\n" if kind == "malformed-yaml" else "- a\n- b\n", encoding="utf-8")
    _assert_clean_exit_2(_run_judges_cli(tmp_path, "--mock", config=cfg), tmp_path / "out", cfg)


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("council: {}\n", "judges"),
        ("judges:\n  nim_judge: null\n", "judges.nim_judge"),
        ("judges:\n  nim_judge: {model: acme/live-judge-model, api_key_env: NVIDIA_API_KEY}\n", "base_url"),
    ],
    ids=["no-judges-section", "null-judge-entry", "missing-builder-key"],
)
def test_live_config_without_judge_settings_is_a_clean_error(tmp_path: Path, text: str, key: str) -> None:
    """Catches a KeyError/AttributeError traceback when a live run reads an absent or incomplete judge entry."""
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(text, encoding="utf-8")
    proc = _run_judges_cli(tmp_path, "--dry-run", config=cfg)
    _assert_clean_exit_2(proc, tmp_path / "out", cfg)
    assert key in proc.stderr


@pytest.mark.parametrize("kind", ["missing", "directory", "bad-json-line"])
def test_bad_input_file_is_a_clean_error(tmp_path: Path, kind: str) -> None:
    """Catches a traceback for an input that is absent, a directory, or holds a non-JSON line."""
    bad = tmp_path / "in.jsonl"
    if kind == "directory":
        bad.mkdir()
    elif kind == "bad-json-line":
        bad.write_text(json.dumps(PAIRED_ITEM) + "\n{not json\n", encoding="utf-8")
    _assert_clean_exit_2(_run_judges_cli(tmp_path, "--mock", input_path=bad), tmp_path / "out", bad)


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


def test_build_live_judges_uses_each_judge_config(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = load_script("05_run_judges.py")
    for cls in ("LiveOpenAICompatibleJudge", "LiveAnthropicJudge", "LiveGeminiJudge"):
        monkeypatch.setattr(mod, cls, lambda **kw: SimpleNamespace(**kw))
    cfg = {
        "judges": {
            "nim_judge": READY_NIM | {
                "model": "acme/live-judge-model", "base_url": "https://nim.invalid/v1", "api_key_env": "NVIDIA_API_KEY",
            },
            "claude_judge": {
                "model": "claude-haiku-5-5", "api_key_env": "ANTHROPIC_API_KEY", "access_tier": "paid",
                "data_use_decision": "ok, Raouf, 2026-12-09", "access_arrangement": "team key, approved by Raouf, 2026-12-09",
            },
            "gemini_judge": {
                "model": "gemini-3.5-flash-lite", "api_key_env": "GEMINI_API_KEY",
                "items": "team_diagnostics_only", "data_use_decision": "decided, Raouf, 2026-12-08",
            },
        }
    }
    cfg["prompt_version"] = "v1"
    judges = mod._build_live_judges(cfg, dry_run=False, config_path="cfg.yaml")
    assert [j.name for j in judges] == ["nim_judge", "claude_judge", "gemini_judge"]
    assert [j.model for j in judges] == ["acme/live-judge-model", "claude-haiku-5-5", "gemini-3.5-flash-lite"]
    assert judges[0].base_url == "https://nim.invalid/v1"


def test_main_forwards_council_max_attempts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    yaml = pytest.importorskip("yaml")
    mod = load_script("05_run_judges.py")
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text("utf-8"))
    cfg["council"]["max_attempts"] = 5
    cfg_path = tmp_path / "judges.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    paired = tmp_path / "paired.jsonl"
    paired.write_text(json.dumps(PAIRED_ITEM, ensure_ascii=False) + "\n", encoding="utf-8")
    council = tmp_path / "council.jsonl"
    council.write_text(json.dumps({"final": "DIRECT"}) + "\n", encoding="utf-8")
    seen: dict = {}

    def fake(**kwargs: object) -> dict:
        seen.update(kwargs)
        return {"run_dir": str(tmp_path), "files": [], "total_records": 0, "withheld_items": {},
                "council_file": council.as_posix()}

    monkeypatch.setattr(mod, "run_judge_rounds", fake)
    argv = ["05_run_judges.py", "--mock", "--input", str(paired), "--config", str(cfg_path),
            "--output-dir", str(tmp_path / "out")]
    monkeypatch.setattr(sys, "argv", argv)
    mod.main()
    assert seen["max_attempts"] == 5


@pytest.mark.parametrize("only", ["nim_judge", "claude_judge"])
def test_build_live_judges_runs_only_the_named_judge(monkeypatch: pytest.MonkeyPatch, only: str) -> None:
    """--judges builds just the named judge, so the other judges' gates and keys never apply."""
    mod = load_script("05_run_judges.py")
    for cls in ("LiveOpenAICompatibleJudge", "LiveAnthropicJudge", "LiveGeminiJudge"):
        monkeypatch.setattr(mod, cls, lambda **kw: SimpleNamespace(**kw))
    cfg = {
        "prompt_version": "v1",
        "judges": {
            "nim_judge": READY_NIM | {
                "model": "acme/live-judge-model", "base_url": "https://nim.invalid/v1", "api_key_env": "NVIDIA_API_KEY",
            },
            "claude_judge": {
                "model": "claude-haiku-5-5", "api_key_env": "ANTHROPIC_API_KEY", "access_tier": "paid",
                "data_use_decision": "ok, Raouf, 2026-12-09", "access_arrangement": "team key, approved by Raouf, 2026-12-09",
            },
            "gemini_judge": {"model": "gemini-3.5-flash-lite", "api_key_env": "GEMINI_API_KEY"},
        },
    }
    judges = mod._build_live_judges(cfg, dry_run=False, config_path="cfg.yaml", has_candidate_inventory=False,
                                    judge_names=[only])
    assert [j.name for j in judges] == [only]


def test_judges_flag_rejects_unknown_judge(tmp_path: Path) -> None:
    proc = _run_judges_cli(tmp_path, "--judges", "bogus_judge")
    assert proc.returncode == 2 and "invalid choice" in proc.stderr


def test_prompt_version_flag_overrides_config() -> None:
    """--prompt-version v1 runs the frozen zh->tr prompts without editing the shipped v2 config; tr->zh still needs v2."""
    mod = load_script("05_run_judges.py")
    cfg = {"prompt_version": "v2", "prompt_v2_approval": None}
    assert mod.prompt_version_from_config(cfg, "zh-tr", "v1") == "v1"
    assert mod.prompt_blockers(cfg, "v1") == []
    assert mod.prompt_version_from_config(cfg, "zh-tr") == "v2"
    with pytest.raises(SystemExit):
        mod.prompt_version_from_config(cfg, "tr-zh", "v1")
