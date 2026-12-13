"""06c_inter_judge_kappa.py: exploratory kappa of two judge runs against the human labels and each other."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from judge_stubs import load_script

from ch2tr.judging.kappa import LABELS, cohen_kappa, mchugh_band

SECRET = "SECRET-RATIONALE-测试"
HEAD = [f"flores_devtest_{i:04d}" for i in range(1, 9)]
DIAG = [f"diag_zh_{i:04d}" for i in range(1, 5)]
IDS = HEAD + DIAG
VA = ["A", "B", "TIE", "A", "B", "REVIEW", "A", "B", "A", "TIE", "B", "A"]
VB = ["A", "A", "TIE", "B", "B", "A", "B", "B", "A", "REVIEW", "A", "A"]
HUMAN = ["DIRECT", "PIVOT", "TIE", "PIVOT", "PIVOT", "REVIEW", "DIRECT", "DIRECT", "DIRECT", "TIE", "PIVOT", "PIVOT"]
ROUND1 = {"A": "DIRECT", "B": "PIVOT", "TIE": "TIE", "REVIEW": "REVIEW"}
ROUND2 = {"A": "PIVOT", "B": "DIRECT", "TIE": "TIE", "REVIEW": "REVIEW"}
PAIR_KEYS = {"n", "kappa", "ci95", "po", "status", "band"}


@pytest.fixture
def mod() -> ModuleType:
    return load_script("06c_inter_judge_kappa.py")


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def _row(item_id: str, rnd: int, judge: str, model: str | None, pv: str, verdict: Any, vs: str) -> dict[str, Any]:
    row = {"id": item_id, "round": rnd, "judge": judge, "model": model, "prompt_version": pv, "verdict": verdict,
           "mapping": {"A": "x"}, "verdict_system": vs, "rationale": SECRET}
    if model is None:
        del row["model"]
    return row


def _make_run(tmp_path: Path, name: str, model: str, pairs: list[tuple[str, str]], *, judge: str = "nim_judge",
              pv: str = "v1", rnd: int = 1, manifest: Any = None) -> Path:
    mapping = ROUND1 if rnd == 1 else ROUND2
    run_dir = tmp_path / name
    run_dir.mkdir()
    _write(run_dir / f"round{rnd}_{judge}.jsonl",
           [_row(i, rnd, judge, model, pv, v, mapping[v]) for i, v in pairs])
    if manifest is not None:
        (run_dir / "run_manifest.json").write_text(
            manifest if isinstance(manifest, str) else json.dumps(manifest), encoding="utf-8")
    return run_dir


def _labels(tmp_path: Path, ids: list[str] = IDS, human: list[str] = HUMAN) -> Path:
    path = tmp_path / "labels.jsonl"
    _write(path, [{"id": i, "verdict_system": h.lower(), "notes": SECRET} for i, h in zip(ids, human, strict=True)])
    return path


def _std(tmp_path: Path, rnd: int = 1) -> tuple[Path, Path]:
    _labels(tmp_path)
    run_a = _make_run(tmp_path, "run_a", "model-a", list(zip(IDS, VA, strict=True)), rnd=rnd)
    run_b = _make_run(tmp_path, "run_b", "model-b", list(zip(IDS, VB, strict=True)), rnd=rnd)
    return run_a, run_b


def _args(tmp_path: Path, run_a: Path, run_b: Path, *extra: str) -> list[str]:
    return ["--run-a", str(run_a), "--run-b", str(run_b), "--labels", str(tmp_path / "labels.jsonl"),
            "--output", str(tmp_path / "out" / "out.json"), *extra]


def _report(mod: ModuleType, tmp_path: Path, run_a: Path, run_b: Path, *extra: str) -> dict[str, Any]:
    (tmp_path / "out").mkdir(exist_ok=True)
    assert mod.main(_args(tmp_path, run_a, run_b, *extra)) == 0
    return json.loads((tmp_path / "out" / "out.json").read_text(encoding="utf-8"))


def _exit2(mod: ModuleType, tmp_path: Path, run_a: Path, run_b: Path, capsys: pytest.CaptureFixture[str],
           *extra: str) -> str:
    (tmp_path / "out").mkdir(exist_ok=True)
    with pytest.raises(SystemExit) as exc:
        mod.main(_args(tmp_path, run_a, run_b, *extra))
    assert exc.value.code == 2
    assert not (tmp_path / "out" / "out.json").exists()
    err = capsys.readouterr().err
    assert len(err.strip().splitlines()) == 1
    return err


def _expected(x: list[str], y: list[str]) -> dict[str, Any]:
    stats = cohen_kappa(x, y)
    return {**{k: stats[k] for k in ("n", "kappa", "ci95", "po", "status")}, "band": mchugh_band(stats["kappa"])}


def _sys(verdicts: list[str], mapping: dict[str, str] = ROUND1) -> list[str]:
    return [mapping[v] for v in verdicts]


def _check_strata(report: dict[str, Any], human: list[str], a: list[str], b: list[str]) -> None:
    for name, sl in (("flores_devtest", slice(0, 8)), ("diagnostics", slice(8, 12))):
        got = report["strata"][name]
        assert got["n_items"] == len(human[sl])
        assert got["human_vs_a"] == _expected(human[sl], a[sl])
        assert got["human_vs_b"] == _expected(human[sl], b[sl])
        assert got["a_vs_b"] == _expected(a[sl], b[sl])
        assert set(got["human_vs_a"]) == PAIR_KEYS
        for side, labels in (("a", a[sl]), ("b", b[sl])):
            assert got["judge_label_counts"][side] == {lab: labels.count(lab) for lab in LABELS}


def test_pairs_and_counts_match_cohen_kappa(mod: ModuleType, tmp_path: Path) -> None:
    run_a, run_b = _std(tmp_path)
    report = _report(mod, tmp_path, run_a, run_b)
    a, b = _sys(VA), _sys(VB)
    # a swapped a/b, or human_vs_a computed against b, would collide: the fixture makes them differ
    assert _expected(HUMAN[:8], a[:8]) != _expected(HUMAN[:8], b[:8])
    _check_strata(report, HUMAN, a, b)
    assert report["strata"]["flores_devtest"]["reported"] is True
    assert report["strata"]["diagnostics"]["reported"] is False
    assert report["ids_only_in_a"] == 0 and report["ids_only_in_b"] == 0


def test_partial_file_beside_complete_changes_nothing(mod: ModuleType, tmp_path: Path) -> None:
    run_a, run_b = _std(tmp_path)
    _write(run_a / "partial_round1_nim_judge.jsonl", [_row("flores_devtest_9999", 1, "nim_judge", "model-a", "v1", "A", "DIRECT")])
    _write(run_b / "partial_round1_nim_judge.jsonl", [_row(HEAD[0], 1, "nim_judge", "other", "v9", "B", "PIVOT")])
    report = _report(mod, tmp_path, run_a, run_b)
    _check_strata(report, HUMAN, _sys(VA), _sys(VB))
    assert report["ids_only_in_a"] == 0 and report["ids_only_in_b"] == 0
    assert report["judge_b"]["model"] == "model-b"


def test_missing_complete_file_exits_2_even_with_partial(mod: ModuleType, tmp_path: Path,
                                                         capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    (run_b / "round1_nim_judge.jsonl").rename(run_b / "partial_round1_nim_judge.jsonl")
    _exit2(mod, tmp_path, run_a, run_b, capsys)


@pytest.mark.parametrize("case", ["model", "prompt_version", "missing_model"])
def test_mixed_run_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], case: str) -> None:
    run_a, run_b = _std(tmp_path)
    rows = [json.loads(line) for line in (run_a / "round1_nim_judge.jsonl").read_text(encoding="utf-8").splitlines()]
    if case == "missing_model":
        del rows[3]["model"]
    else:
        rows[3][case] = "changed"
    _write(run_a / "round1_nim_judge.jsonl", rows)
    assert "never mix models or prompts within a kappa" in _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_empty_round_file_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    (run_b / "round1_nim_judge.jsonl").write_text("", encoding="utf-8")
    _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_different_prompt_version_between_runs_exits_2(mod: ModuleType, tmp_path: Path,
                                                        capsys: pytest.CaptureFixture[str]) -> None:
    _labels(tmp_path)
    run_a = _make_run(tmp_path, "run_a", "model-a", list(zip(IDS, VA, strict=True)), pv="v1")
    run_b = _make_run(tmp_path, "run_b", "model-b", list(zip(IDS, VB, strict=True)), pv="v2")
    assert "never mix models or prompts within a kappa" in _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_same_model_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _labels(tmp_path)
    run_a = _make_run(tmp_path, "run_a", "same-model", list(zip(IDS, VA, strict=True)))
    run_b = _make_run(tmp_path, "run_b", "same-model", list(zip(IDS, VB, strict=True)))
    assert "not a different judge" in _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_duplicate_run_id_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    run_b.joinpath("round1_nim_judge.jsonl").open("a", encoding="utf-8").write(
        json.dumps(_row(HEAD[0], 1, "nim_judge", "model-b", "v1", "A", "DIRECT")) + "\n")
    _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_label_outside_labels_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    rows = [json.loads(line) for line in (run_a / "round1_nim_judge.jsonl").read_text(encoding="utf-8").splitlines()]
    rows[0].update(verdict="n/a", verdict_system="bogus")
    _write(run_a / "round1_nim_judge.jsonl", rows)
    _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_duplicate_human_id_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    _write(tmp_path / "labels.jsonl", [{"id": HEAD[0], "verdict_system": "TIE"}] * 2)
    _exit2(mod, tmp_path, run_a, run_b, capsys)


def test_differing_id_sets_report_counts_and_ignore_unlabelled(mod: ModuleType, tmp_path: Path) -> None:
    _labels(tmp_path)
    ids_a = IDS[:10] + ["diag_zh_0090", "diag_zh_0091"]
    ids_b = IDS[:10] + ["diag_zh_0091", "diag_zh_0092", "diag_zh_0093"]
    run_a = _make_run(tmp_path, "run_a", "model-a", [(i, VA[k % 12]) for k, i in enumerate(ids_a)])
    run_b = _make_run(tmp_path, "run_b", "model-b", [(i, VB[k % 12]) for k, i in enumerate(ids_b)])
    report = _report(mod, tmp_path, run_a, run_b)
    assert report["ids_only_in_a"] == 1 and report["ids_only_in_b"] == 2  # ints, counts only
    assert report["strata"]["flores_devtest"]["n_items"] == 8
    # diag_zh_0091 is judged by both but absent from the human labels: not counted
    assert report["strata"]["diagnostics"]["n_items"] == 2
    assert report["strata"]["diagnostics"]["human_vs_a"]["n"] == 2


def test_metadata_manifest_filtering_and_note(mod: ModuleType, tmp_path: Path) -> None:
    run_a, run_b = _std(tmp_path)
    (run_a / "run_manifest.json").write_text(json.dumps(
        {"run_id": "ra", "mode": "full", "status": "complete", "extra_key": SECRET}), encoding="utf-8")
    report = _report(mod, tmp_path, run_a, run_b)  # run_b has no manifest
    assert report["exploratory"] is True and report["round"] == 1
    for phrase in ("post-deadline", "exploratory", "pre-registered council statistic", "round-1", "Turkish-only"):
        assert phrase in report["construct_note"]
    assert report["judge_a"] == {"judge": "nim_judge", "model": "model-a", "prompt_version": "v1",
                                 "run": {"run_id": "ra", "mode": "full", "status": "complete"}}
    assert report["judge_b"] == {"judge": "nim_judge", "model": "model-b", "prompt_version": "v1", "run": {}}


@pytest.mark.parametrize("raw", ["{not json", "[1, 2]"])
def test_unreadable_manifest_warns_and_continues(mod: ModuleType, tmp_path: Path,
                                                 capsys: pytest.CaptureFixture[str], raw: str) -> None:
    run_a, run_b = _std(tmp_path)
    (run_b / "run_manifest.json").write_text(raw, encoding="utf-8")
    report = _report(mod, tmp_path, run_a, run_b)
    assert report["judge_b"]["run"] == {}
    assert "WARNING" in capsys.readouterr().err


def test_no_ids_or_text_and_atomic_write(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    _report(mod, tmp_path, run_a, run_b)
    text = (tmp_path / "out" / "out.json").read_text(encoding="utf-8") + capsys.readouterr().out
    for needle in [*HEAD, *DIAG, SECRET, "rationale"]:
        assert needle not in text
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["out.json"]  # no leftover temp file


def test_stdout_is_one_line_per_stratum(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_a, run_b = _std(tmp_path)
    report = _report(mod, tmp_path, run_a, run_b)
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2
    for line, name in zip(lines, ("flores_devtest", "diagnostics"), strict=True):
        stratum = report["strata"][name]
        assert name in line and f"n={stratum['n_items']}" in line
        for pair in ("human_vs_a", "human_vs_b", "a_vs_b"):
            assert str(stratum[pair]["kappa"]) in line


def test_outside_runner_judge_labels_follow_verdict_first(mod: ModuleType, tmp_path: Path) -> None:
    _labels(tmp_path)
    run_a = _make_run(tmp_path, "run_a", "model-a", list(zip(IDS, VA, strict=True)))
    # (verdict, stored verdict_system, label the verdict rule gives)
    cases = [("a", "PIVOT", "DIRECT"), ("b", "direct", "PIVOT"), ("tie", "DIRECT", "TIE"),
             ("Review", "pivot", "REVIEW"), ("n/a", "pivot", "PIVOT"), (None, "tie", "TIE"),
             ("A", "DIRECT", "DIRECT"), ("B", "PIVOT", "PIVOT"), ("a", "PIVOT", "DIRECT"),
             ("b", "direct", "PIVOT"), ("none", "review", "REVIEW"), ("A", "TIE", "DIRECT")]
    run_b = tmp_path / "claude_run"
    run_b.mkdir()
    _write(run_b / "round1_claude_judge.jsonl",
           [_row(i, 1, "claude_judge", "claude-test-model", "v1", v, vs) for i, (v, vs, _) in zip(IDS, cases, strict=True)])
    (run_b / "run_manifest.json").write_text(json.dumps({"run_id": "claude-1"}), encoding="utf-8")
    report = _report(mod, tmp_path, run_a, run_b, "--judge-b", "claude_judge")
    b = [c[2] for c in cases]
    _check_strata(report, HUMAN, _sys(VA), b)
    assert report["judge_b"] == {"judge": "claude_judge", "model": "claude-test-model", "prompt_version": "v1",
                                 "run": {"run_id": "claude-1"}}


def test_round_two_uses_round_two_mapping(mod: ModuleType, tmp_path: Path) -> None:
    run_a, run_b = _std(tmp_path, rnd=2)
    report = _report(mod, tmp_path, run_a, run_b, "--round", "2")
    # a wrong implementation that remaps with round 1's mapping gives different labels here
    assert _expected(HUMAN[:8], _sys(VA[:8], ROUND2)) != _expected(HUMAN[:8], _sys(VA[:8], ROUND1))
    _check_strata(report, HUMAN, _sys(VA, ROUND2), _sys(VB, ROUND2))
    assert report["round"] == 2 and "round-2" in report["construct_note"]


def test_runs_as_script_from_another_folder(tmp_path: Path) -> None:
    run_a, run_b = _std(tmp_path)
    script = Path(__file__).resolve().parent.parent / "scripts" / "06c_inter_judge_kappa.py"
    out = tmp_path / "script_out.json"
    done = subprocess.run(
        [sys.executable, str(script), "--run-a", str(run_a), "--run-b", str(run_b),
         "--labels", str(tmp_path / "labels.jsonl"), "--output", str(out)],
        cwd=tmp_path, env=dict(os.environ), capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr[-300:]
    assert out.is_file()
