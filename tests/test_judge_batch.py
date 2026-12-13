"""v1-batch judging: several items per call, validated per item, re-asked in smaller chunks, resumable."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from judge_stubs import RecordingJudge, make_item

from ch2tr.judging.council import run_judge_rounds
from ch2tr.judging.prompts import prompt_template_hashes, split_batch_prompt
from ch2tr.utils.hashing import read_jsonl

PROMPT_FIELDS = ("prompt_sha256", "prompt_version", "batch_size")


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
