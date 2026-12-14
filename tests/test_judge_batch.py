"""v1-batch judging: several items per call, validated per item, re-asked in smaller chunks, resumable."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from judge_stubs import RecordingJudge, load_script, make_item

import ch2tr.judging.council as council_module
from ch2tr.judging import readiness
from ch2tr.judging.council import REDACTED_RATIONALE, run_judge_rounds
from ch2tr.judging.export import build_safe_export
from ch2tr.judging.prompts import prompt_template_hashes, split_batch_prompt
from ch2tr.utils.hashing import read_jsonl, sha256_file

PROMPT_FIELDS = ("prompt_sha256", "prompt_version", "batch_size")
ROOT = Path(__file__).resolve().parents[1]
HANG_GUARD_SEC = 60  # only stops a hang; the release normally comes within milliseconds


def _numbered(n: int) -> list[dict[str, Any]]:
    return [make_item(f"flores_devtest_{i:04d}", f"测试句子第{i}号。") for i in range(1, n + 1)]


def _batch_ids(prompt: str) -> list[str]:
    return [item_id for item_id, _ in split_batch_prompt(prompt)]


def _rows(run_dir: Path, round_num: int, judge: str = "judge") -> list[dict[str, Any]]:
    return read_jsonl(run_dir / f"round{round_num}_{judge}.jsonl")


def _without_prompt_fields(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in row.items() if k not in PROMPT_FIELDS} for row in rows]


class TamperingJudge(RecordingJudge):
    """Answers like the mock, then tampers with the reply of its first `times` multi-item calls for `target`."""

    def __init__(self, mode: str, target: str, times: int | None = 1) -> None:
        super().__init__("judge")
        self.mode, self.target, self.times, self.tampered = mode, target, times, 0

    def judge(self, prompt: str, round_num: int) -> str:
        raw = super().judge(prompt, round_num)
        ids = _batch_ids(prompt)
        if self.target not in ids or (self.times is not None and self.tampered >= self.times):
            return raw
        if self.mode != "always_invalid" and len(ids) == 1:
            return raw
        self.tampered += 1
        obj = json.loads(raw)
        if self.mode == "missing":
            del obj[self.target]
        elif self.mode == "extra":
            obj["flores_devtest_9999"] = obj[self.target]
        elif self.mode == "duplicate":
            return raw[:-1] + ", " + json.dumps(self.target) + ": " + json.dumps(obj[self.target]) + "}"
        else:  # invalid / always_invalid: a verdict outside the v1 schema
            obj[self.target]["verdict"] = "C"
        return json.dumps(obj, ensure_ascii=False)


def test_batch_of_ten_gives_the_per_item_rows(tmp_path: Path) -> None:
    """Catches a batch reply mapped to the wrong item, a lost item, or a row that differs from a per-item call."""
    items = _numbered(10)
    batched = RecordingJudge("judge")
    res = run_judge_rounds(items, [batched], tmp_path / "b", prompt_version="v1-batch", batch_size=10)
    single = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "s")
    run_dir = Path(res["run_dir"])
    assert len(batched.prompts) == 3  # one call per round
    for rnd in (1, 2, 3):
        rows = _rows(run_dir, rnd)
        assert _without_prompt_fields(rows) == _without_prompt_fields(_rows(Path(single["run_dir"]), rnd))
        assert {(r["prompt_version"], r["batch_size"], r["attempts"]) for r in rows} == {("v1-batch", 10, 1)}
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["prompt_template_sha256"] == prompt_template_hashes("v1-batch", "zh-tr")
    assert manifest["prompt_template_sha256"] != prompt_template_hashes("v1", "zh-tr")


@pytest.mark.parametrize("mode", ["missing", "invalid"])
def test_item_missing_or_invalid_is_asked_again_alone(tmp_path: Path, mode: str) -> None:
    """Catches the whole batch re-sent for one bad item, the bad item dropped, or rows out of item order."""
    items = _numbered(10)
    target = items[2]["id"]
    judge = TamperingJudge(mode, target)
    res = run_judge_rounds(items, [judge], tmp_path, rounds=(1,), prompt_version="v1-batch", batch_size=10)
    assert [_batch_ids(p) for p in judge.prompts] == [[i["id"] for i in items], [target]]
    rows = _rows(Path(res["run_dir"]), 1)
    assert [r["id"] for r in rows] == [i["id"] for i in items]
    by_id = {r["id"]: (r["batch_size"], r["attempts"]) for r in rows}
    assert by_id.pop(target) == (1, 2)
    assert set(by_id.values()) == {(10, 1)}


@pytest.mark.parametrize("mode", ["extra", "duplicate"])
def test_reply_with_extra_or_repeated_id_is_refused_and_asked_again(tmp_path: Path, mode: str) -> None:
    """Catches an extra or repeated id accepted (a verdict for an item that was not asked, or asked twice)."""
    items = _numbered(10)
    judge = TamperingJudge(mode, items[2]["id"])
    res = run_judge_rounds(items, [judge], tmp_path, rounds=(1,), prompt_version="v1-batch", batch_size=10)
    ids = [i["id"] for i in items]
    assert [_batch_ids(p) for p in judge.prompts] == [ids, ids[:5], ids[5:]]
    rows = _rows(Path(res["run_dir"]), 1)
    assert [r["id"] for r in rows] == ids
    assert {(r["batch_size"], r["attempts"]) for r in rows} == {(5, 2)}


def test_resume_after_a_stop_rebatches_only_undone_items(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Catches a resume that re-judges checkpointed items, or a stop that keeps rows after the failing item."""
    items = _numbered(8)
    ids = [i["id"] for i in items]
    failing = TamperingJudge("always_invalid", ids[5], times=None)
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(items, [failing], tmp_path, rounds=(1,), max_attempts=2, prompt_version="v1-batch",
                         batch_size=4)
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert ids[5] in err and "schema_invalid" in err and "测试" not in err
    (run_dir,) = list(tmp_path.glob("run_*"))
    kept = read_jsonl(run_dir / "partial_round1_judge.jsonl")
    assert [r["id"] for r in kept] == ids[:5]
    resumed = RecordingJudge("judge")
    run_judge_rounds(items, [resumed], tmp_path, rounds=(1,), max_attempts=2, prompt_version="v1-batch",
                     batch_size=4, resume_dir=run_dir)
    assert [_batch_ids(p) for p in resumed.prompts] == [ids[5:]]
    rows = _rows(run_dir, 1)
    assert [r["id"] for r in rows] == ids
    assert rows[:5] == kept


