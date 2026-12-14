"""Judge runner: input validation, bounded retry, no dropped rows, and council rows."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

import ch2tr.judging.council as council_module
from judge_stubs import COUNCIL_KEYS, RecordingJudge, make_item

from ch2tr.judging.council import (
    DEFAULT_MAX_ATTEMPTS,
    build_council_rows,
    check_written_ids,
    max_attempts_from_config,
    parse_strict_json,
    run_judge_rounds,
)
from ch2tr.judging.prompts import format_round1_prompt, format_round3_prompt
from ch2tr.utils.hashing import read_jsonl

ROOT = Path(__file__).resolve().parents[1]


class ScriptedJudge(RecordingJudge):
    """Always answers for one system (DIRECT or PIVOT), whatever the A/B order of the round."""

    def __init__(self, name: str, system: str, flores_allowed: bool = True) -> None:
        super().__init__(name, flores_allowed)
        self.letters = {1: "A", 2: "B", 3: "A"} if system == "DIRECT" else {1: "B", 2: "A", 3: "B"}

    def judge(self, prompt: str, round_num: int) -> str:
        obj = json.loads(super().judge(prompt, round_num))
        obj["verdict"] = self.letters[round_num]
        if round_num == 3:
            obj["source_ref_conflict"] = False
        return json.dumps(obj, ensure_ascii=False)


class FlakyJudge(RecordingJudge):
    """Fails round 2 for the one item whose prompt holds `marker`: `fail_times` times, or always when None."""

    def __init__(self, name: str, marker: str, mode: str, fail_times: int | None) -> None:
        super().__init__(name)
        self.marker, self.mode, self.fail_times, self.failed = marker, mode, fail_times, 0

    def judge(self, prompt: str, round_num: int) -> str:
        good = super().judge(prompt, round_num)
        if round_num != 2 or self.marker not in prompt:
            return good
        if self.fail_times is not None and self.failed >= self.fail_times:
            return good
        self.failed += 1
        if self.mode == "exception":
            raise RuntimeError("boom")
        if self.mode == "nan":
            return json.dumps({**json.loads(good), "rationale": float("nan")})
        if self.mode == "extra_key":
            return json.dumps({**json.loads(good), "confidence": 0.9})
        return "not json" if self.mode == "invalid_json" else json.dumps({"verdict": "A"})


# The stop message carries a safe failure code only: a reply or a provider error may echo FLORES+ text or a key.
ERROR_TEXT = {"invalid_json": "invalid_json", "schema": "schema_invalid", "exception": "provider_error:RuntimeError",
              "nan": "non_finite_number", "extra_key": "unexpected_key"}
MODES = list(ERROR_TEXT)


def _numbered(n: int) -> list[dict[str, Any]]:
    return [make_item(f"flores_devtest_{i:04d}", f"测试句子第{i}号。") for i in range(1, n + 1)]


def _ids(path: Path) -> list[str]:
    return [r["id"] for r in read_jsonl(path)]


# ---- items are validated before any judge call ----

ID2 = "flores_devtest_0002"
ID3 = "flores_devtest_0003"


@pytest.mark.parametrize(
    ("overrides", "drop", "needles"),
    [
        ({"id": "flores_devtest_0001"}, (), ["flores_devtest_0001"]),
        ({}, ("pivot_tr",), [ID2, "pivot_tr"]),
        ({"direct_tr": ""}, (), [ID2, "direct_tr"]),
        ({"source_zh": None}, (), [ID2, "source_zh"]),
        ({"id": 7}, (), ["id"]),
    ],
    ids=["duplicate-id", "missing-pivot", "empty-direct", "none-source", "int-id"],
)
def test_bad_item_is_refused_before_any_judge_call(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
    overrides: dict[str, Any], drop: tuple[str, ...], needles: list[str],
) -> None:
    """Catches validating lazily during the rounds (calls made first) or naming no bad id/field."""
    bad = {**make_item(ID2), **overrides}
    for key in drop:
        del bad[key]
    judge = RecordingJudge()
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds([make_item("flores_devtest_0001"), bad, make_item(ID3)], [judge], tmp_path)
    err = capsys.readouterr().err
    assert exc.value.code == 2
    assert judge.calls == []
    assert all(n in err for n in needles)


def test_only_the_first_bad_item_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Catches an implementation that lists every bad item instead of the first one."""
    items = [make_item("flores_devtest_0001"), {k: v for k, v in make_item(ID2).items() if k != "pivot_tr"},
             {**make_item(ID3), "source_zh": ""}]
    judge = RecordingJudge()
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(items, [judge], tmp_path)
    err = capsys.readouterr().err
    assert exc.value.code == 2 and judge.calls == []
    assert ID2 in err and "pivot_tr" in err and ID3 not in err


