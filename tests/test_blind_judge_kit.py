"""06d_blind_judge_kit.py: render the NIM judge's terse batch prompts to files, collect replies into a judge run."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from judge_stubs import RecordingJudge, load_script, make_item

from ch2tr.judging.council import (
    build_anthropic_request,
    round_mapping,
    run_judge_rounds,
)
from ch2tr.judging.kappa import cohen_kappa
from ch2tr.utils.hashing import read_jsonl, write_jsonl

# deliberately not sorted: diag ids among descending flores ids
IDS = [
    "flores_devtest_0009", "flores_devtest_0003", "diag_zh_0002", "flores_devtest_0007", "flores_devtest_0001",
    "diag_zh_0001", "flores_devtest_0010", "flores_devtest_0002", "diag_zh_0004", "flores_devtest_0005",
    "diag_zh_0003", "flores_devtest_0004",
]
CHUNKS = [IDS[0:5], IDS[5:10], IDS[10:12]]
JUDGE, LABEL = "claude_blind_judge", "claude-test-label"
PV = "v1-batch-terse"


def _texts(n: int) -> dict[str, str]:
    return {"source": f"源文本第{n}句，测试。", "reference": f"Referans {n} cümle ğış",
            "direct": f"Doğrudan çeviri {n} ğış", "pivot": f"Pivot çeviri {n} şöyle"}


FIXTURE_TEXTS = [t for i in range(len(IDS)) for t in _texts(i).values()]


def _items() -> list[dict[str, Any]]:
    out = []
    for n, item_id in enumerate(IDS):
        t = _texts(n)
        out.append(make_item(item_id, t["source"], t["reference"], t["direct"], t["pivot"]))
    return out


@pytest.fixture
def kit() -> ModuleType:
    return load_script("06d_blind_judge_kit.py")


@pytest.fixture
def input_path(tmp_path: Path) -> Path:
    path = tmp_path / "judge_input.jsonl"
    write_jsonl(path, _items())
    return path


def _render(kit: ModuleType, tmp_path: Path, input_path: Path, name: str = "batches") -> Path:
    out = tmp_path / name
    assert kit.main(["render", "--input", str(input_path), "--round", "1", "--batch-size", "5",
                     "--prompt-version", PV, "--out-dir", str(out)]) == 0
    return out


def _user_texts(kit: ModuleType, batches: Path) -> list[str]:
    files = sorted(batches.glob("batch_*.txt"))
    return [kit.split_batch_text(f.read_bytes().decode("utf-8"))[1] for f in files]


def _reference(tmp_path: Path, input_path: Path) -> tuple[Path, RecordingJudge, list[dict[str, Any]]]:
    judge = RecordingJudge("nim_judge")
    result = run_judge_rounds(read_jsonl(input_path), [judge], tmp_path / "ref", rounds=(1,),
                              prompt_version=PV, batch_size=5)
    run_dir = Path(result["run_dir"])
    return run_dir, judge, read_jsonl(run_dir / "round1_nim_judge.jsonl")


def _write_responses(kit: ModuleType, batches: Path, tmp_path: Path, edit: Any = None) -> Path:
    resp = tmp_path / "responses"
    resp.mkdir(exist_ok=True)
    for n, user in enumerate(_user_texts(kit, batches), start=1):
        raw = RecordingJudge("nim_judge").judge(user, 1)  # same mock answers as the reference run
        (resp / f"response_{n:02d}.txt").write_text(edit(n, raw) if edit else raw, encoding="utf-8")
    return resp


def _collect(kit: ModuleType, batches: Path, resp: Path, out: Path) -> int:
    return kit.main(["collect", "--batches-dir", str(batches), "--responses-dir", str(resp),
                     "--out-run-dir", str(out), "--judge", JUDGE, "--model", LABEL])


def _setup(kit: ModuleType, tmp_path: Path, input_path: Path, edit: Any = None) -> tuple[Path, Path, Path]:
    batches = _render(kit, tmp_path, input_path)
    resp = _write_responses(kit, batches, tmp_path, edit)
    return batches, resp, tmp_path / "run_b"


def _manifest(out: Path) -> dict[str, Any]:
    return json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))


# ---- render ----

def test_render_refuses_out_dir_with_files(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    out = tmp_path / "batches"
    out.mkdir()
    (out / "keep.txt").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        _render(kit, tmp_path, input_path)
    assert exc.value.code == 2
    assert list(out.glob("batch_*.txt")) == []
    assert (out / "keep.txt").read_text(encoding="utf-8") == "x"


def test_render_accepts_empty_existing_out_dir(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    (tmp_path / "batches").mkdir()
    out = _render(kit, tmp_path, input_path)
    assert (out / "batches.json").is_file()


def test_render_chunks_in_input_order(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    out = _render(kit, tmp_path, input_path)
    assert sorted(p.name for p in out.iterdir()) == ["batch_01.txt", "batch_02.txt", "batch_03.txt", "batches.json"]
    plan = json.loads((out / "batches.json").read_text(encoding="utf-8"))
    assert [b["ids"] for b in plan["batches"]] == CHUNKS
    assert [b["file"] for b in plan["batches"]] == ["batch_01.txt", "batch_02.txt", "batch_03.txt"]


def test_render_files_are_byte_identical_to_runner_prompts(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    out = _render(kit, tmp_path, input_path)
    _, judge, _ = _reference(tmp_path, input_path)
    assert len(judge.prompts) == 3
    for n, prompt in enumerate(judge.prompts, start=1):
        system = build_anthropic_request("m", prompt, 1).get("system", "")
        expected = ("=====SYSTEM=====\n" + system + "\n=====USER=====\n" + prompt + "\n=====END=====\n").encode("utf-8")
        data = (out / f"batch_{n:02d}.txt").read_bytes()
        assert data == expected
        assert kit.split_batch_text(data.decode("utf-8")) == (system, prompt)
    assert "ğış".encode() in (out / "batch_01.txt").read_bytes()


def test_batches_json_values(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    out = _render(kit, tmp_path, input_path)
    _, _, ref_rows = _reference(tmp_path, input_path)
    plan = json.loads((out / "batches.json").read_text(encoding="utf-8"))
    assert plan["round"] == 1
    assert plan["mapping"] == round_mapping(1) == {"A": "DIRECT", "B": "PIVOT"}
    assert (plan["prompt_version"], plan["batch_size"], plan["n_items"]) == (PV, 5, 12)
    assert plan["input_sha256"] == hashlib.sha256(input_path.read_bytes()).hexdigest()
    by_id = {r["id"]: r["prompt_sha256"] for r in ref_rows}
    for batch in plan["batches"]:
        assert {by_id[i] for i in batch["ids"]} == {batch["prompt_sha256"]}


def test_render_stdout_has_no_prompt_text(kit: ModuleType, tmp_path: Path, input_path: Path,
                                          capsys: pytest.CaptureFixture[str]) -> None:
    _render(kit, tmp_path, input_path)
    out = capsys.readouterr().out
    assert out.strip()
    assert not [t for t in FIXTURE_TEXTS if t in out]


# ---- collect ----

def test_collect_complete_rows_match_runner_rows(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    batches, resp, out = _setup(kit, tmp_path, input_path)
    _, _, ref_rows = _reference(tmp_path, input_path)
    assert _collect(kit, batches, resp, out) == 0
    assert sorted(p.name for p in out.iterdir()) == ["round1_claude_blind_judge.jsonl", "run_manifest.json"]
    rows = read_jsonl(out / "round1_claude_blind_judge.jsonl")
    assert [r["id"] for r in rows] == IDS
    assert rows == [{**r, "judge": JUDGE, "model": LABEL} for r in ref_rows]


def test_collect_manifest_complete(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    batches, resp, out = _setup(kit, tmp_path, input_path)
    _collect(kit, batches, resp, out)
    m = _manifest(out)
    assert (m["status"], m["n_valid"], m["n_missing"], m["mode"]) == ("complete", 12, 0, "blind-subagent")
    assert (m["prompt_version"], m["judge_batch_size"], m["model"], m["run_id"]) == (PV, 5, LABEL, "run_b")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", m["created_utc"])
    note = m["blinding_note"].lower()
    for word in ("exploratory", "post-deadline", "subagent", "one rendered batch file", "temperature",
                 "same model family"):
        assert word in note


def test_collect_missing_response_file_gives_partial(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    batches, resp, out = _setup(kit, tmp_path, input_path)
    (resp / "response_02.txt").unlink()
    _collect(kit, batches, resp, out)
    assert sorted(p.name for p in out.iterdir()) == ["partial_round1_claude_blind_judge.jsonl", "run_manifest.json"]
    rows = read_jsonl(out / "partial_round1_claude_blind_judge.jsonl")
    assert [r["id"] for r in rows] == CHUNKS[0] + CHUNKS[2]
    m = _manifest(out)
    assert (m["status"], m["n_valid"], m["n_missing"]) == ("partial", 7, 5)


def _edit_batch1(fn: Any) -> Any:
    return lambda n, raw: fn(json.loads(raw)) if n == 1 else raw


def test_collect_per_id_failures_keep_rest_of_batch(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    def damage(obj: dict[str, Any]) -> str:
        del obj[CHUNKS[0][0]]
        obj[CHUNKS[0][1]]["rationale"] = "x"
        obj[CHUNKS[0][2]]["verdict"] = "C"
        return json.dumps(obj)

    batches, resp, out = _setup(kit, tmp_path, input_path, _edit_batch1(damage))
    _collect(kit, batches, resp, out)
    rows = read_jsonl(out / "partial_round1_claude_blind_judge.jsonl")
    assert [r["id"] for r in rows] == CHUNKS[0][3:] + CHUNKS[1] + CHUNKS[2]
    assert _manifest(out)["n_missing"] == 3


@pytest.mark.parametrize("reply", [
    "I think the first is better.",
    "[1, 2, 3]",
    json.dumps({"flores_devtest_9999": {"verdict": "A", "target_lang_ok_A": True, "target_lang_ok_B": True}}),
    "",
], ids=["prose", "array", "unasked-id", "empty"])
def test_collect_whole_reply_refused(kit: ModuleType, tmp_path: Path, input_path: Path, reply: str) -> None:
    batches, resp, out = _setup(kit, tmp_path, input_path)
    (resp / "response_01.txt").write_text(reply, encoding="utf-8")
    assert _collect(kit, batches, resp, out) == 0
    rows = read_jsonl(out / "partial_round1_claude_blind_judge.jsonl")
    assert [r["id"] for r in rows] == CHUNKS[1] + CHUNKS[2]
    assert not (out / "round1_claude_blind_judge.jsonl").exists()
    assert _manifest(out)["n_missing"] == 5


def test_collect_refuses_non_empty_out_run_dir(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    batches, resp, out = _setup(kit, tmp_path, input_path)
    out.mkdir()
    (out / "old.txt").write_text("old", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        _collect(kit, batches, resp, out)
    assert exc.value.code == 2
    assert [p.name for p in out.iterdir()] == ["old.txt"]
    assert (out / "old.txt").read_text(encoding="utf-8") == "old"


def test_collect_stdout_counts_without_text(kit: ModuleType, tmp_path: Path, input_path: Path,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    batches, resp, out = _setup(kit, tmp_path, input_path)
    capsys.readouterr()
    _collect(kit, batches, resp, out)
    text = capsys.readouterr().out
    assert "valid=12" in text and "missing=0" in text
    assert not [t for t in FIXTURE_TEXTS if t in text]


# ---- 06c integration ----

def test_collected_run_is_readable_by_inter_judge_kappa(kit: ModuleType, tmp_path: Path, input_path: Path) -> None:
    flip = {"A": "B", "B": "A", "TIE": "A", "REVIEW": "A"}
    changed = {CHUNKS[0][0], CHUNKS[0][3], CHUNKS[1][1]}

    def edit(n: int, raw: str) -> str:
        obj = json.loads(raw)
        for item_id in obj:
            if item_id in changed:
                obj[item_id]["verdict"] = flip[obj[item_id]["verdict"]]
        return json.dumps(obj)

    batches, resp, run_b = _setup(kit, tmp_path, input_path, edit)
    run_a, _, _ = _reference(tmp_path, input_path)
    assert _collect(kit, batches, resp, run_b) == 0
    labels = tmp_path / "labels.jsonl"
    write_jsonl(labels, [{"id": i, "verdict_system": "direct" if n % 2 else "pivot"} for n, i in enumerate(IDS)])
    out_json = tmp_path / "kappa.json"
    kappa = load_script("06c_inter_judge_kappa.py")
    assert kappa.main(["--run-a", str(run_a), "--run-b", str(run_b), "--judge-a", "nim_judge", "--judge-b", JUDGE,
                       "--labels", str(labels), "--output", str(out_json)]) == 0
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["judge_b"]["model"] == LABEL
    assert report["judge_b"]["prompt_version"] == PV
    assert report["judge_b"]["run"]["mode"] == "blind-subagent"
    flores = [i for i in IDS if i.startswith("flores_devtest")]
    a = {r["id"]: r["verdict_system"] for r in read_jsonl(run_a / "round1_nim_judge.jsonl")}
    b = {r["id"]: r["verdict_system"] for r in read_jsonl(run_b / "round1_claude_blind_judge.jsonl")}
    assert any(a[i] != b[i] for i in flores)
    got = report["strata"]["flores_devtest"]["a_vs_b"]
    assert got["n"] == len(flores)
    assert got["kappa"] == cohen_kappa([a[i] for i in flores], [b[i] for i in flores])["kappa"]