def test_batch_size_above_one_needs_the_batch_prompt(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(_numbered(2), [RecordingJudge("judge")], tmp_path, batch_size=2)
    assert exc.value.code == 2
    assert not list(tmp_path.glob("run_*"))


class ReversedKeysJudge(RecordingJudge):
    """Tags each answer's rationale with its own key, then answers the keys in reversed order."""

    def judge(self, prompt: str, round_num: int) -> str:
        obj = json.loads(super().judge(prompt, round_num))
        for key, answer in obj.items():
            answer["rationale"] = f"Answer for {key}."
        return json.dumps(dict(reversed(list(obj.items()))), ensure_ascii=False)


def test_reply_keys_in_any_order_map_to_their_items(tmp_path: Path) -> None:
    """Catches answers matched to items by position instead of by id."""
    items = [make_item(f"flores_devtest_{i:04d}", f"测试句子第{i}号。", direct=f"Bir {i}.", pivot=f"Iki {i}.")
             for i in range(1, 7)]
    res = run_judge_rounds(items, [ReversedKeysJudge("judge")], tmp_path / "r", rounds=(1, 2),
                           prompt_version="v1-batch", batch_size=6)
    plain = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "p", rounds=(1, 2),
                             prompt_version="v1-batch", batch_size=6)
    for rnd in (1, 2):
        rows = _rows(Path(res["run_dir"]), rnd)
        assert [r["id"] for r in rows] == [i["id"] for i in items]
        assert [r["rationale"] for r in rows] == [f"Answer for {i['id']}." for i in items]
        verdicts = [(r["id"], r["verdict"]) for r in rows]
        assert verdicts == [(r["id"], r["verdict"]) for r in _rows(Path(plain["run_dir"]), rnd)]