# ---- bounded retry re-sends the same prompt ----

@pytest.mark.parametrize("mode", MODES)
def test_one_failure_is_retried_with_the_same_prompt(tmp_path: Path, mode: str) -> None:
    """Catches no retry (run dies), a retry that changes the prompt, or a retry that drops/duplicates the row."""
    items = _numbered(4)
    judge = FlakyJudge("flaky", "第3号", mode, fail_times=1)
    res = run_judge_rounds(items, [judge], tmp_path, max_attempts=3)
    given = [i["id"] for i in items]
    for rnd in (1, 2, 3):
        assert _ids(Path(res["run_dir"]) / f"round{rnd}_flaky.jsonl") == given
    sent = [p for rnd, p in judge.calls if rnd == 2 and "第3号" in p]
    assert len(sent) == 2 and sent[0] == sent[1]
    assert len(judge.calls) == len(items) * 3 + 1
    for path in Path(res["run_dir"]).glob("round*.jsonl"):
        assert all("confidence" not in row for row in read_jsonl(path))


# ---- all attempts fail ----

@pytest.mark.parametrize("mode", MODES)
def test_exhausted_attempts_stop_the_run_without_a_fake_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], mode: str
) -> None:
    """Catches retrying past max_attempts, writing a verdict/row for the failed item, a final file or council
    file after failure, a traceback / multi-line message, or a kappa run that accepts the unfinished dir."""
    items = _numbered(4)
    good = RecordingJudge("good")
    flaky = FlakyJudge("flaky", "第3号", mode, fail_times=None)
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(items, [good, flaky], tmp_path, max_attempts=2)
    err = capsys.readouterr().err
    given = [i["id"] for i in items]
    (run_dir,) = list(tmp_path.glob("run_*"))
    assert exc.value.code == 2
    assert len([p for rnd, p in flaky.calls if rnd == 2 and "第3号" in p]) == 2
    assert list(run_dir.glob("round*.jsonl")) == []
    assert not (run_dir / "council.jsonl").exists()
    for name in ("partial_round1_good", "partial_round1_flaky", "partial_round2_good"):
        assert _ids(run_dir / f"{name}.jsonl") == given
    assert _ids(run_dir / "partial_round2_flaky.jsonl") == given[:2]
    assert list(run_dir.glob("partial_round3_*")) == []
    for needle in ("flaky", "round 2", given[2], ERROR_TEXT[mode]):
        assert needle in err
    assert "boom" not in err  # the client's own exception message never reaches the terminal
    assert "Traceback" not in err
    assert "\n" not in err.strip()
    kappa_out = tmp_path / "kappa.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/06_compute_kappa.py"), "--judgments-dir", str(run_dir),
         "--human-labels", str(tmp_path / "none.jsonl"), "--output", str(kappa_out)],
        cwd=tmp_path, env=dict(os.environ), capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 2
    assert len(proc.stderr.strip().splitlines()) == 1 and proc.stderr.startswith("ERROR:")
    assert "partial_" in proc.stderr  # refused by 06's own partial_* guard, not by a later "no judges" error
    assert "Traceback" not in proc.stderr
    assert not kappa_out.exists()


def test_successful_run_leaves_only_final_files(tmp_path: Path) -> None:
    """Catches staged partial_* files left behind after success, or result["files"] listing staged names."""
    res = run_judge_rounds(_numbered(2), [RecordingJudge("one"), RecordingJudge("two")], tmp_path)
    run_dir = Path(res["run_dir"])
    assert list(run_dir.glob("partial_*")) == []
    assert len(res["files"]) == 6
    for f in map(Path, res["files"]):
        assert f.exists() and f.name.startswith("round") and f.name.endswith(".jsonl")


# ---- concurrent judge calls (workers) ----

HANG_GUARD_SEC = 60  # only stops a hang; the release normally comes within milliseconds


class OutOfOrderJudge(FlakyJudge):
    """In round `gate_round` the call for the `marker` item answers only after the call for `release` answered, so
    concurrent calls finish out of item order. Fails like FlakyJudge unless fail_times is 0."""

    def __init__(self, name: str, marker: str, release: str, gate_round: int, fail_times: int | None = 0) -> None:
        super().__init__(name, marker, "exception", fail_times)
        self.release, self.gate_round = release, gate_round
        self.released = threading.Event()
        self.held_until_release = False

    def judge(self, prompt: str, round_num: int) -> str:
        if round_num == self.gate_round and self.marker in prompt and not self.released.is_set():
            self.held_until_release = self.released.wait(HANG_GUARD_SEC)
        try:
            return super().judge(prompt, round_num)
        finally:
            if round_num == self.gate_round and self.release in prompt:
                self.released.set()


def _published(run_dir: Path) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(run_dir.glob("*.jsonl"))}


def test_workers_give_the_same_files_and_rows_in_item_order(tmp_path: Path) -> None:
    """Catches rows written or returned in completion order, or a verdict that changes with concurrency."""
    items = _numbered(8)
    one = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "w1")
    gated = OutOfOrderJudge("judge", "第1号", "第8号", gate_round=1)
    four = run_judge_rounds(items, [gated], tmp_path / "w4", workers=4)
    assert gated.held_until_release  # item 1 answered after item 8: the calls really ran out of order
    files = _published(Path(four["run_dir"]))
    assert files == _published(Path(one["run_dir"]))
    assert len(files) == 4  # three round files and council.jsonl
    assert _ids(Path(four["run_dir"]) / "round1_judge.jsonl") == [i["id"] for i in items]