class LaterChunkFirstJudge(RecordingJudge):
    """The call for the chunk holding `first_id` answers only after the call for `last_id` answered."""

    def __init__(self, first_id: str, last_id: str) -> None:
        super().__init__("judge")
        self.first_id, self.last_id = first_id, last_id
        self.released = threading.Event()
        self.held_until_release = False

    def judge(self, prompt: str, round_num: int) -> str:
        ids = _batch_ids(prompt)
        if self.first_id in ids and not self.released.is_set():
            self.held_until_release = self.released.wait(HANG_GUARD_SEC)
        try:
            return super().judge(prompt, round_num)
        finally:
            if self.last_id in ids:
                self.released.set()


def test_later_chunk_answering_first_keeps_rows_in_item_order(tmp_path: Path) -> None:
    """Catches rows written in the order chunks finish instead of item order."""
    items = _numbered(9)
    ids = [i["id"] for i in items]
    gated = LaterChunkFirstJudge(ids[0], ids[-1])
    res = run_judge_rounds(items, [gated], tmp_path / "g", rounds=(1,), prompt_version="v1-batch", batch_size=3,
                           workers=3)
    assert gated.held_until_release
    plain = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "p", rounds=(1,),
                             prompt_version="v1-batch", batch_size=3)
    assert [r["id"] for r in _rows(Path(res["run_dir"]), 1)] == ids
    assert _rows(Path(res["run_dir"]), 1) == _rows(Path(plain["run_dir"]), 1)


class QuotingJudge(RecordingJudge):
    """Every rationale quotes the source of the other item of a two-item batch."""

    def judge(self, prompt: str, round_num: int) -> str:
        obj = json.loads(super().judge(prompt, round_num))
        ids = list(obj)
        for mine, other in zip(ids, reversed(ids), strict=True):
            obj[mine]["rationale"] = f"Compare {SOURCES[other]} here."
        return json.dumps(obj, ensure_ascii=False)


SOURCES: dict[str, str] = {}


def test_rationale_quoting_another_item_of_the_call_is_redacted(tmp_path: Path) -> None:
    """Catches a rationale checked only against its own item while it quotes another item sent in the same call."""
    items = _numbered(2)
    SOURCES.update({i["id"]: i["source_zh"] for i in items})
    res = run_judge_rounds(items, [QuotingJudge("judge")], tmp_path, rounds=(1,), prompt_version="v1-batch",
                           batch_size=2)
    rows = _rows(Path(res["run_dir"]), 1)
    assert [(r["rationale"], r.get("rationale_redacted")) for r in rows] == [(REDACTED_RATIONALE, True)] * 2


def test_safe_export_keeps_batch_prompt_version_and_size(tmp_path: Path) -> None:
    items = _numbered(4)
    res = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path, prompt_version="v1-batch", batch_size=4)
    run_dir = Path(res["run_dir"])
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    rounds = {p.stem: read_jsonl(p) for p in sorted(run_dir.glob("round*.jsonl"))}
    payload = build_safe_export(manifest, rounds, read_jsonl(run_dir / "council.jsonl"))
    rows = [r for name in sorted(payload["rounds"]) for r in payload["rounds"][name]]
    assert len(rows) == 12
    assert {(r["prompt_version"], r["batch_size"]) for r in rows} == {("v1-batch", 4)}