def test_failure_with_workers_stops_like_one_worker(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Catches rows of items after the failing one kept in the checkpoint, or a different stop than workers=1."""
    items = _numbered(8)
    outcomes = []
    for workers, judge in ((1, FlakyJudge("flaky", "第3号", "exception", None)),
                           (4, OutOfOrderJudge("flaky", "第3号", "第8号", gate_round=2, fail_times=None))):
        out = tmp_path / f"w{workers}"
        with pytest.raises(SystemExit) as exc:
            run_judge_rounds(items, [judge], out, max_attempts=2, workers=workers)
        (run_dir,) = list(out.glob("run_*"))
        failure = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))["failure"]
        err = capsys.readouterr().err.replace(run_dir.as_posix(), "<run>")
        outcomes.append((exc.value.code, failure, err, _published(run_dir)))
    assert judge.held_until_release  # item 8 answered before item 3 failed
    assert outcomes[1] == outcomes[0]
    code, failure, _, files = outcomes[0]
    assert code == 2 and failure["item_id"] == items[2]["id"]
    kept = [json.loads(line)["id"] for line in files["partial_round2_flaky.jsonl"].splitlines()]
    assert kept == [i["id"] for i in items[:2]]


class StartClock:
    """Fake monotonic clock: sleep advances it; `sleeps` records every requested sleep."""

    def __init__(self) -> None:
        self.now, self.sleeps = 100.0, []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_pacer_spaces_call_starts_by_60_over_max_rpm() -> None:
    fake = StartClock()
    pacer = council_module._Pacer(40, fake.clock, fake.sleep)
    starts = []
    for _ in range(4):
        pacer.wait()
        starts.append(fake.now)
    assert starts == [100.0, 101.5, 103.0, 104.5]
    fake.now += 10  # a long gap: the next call starts at once
    pacer.wait()
    assert len(fake.sleeps) == 3


def test_pacer_off_never_sleeps() -> None:
    fake = StartClock()
    pacer = council_module._Pacer(0, fake.clock, fake.sleep)
    for _ in range(5):
        pacer.wait()
    assert fake.sleeps == []


class StartRecordingJudge(RecordingJudge):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.starts: list[float] = []

    def judge(self, prompt: str, round_num: int) -> str:
        self.starts.append(time.monotonic())
        return super().judge(prompt, round_num)


def test_max_rpm_spaces_concurrent_call_starts_and_keeps_rows(tmp_path: Path) -> None:
    """Catches pacing skipped by worker threads or slots handed out twice: the k-th start is k intervals on."""
    max_rpm, interval = 600, 0.1
    items = _numbered(3)
    paced = StartRecordingJudge("judge")
    began = time.monotonic()
    res = run_judge_rounds(items, [paced], tmp_path / "paced", workers=4, max_rpm=max_rpm)
    starts = sorted(paced.starts)
    assert len(starts) == 9
    for k, start in enumerate(starts):
        assert start - began >= k * interval - interval / 10
    plain = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "plain")
    assert _published(Path(res["run_dir"])) == _published(Path(plain["run_dir"]))


def test_pacer_reserves_no_slot_once_stopped() -> None:
    fake = StartClock()
    pacer = council_module._Pacer(40, fake.clock, fake.sleep)
    stop = threading.Event()
    stop.set()
    assert pacer.wait(stop) is False
    assert pacer.wait() is True
    assert fake.sleeps == [] and fake.now == 100.0  # the stopped wait left no slot behind


class StopProbeJudge(RecordingJudge):
    """Item 1 always fails; item 2's first call fails only after `release`; calls starting after it are `late`."""

    def __init__(self) -> None:
        super().__init__("judge")
        self.release = threading.Event()
        self.late: list[str] = []

    def judge(self, prompt: str, round_num: int) -> str:
        if self.release.is_set():
            self.late.append(prompt)
        elif "第2号" in prompt:
            self.release.wait(HANG_GUARD_SEC)
            raise RuntimeError("boom")
        if "第1号" in prompt or "第2号" in prompt:
            raise RuntimeError("boom")
        return super().judge(prompt, round_num)


def test_no_attempt_starts_after_the_round_stopped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Catches a call still running at the stop that goes on retrying (and taking pacer slots) after it."""
    finished = threading.Event()
    real = council_module._judge_with_retries

    def tracked(judge: Any, prompt: str, *args: Any) -> Any:
        try:
            return real(judge, prompt, *args)
        finally:
            if "第2号" in prompt:
                finished.set()

    monkeypatch.setattr(council_module, "_judge_with_retries", tracked)
    judge = StopProbeJudge()
    with pytest.raises(SystemExit):
        run_judge_rounds(_numbered(8), [judge], tmp_path, max_attempts=3, workers=4, max_rpm=600)
    judge.release.set()  # item 2's running call now fails; the round has already stopped
    assert finished.wait(HANG_GUARD_SEC)
    assert judge.late == []


@pytest.mark.parametrize(("value", "code", "expected"), [("0", 0, "0"), ("-1", 2, "CH2TR_SDK_MAX_RETRIES"),
                                                         ("six", 2, "CH2TR_SDK_MAX_RETRIES")])
def test_sdk_retries_follow_the_environment(value: str, code: int, expected: str) -> None:
    """Catches the override ignored (the SDK keeps 6 fast retries) or a bad value ending in a traceback."""
    proc = subprocess.run([sys.executable, "-c", "from ch2tr.judging.council import SDK_MAX_RETRIES as n; print(n)"],
                          env={**os.environ, "CH2TR_SDK_MAX_RETRIES": value}, capture_output=True, text=True,
                          check=False)
    assert proc.returncode == code
    out = proc.stdout.strip() if code == 0 else proc.stderr.strip()
    assert len(out.splitlines()) == 1 and expected in out and "Traceback" not in proc.stderr


class RateLimitError(Exception):
    """Stands in for openai.RateLimitError (HTTP 429); the runner matches it by class name."""


class RateLimitedJudge(RecordingJudge):
    """Answers 429 for its first `limited` calls (every call when None), then answers like RecordingJudge."""

    def __init__(self, name: str, limited: int | None) -> None:
        super().__init__(name)
        self.limited, self.refused = limited, 0

    def judge(self, prompt: str, round_num: int) -> str:
        if self.limited is None or self.refused < self.limited:
            self.refused += 1
            raise RateLimitError("429 Too Many Requests")
        return super().judge(prompt, round_num)


@pytest.fixture
def short_rate_limit_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(council_module, "RATE_LIMIT_FIRST_WAIT_SEC", 0.001)
    monkeypatch.setattr(council_module, "RATE_LIMIT_MAX_WAIT_SEC", 0.002)
    monkeypatch.setattr(council_module, "RATE_LIMIT_BUDGET_SEC", 0.01)


@pytest.mark.usefixtures("short_rate_limit_waits")
def test_each_resend_after_a_rate_limit_takes_a_pacer_slot() -> None:
    """Catches a 429 resend that skips the pacer (a burst of resends past the rate limit)."""
    fake = StartClock()
    pacer = council_module._Pacer(40, fake.clock, fake.sleep)
    limited = RateLimitedJudge("judge", limited=2)
    prompt = council_module._round_prompt(_numbered(1)[0], 1, "v1", "zh-tr")
    _, attempts = council_module._judge_with_retries(limited, prompt, 1, 1, pacer=pacer)
    assert (limited.refused, attempts) == (2, 1)
    assert fake.sleeps == [1.5, 1.5]  # three sends: the first slot at once, then one interval apart


@pytest.mark.usefixtures("short_rate_limit_waits")
def test_rate_limit_is_waited_out_without_using_an_attempt(tmp_path: Path) -> None:
    """Catches a 429 counted as an attempt, a row that differs from a clean call, or a 429 never re-sent."""
    items = _numbered(1)
    limited = RateLimitedJudge("judge", limited=2)
    res = run_judge_rounds(items, [limited], tmp_path / "limited", rounds=(1,), max_attempts=1)
    clean = run_judge_rounds(items, [RecordingJudge("judge")], tmp_path / "clean", rounds=(1,), max_attempts=1)
    assert limited.refused == 2 and len(limited.prompts) == 1
    files = _published(Path(res["run_dir"]))
    assert files == _published(Path(clean["run_dir"]))
    assert json.loads(files["round1_judge.jsonl"])["attempts"] == 1


@pytest.mark.usefixtures("short_rate_limit_waits")
def test_rate_limit_past_the_wait_budget_fails_as_attempts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Catches a 429 retried forever, or one that never counts once the wait budget is spent."""
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(_numbered(1), [RateLimitedJudge("judge", limited=None)], tmp_path, rounds=(1,),
                         max_attempts=2)
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "provider_error:RateLimitError" in err and "after 2 attempt(s)" in err


@pytest.mark.parametrize(("flag", "bad"), [("--workers", "0"), ("--workers", "65"), ("--max-rpm", "-1"),
                                           ("--max-rpm", "601"), ("--batch-size", "0"), ("--batch-size", "21")])
def test_05_refuses_out_of_range_run_options(tmp_path: Path, flag: str, bad: str) -> None:
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--mock", flag, bad,
                           "--output-dir", str(tmp_path / "out")], cwd=tmp_path, env=dict(os.environ),
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 2
    assert len(proc.stderr.strip().splitlines()) == 1 and flag in proc.stderr and bad in proc.stderr
    assert not (tmp_path / "out").exists()


# ---- strict reply parsing ----

@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_parse_strict_json_refuses_non_finite_numbers(token: str) -> None:
    """Catches json.loads defaults accepting NaN/Infinity, which later breaks strict JSON consumers."""
    good = RecordingJudge().judge(format_round1_prompt("s", "a", "b"), 1)
    raw = json.dumps({**json.loads(good), "rationale": "XX"}).replace('"XX"', token)
    with pytest.raises(ValueError, match="invalid JSON"):
        parse_strict_json(raw, 1)


@pytest.mark.parametrize("round_num", [1, 3])
def test_parse_strict_json_refuses_unexpected_key_but_keeps_valid_reply(round_num: int) -> None:
    """Catches accepting extra keys (stored verbatim) or rejecting a reply that has none."""
    prompt = format_round1_prompt("s", "a", "b") if round_num == 1 else format_round3_prompt("s", "r", "a", "b")
    good = json.loads(RecordingJudge().judge(prompt, round_num))
    assert parse_strict_json(json.dumps(good), round_num) == good
    with pytest.raises(ValueError, match="schema") as exc:
        parse_strict_json(json.dumps({**good, "confidence": 0.9}), round_num)
    assert "confidence" in str(exc.value)


# ---- max_attempts ----

@pytest.mark.parametrize(
    ("cfg", "expected"),
    [({}, 3), ({"council": {}}, 3), ({"council": None}, 3), ({"council": {"max_attempts": 5}}, 5)],
    ids=["no-section", "no-key", "empty-section", "set"],
)
def test_max_attempts_from_config(cfg: dict[str, Any], expected: int) -> None:
    """Catches a wrong default or ignoring the configured value."""
    assert max_attempts_from_config(cfg) == expected
    assert DEFAULT_MAX_ATTEMPTS == 3


@pytest.mark.parametrize("bad", [0, -1, "3", True, 2.5, None], ids=repr)
def test_bad_max_attempts_is_refused(bad: Any, capsys: pytest.CaptureFixture[str]) -> None:
    """Catches accepting bool (an int subclass), strings, floats, None, or values below 1."""
    with pytest.raises(SystemExit) as exc:
        max_attempts_from_config({"council": {"max_attempts": bad}})
    assert exc.value.code == 2
    assert "max_attempts" in capsys.readouterr().err