def test_readiness_accepts_the_batch_prompt_version() -> None:
    (check,) = readiness._prompt({"prompt_version": "v1-batch"})
    assert check.status == readiness.READY


@pytest.mark.parametrize("judges", [["claude_judge"], ["nim_judge", "gemini_judge"], []])
def test_05_refuses_batch_prompt_for_judges_other_than_nim(tmp_path: Path, judges: list[str]) -> None:
    """Catches a v1-batch run sent to Claude or Gemini, whose every call would fail."""
    extra = ["--judges", *judges] if judges else []
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--prompt-version", "v1-batch",
                           "--config", str(ROOT / "configs/judges.yaml"), "--output-dir", str(tmp_path / "out"),
                           *extra], cwd=tmp_path, env=dict(os.environ), capture_output=True, text=True, check=False)
    assert proc.returncode == 2
    assert len(proc.stderr.strip().splitlines()) == 1 and "nim_judge" in proc.stderr and "v1-batch" in proc.stderr
    assert not (tmp_path / "out").exists()


def test_05_lets_a_batch_prompt_run_with_nim_judge_through_the_gate(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--prompt-version", "v1-batch",
                           "--config", str(ROOT / "configs/judges.yaml"), "--output-dir", str(tmp_path / "out"),
                           "--judges", "nim_judge"], cwd=tmp_path, env=env, capture_output=True, text=True,
                          check=False)
    assert "runs with nim_judge only" not in proc.stderr
    assert "Traceback" not in proc.stderr


@pytest.mark.parametrize(("jitter", "expected"), [
    ("low", [5.0, 10.0, 20.0, 40.0, 60.0, 60.0]),
    ("high", [7.5, 15.0, 30.0, 60.0, 60.0, 60.0]),
])
def test_rate_limit_waits_are_at_least_the_delay_and_at_most_a_minute(
    monkeypatch: pytest.MonkeyPatch, jitter: str, expected: list[float]
) -> None:
    """Catches a wait shorter than the current delay (5 s floor) or longer than 60 s."""
    waits: list[float] = []
    monkeypatch.setattr(council_module.random, "uniform", lambda lo, hi: lo if jitter == "low" else hi)
    monkeypatch.setattr(council_module.time, "sleep", waits.append)
    monkeypatch.setattr(council_module, "RATE_LIMIT_BUDGET_SEC", 10_000.0)

    class RateLimitError(Exception):
        pass

    class Limited(RecordingJudge):
        refused = 0

        def judge(self, prompt: str, round_num: int) -> str:
            if self.refused < len(expected):
                self.refused += 1
                raise RateLimitError("429")
            return super().judge(prompt, round_num)

    prompt = council_module._round_prompt(_numbered(1)[0], 1, "v1", "zh-tr")
    _, attempts = council_module._judge_with_retries(Limited("judge"), prompt, 1, 1)
    assert attempts == 1
    assert waits == expected


# ---- v1-batch-terse and NIM request options ----

def test_terse_batch_rows_have_empty_text_and_the_verdicts_by_id(tmp_path: Path) -> None:
    """Catches terse answers mapped to the wrong item, or rows missing the fields 06/06b/export read."""
    items = _numbered(5)
    terse = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "t", prompt_version="v1-batch-terse",
                             batch_size=5)
    full = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "f", prompt_version="v1-batch",
                            batch_size=5)
    for rnd in (1, 2, 3):
        rows = _rows(Path(terse["run_dir"]), rnd)
        assert {(r["rationale"], r["prompt_version"], r["batch_size"]) for r in rows} == {("", "v1-batch-terse", 5)}
        keys = ("id", "verdict", "verdict_system") + (("source_ref_conflict",) if rnd == 3 else ("target_lang_ok_A",))
        assert [[r[k] for k in keys] for r in rows] == [[r[k] for k in keys] for r in _rows(Path(full["run_dir"]), rnd)]