def test_council_section_that_is_not_a_mapping_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    """Catches a crash with a traceback (or silent acceptance) when `council:` holds a scalar."""
    with pytest.raises(SystemExit) as exc:
        max_attempts_from_config({"council": 5})
    assert exc.value.code == 2
    assert "council" in capsys.readouterr().err


@pytest.mark.parametrize("bad", [0, True, 2.5], ids=repr)
def test_bad_attempts_never_call_a_judge(tmp_path: Path, capsys: pytest.CaptureFixture[str], bad: Any) -> None:
    """Catches run_judge_rounds trusting its argument: zero attempts would silently drop every row,
    and a bool or float must not pass as a count."""
    judge = RecordingJudge()
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(_numbered(2), [judge], tmp_path, max_attempts=bad)
    assert exc.value.code == 2 and judge.calls == []
    assert "max_attempts" in capsys.readouterr().err
    assert list(tmp_path.glob("run_*")) == []


def test_shipped_config_uses_the_default_attempts() -> None:
    """Catches a shipped configs/judges.yaml whose council.max_attempts is not 3."""
    yaml = pytest.importorskip("yaml")
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text(encoding="utf-8"))
    assert max_attempts_from_config(cfg) == 3


# ---- written rows match the given ids ----

IDS = ["a", "b", "c"]


def test_check_written_ids_accepts_the_exact_ids() -> None:
    """Catches a check that rejects a correct, ordered or reordered result."""
    assert check_written_ids([{"id": "a"}, {"id": "b"}, {"id": "c"}], IDS, "round 1 nim") is None
    assert check_written_ids([{"id": "c"}, {"id": "a"}, {"id": "b"}], IDS, "round 1 nim") is None


@pytest.mark.parametrize(
    "written",
    [["a", "b"], ["a", "b", "b"], ["a", "b", "z"]],
    ids=["missing", "duplicated-same-length", "unexpected-same-length"],
)
def test_check_written_ids_refuses_any_difference(written: list[str]) -> None:
    """Catches a length-only or set-only comparison."""
    with pytest.raises(SystemExit) as exc:
        check_written_ids([{"id": i} for i in written], IDS, "round 1 nim")
    assert exc.value.code == 2


# ---- council rows ----

def _build(item_id: str, r1: dict[str, str], r2: dict[str, str], r3: dict[str, str] | None = None,
           conflicts: dict[str, bool] | None = None) -> dict[str, Any]:
    r3 = r3 if r3 is not None else {j: "DIRECT" for j in r1}
    conflicts = conflicts if conflicts is not None else {j: False for j in r1}
    by_round: dict[int, dict[str, list[dict[str, Any]]]] = {}
    for rnd, votes in ((1, r1), (2, r2), (3, r3)):
        by_round[rnd] = {
            j: [{"id": item_id, "verdict_system": v, **({"source_ref_conflict": conflicts[j]} if rnd == 3 else {})}]
            for j, v in votes.items()
        }
    return build_council_rows([make_item(item_id)], by_round)[0]


SPLIT_1_1 = {"nim": "DIRECT", "claude": "PIVOT"}
BOTH_P = {"nim": "PIVOT", "claude": "PIVOT"}
BOTH_D = {"nim": "DIRECT", "claude": "DIRECT"}
DIRECT_2_OF_3 = {"nim": "DIRECT", "claude": "DIRECT", "gemini": "PIVOT"}


@pytest.mark.parametrize(
    ("item_id", "r1", "r2", "c1", "c2", "final"),
    [
        ("flores_devtest_0001", SPLIT_1_1, SPLIT_1_1, "REVIEW", "REVIEW", "REVIEW"),
        ("flores_devtest_0001", BOTH_P, BOTH_P, "PIVOT", "PIVOT", "PIVOT"),
        ("flores_devtest_0001", BOTH_P, BOTH_D, "PIVOT", "DIRECT", "REVIEW"),
        ("flores_devtest_0001", BOTH_D, SPLIT_1_1, "DIRECT", "REVIEW", "REVIEW"),
        ("diag_1", DIRECT_2_OF_3, DIRECT_2_OF_3, "DIRECT", "DIRECT", "DIRECT"),
        ("diag_1", {"nim": "DIRECT", "claude": "PIVOT", "gemini": "TIE"},
         {"nim": "DIRECT", "claude": "PIVOT", "gemini": "TIE"}, "REVIEW", "REVIEW", "REVIEW"),
        ("diag_1", {"nim": "REVIEW", "claude": "REVIEW", "gemini": "DIRECT"},
         {"nim": "REVIEW", "claude": "REVIEW", "gemini": "DIRECT"}, "REVIEW", "REVIEW", "REVIEW"),
    ],
    ids=["split-2", "agree-2", "flip-r1-r2", "r2-split-only", "two-of-three", "three-way", "two-review"],
)
def test_council_row_votes_and_verdicts(item_id: str, r1: dict[str, str], r2: dict[str, str],
                                        c1: str, c2: str, final: str) -> None:
    """Catches plurality instead of majority, a 1-1 split not going to REVIEW, REVIEW votes outvoted,
    or final ignoring a round 1 / round 2 flip."""
    row = _build(item_id, r1, r2)
    assert set(row) == COUNCIL_KEYS
    assert row["id"] == item_id
    assert sorted(row["judges"]) == sorted(r1)
    assert row["r1_votes"] == r1 and row["r2_votes"] == r2
    assert (row["r1_council"], row["r2_council"], row["final"]) == (c1, c2, final)


def test_round_three_votes_and_council() -> None:
    """Catches round 3 votes being left out or aggregated differently from rounds 1 and 2."""
    row = _build("diag_1", DIRECT_2_OF_3, DIRECT_2_OF_3, r3={"nim": "PIVOT", "claude": "PIVOT", "gemini": "DIRECT"})
    assert row["r3_votes"] == {"nim": "PIVOT", "claude": "PIVOT", "gemini": "DIRECT"}
    assert row["r3_council"] == "PIVOT"


@pytest.mark.parametrize(
    ("item_id", "stratum"),
    [("diag_7", "diagnostics"), ("rev_7", "diagnostics"), ("flores_devtest_0007", "devtest")],
)
def test_stratum_from_id_prefix(item_id: str, stratum: str) -> None:
    """Catches a stratum that checks only one diagnostic prefix or defaults the wrong way."""
    assert _build(item_id, BOTH_D, BOTH_D)["stratum"] == stratum


@pytest.mark.parametrize(
    ("conflicts", "expected"),
    [({"nim": True, "claude": False}, True), ({"nim": False, "claude": True}, True),
     ({"nim": False, "claude": False}, False)],
)
def test_source_ref_conflict_any(conflicts: dict[str, bool], expected: bool) -> None:
    """Catches checking only the first judge, requiring all judges to agree, or a constant."""
    assert _build("flores_devtest_0001", BOTH_D, BOTH_D, conflicts=conflicts)["source_ref_conflict_any"] is expected


def test_item_without_rows_is_kept_in_input_order() -> None:
    """Catches dropping an item that no judge rated, or emitting rows in dict order instead of input order."""
    items = [make_item("flores_devtest_0001"), make_item("flores_devtest_0002"), make_item("flores_devtest_0003")]
    by_round = {
        rnd: {j: [{"id": i, "verdict_system": "DIRECT", "source_ref_conflict": False}
                  for i in ("flores_devtest_0003", "flores_devtest_0001")] for j in ("nim", "claude")}
        for rnd in (1, 2, 3)
    }
    rows = build_council_rows(items, by_round)
    assert [r["id"] for r in rows] == [i["id"] for i in items]
    assert rows[1]["judges"] == []
    assert rows[1]["r1_votes"] == {} and rows[1]["r2_votes"] == {} and rows[1]["r3_votes"] == {}
    assert sorted(rows[0]["judges"]) == ["claude", "nim"]


# ---- prompts sent to the judges ----