class TerseWithRationaleJudge(RecordingJudge):
    def judge(self, prompt: str, round_num: int) -> str:
        obj = json.loads(super().judge(prompt, round_num))
        return json.dumps({k: {**v, "rationale": "extra text"} for k, v in obj.items()}, ensure_ascii=False)


def test_terse_reply_with_a_rationale_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Catches free text accepted (and stored) from a terse reply."""
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(_numbered(2), [TerseWithRationaleJudge("judge")], tmp_path, rounds=(1,), max_attempts=1,
                         prompt_version="v1-batch-terse", batch_size=2)
    assert exc.value.code == 2
    assert "unexpected_key" in capsys.readouterr().err


class FakeCompletions:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        from types import SimpleNamespace
        self.calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="{}"))])


def _nim(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, FakeCompletions]:
    from types import SimpleNamespace
    completions = FakeCompletions()
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(
        OpenAI=lambda **kwargs: SimpleNamespace(chat=SimpleNamespace(completions=completions))))
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-SYNTHETIC-test-value")
    judge = council_module.LiveOpenAICompatibleJudge("nim_judge", "m", "http://localhost:1/v1")
    return judge, completions


def test_nim_max_tokens_and_extra_body_reach_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CH2TR_NIM_MAX_TOKENS", "8192")
    monkeypatch.setenv("CH2TR_NIM_EXTRA_BODY", '{"chat_template_kwargs": {"thinking": false}}')
    judge, completions = _nim(monkeypatch)
    judge.judge("p", 1)
    assert completions.calls[0]["max_tokens"] == 8192
    assert completions.calls[0]["extra_body"] == {"chat_template_kwargs": {"thinking": False}}
    assert judge.settings["max_tokens"] == 8192


def test_nim_request_unchanged_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CH2TR_NIM_MAX_TOKENS", raising=False)
    monkeypatch.delenv("CH2TR_NIM_EXTRA_BODY", raising=False)
    judge, completions = _nim(monkeypatch)
    judge.judge("p", 1)
    assert set(completions.calls[0]) == {"model", "temperature", "messages"}


@pytest.mark.parametrize(("name", "value"), [("CH2TR_NIM_MAX_TOKENS", "0"), ("CH2TR_NIM_MAX_TOKENS", "lots"),
                                             ("CH2TR_NIM_EXTRA_BODY", "[1]"), ("CH2TR_NIM_EXTRA_BODY", "{bad")])
def test_bad_nim_request_options_exit_2(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
                                        name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit) as exc:
        _nim(monkeypatch)
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert len(err.strip().splitlines()) == 1 and name in err


def test_terse_mock_run_feeds_06b(tmp_path: Path) -> None:
    items = _numbered(50)  # the human-label floor
    labels, lock = tmp_path / "labels.jsonl", tmp_path / "labels.sha256"
    labels.write_text("".join(json.dumps({"id": i["id"], "annotator": "a", "scope": "s", "verdict_system": "DIRECT",
                                          "notes": ""}) + "\n" for i in items), encoding="utf-8")
    lock.write_text(sha256_file(labels), encoding="utf-8")
    res = run_judge_rounds(items, [council_module.MockJudgeClient("nim_judge")], tmp_path / "out", rounds=(1,),
                           prompt_version="v1-batch-terse", batch_size=5,
                           run_metadata={"human_labels_sha256": sha256_file(labels)})
    out = tmp_path / "kappa.json"
    round_kappa = load_script("06b_round_kappa.py")
    assert round_kappa.main(["--judgments-dir", res["run_dir"], "--labels", str(labels), "--labels-lock", str(lock),
                             "--output", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["rounds_complete"] == [1]
    assert report["strata"]["flores_devtest"]["human_vs_judge"]["round1"]["n"] == 50
    assert report["run"]["judge_batch_size"] == 5 and report["run"]["prompt_version"] == "v1-batch-terse"