def test_prompts_order_candidates_per_round_and_hide_reference_until_round_three(tmp_path: Path) -> None:
    """Catches wrong A/B order per round, a swapped round-3 mapping, or the reference leaking into R1/R2."""
    item = make_item("flores_devtest_0001", "SRCTEXT", "REFTEXT", "DIRECTTEXT", "PIVOTTEXT")
    judge = RecordingJudge()
    run_judge_rounds([item], [judge], tmp_path)
    by_round = dict(judge.calls)
    assert by_round[1] == format_round1_prompt("SRCTEXT", "DIRECTTEXT", "PIVOTTEXT")
    assert by_round[2] == format_round1_prompt("SRCTEXT", "PIVOTTEXT", "DIRECTTEXT")
    assert by_round[3] == format_round3_prompt("SRCTEXT", "REFTEXT", "DIRECTTEXT", "PIVOTTEXT")
    assert by_round[1].index("DIRECTTEXT") < by_round[1].index("PIVOTTEXT")
    assert by_round[2].index("PIVOTTEXT") < by_round[2].index("DIRECTTEXT")
    assert by_round[3].index("DIRECTTEXT") < by_round[3].index("PIVOTTEXT")
    assert [rnd for rnd, p in judge.calls if "REFTEXT" in p] == [3]


# ---- run-level council file ----

DEV = make_item("flores_devtest_0001", "这是一句开发测试句子。", "Gelistirme referans cumlesi.",
            "Gelistirme dogrudan ceviri.", "Gelistirme pivot ceviri.")
DIAG = make_item("diag_90", "这是一句诊断测试句子。", "Tani referans cumlesi.", "Tani dogrudan ceviri.", "Tani pivot ceviri.")


def _run_council(tmp_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    judges = [ScriptedJudge("nim", "DIRECT"), ScriptedJudge("claude", "PIVOT"),
              ScriptedJudge("gemini", "DIRECT", flores_allowed=False)]
    res = run_judge_rounds([DEV, DIAG], judges, tmp_path, team_items={(DIAG["source_zh"], DIAG["reference_tr"])})
    text = Path(res["council_file"]).read_text(encoding="utf-8")
    return res, read_jsonl(res["council_file"]), text


def test_run_writes_council_file_in_input_order(tmp_path: Path) -> None:
    """Catches a council_file that is missing, not in the run dir, or has dropped / reordered items."""
    res, rows, _ = _run_council(tmp_path)
    assert res["council_file"] == f"{res['run_dir']}/council.jsonl"
    assert [r["id"] for r in rows] == [DEV["id"], DIAG["id"]]


def test_run_council_panels_and_finals(tmp_path: Path) -> None:
    """Catches Gemini voting on FLORES+ items, Gemini missing on diagnostics, or wrong aggregation."""
    _, rows, _ = _run_council(tmp_path)
    dev, diag = rows
    assert sorted(dev["judges"]) == ["claude", "nim"] and dev["final"] == "REVIEW"
    assert "gemini" in diag["judges"] and diag["final"] == "DIRECT"
    assert all(set(r) == COUNCIL_KEYS for r in rows)
    assert dev["r3_votes"] == {"nim": "DIRECT", "claude": "PIVOT"} and dev["r3_council"] == "REVIEW"
    assert diag["r3_votes"] == {"nim": "DIRECT", "claude": "PIVOT", "gemini": "DIRECT"}
    assert diag["r3_council"] == "DIRECT"


def test_council_file_holds_no_item_text(tmp_path: Path) -> None:
    """Catches council rows copying source, reference or candidate text (FLORES+ text must stay out)."""
    _, _, text = _run_council(tmp_path)
    for item in (DEV, DIAG):
        for field in ("source_zh", "reference_tr", "direct_tr", "pivot_tr"):
            assert item[field] not in text


# ---- a run dir is never reused ----

FIXED_NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)


class _FrozenDatetime:
    @staticmethod
    def now(tz: Any = None) -> datetime:
        return FIXED_NOW


def _snapshot(run_dir: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(run_dir.iterdir())}


def test_second_run_in_the_same_second_leaves_the_first_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Catches reusing/overwriting the first run's dir (exist_ok) or calling a judge before refusing."""
    monkeypatch.setattr(council_module, "datetime", _FrozenDatetime)
    first = run_judge_rounds(_numbered(2), [RecordingJudge("one")], tmp_path)
    before = _snapshot(Path(first["run_dir"]))
    capsys.readouterr()
    second_judge = RecordingJudge("two")
    with pytest.raises(SystemExit) as exc:
        run_judge_rounds(_numbered(2), [second_judge], tmp_path)
    assert exc.value.code == 2
    assert Path(first["run_dir"]).name == "run_20260102T030405Z"
    assert "same second" in capsys.readouterr().err
    assert second_judge.calls == []
    assert _snapshot(Path(first["run_dir"])) == before
    assert list(tmp_path.glob("run_*")) == [Path(first["run_dir"])]
