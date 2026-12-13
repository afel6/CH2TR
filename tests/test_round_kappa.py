"""06b_round_kappa.py: per-round judge kappa from complete round files only; ids-free, text-free output."""

from __future__ import annotations

import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from judge_stubs import load_script

from ch2tr.judging.council import remap_verdict_to_system, round_mapping
from ch2tr.judging.kappa import cohen_kappa

SECRET = "SECRET-RATIONALE-测试"
HEAD = [f"flores_devtest_{i:04d}" for i in range(1, 9)]
DIAG = [f"diag_zh_{i:04d}" for i in range(1, 5)]
VERDICTS = ["A", "B", "TIE", "A", "B", "REVIEW", "A", "B", "A", "TIE", "B", "A"]
HUMAN = ["DIRECT", "PIVOT", "TIE", "PIVOT", "PIVOT", "REVIEW", "DIRECT", "DIRECT", "DIRECT", "TIE", "PIVOT", "PIVOT"]


@pytest.fixture
def mod() -> ModuleType:
    return load_script("06b_round_kappa.py")


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def _run(tmp_path: Path, rounds: tuple[int, ...]) -> Path:
    run_dir = tmp_path / "run_x"
    run_dir.mkdir()
    for rnd in rounds:
        _write(run_dir / f"round{rnd}_nim_judge.jsonl", [
            {"id": i, "round": rnd, "verdict": v, "verdict_system": remap_verdict_to_system(v, round_mapping(rnd)),
             "rationale": SECRET} for i, v in zip(HEAD + DIAG, VERDICTS, strict=True)])
    _write(run_dir / "partial_round3_nim_judge.jsonl", [{"id": "flores_devtest_9999", "verdict": "A"}])
    (run_dir / "run_manifest.json").write_text(json.dumps({"run_id": "run_x", "judge_batch_size": 10,
                                                           "judges": [{"name": "nim_judge", "model": "m"}]}))
    _write(tmp_path / "labels.jsonl", [{"id": i, "verdict_system": h.lower(), "notes": SECRET}
                                       for i, h in zip(HEAD + DIAG, HUMAN, strict=True)])
    return run_dir


def _main(mod: ModuleType, tmp_path: Path, run_dir: Path) -> dict[str, Any]:
    out = tmp_path / "out.json"
    assert mod.main(["--judgments-dir", str(run_dir), "--labels", str(tmp_path / "labels.jsonl"),
                     "--output", str(out)]) == 0
    return json.loads(out.read_text(encoding="utf-8"))


def test_round_one_only_matches_cohen_kappa(mod: ModuleType, tmp_path: Path) -> None:
    report = _main(mod, tmp_path, _run(tmp_path, (1,)))
    assert report["rounds_complete"] == [1] and report["rounds_missing"] == [2, 3]
    judge = [remap_verdict_to_system(v, round_mapping(1)) for v in VERDICTS[:8]]
    expected = cohen_kappa(HUMAN[:8], judge)
    got = report["strata"]["flores_devtest"]["human_vs_judge"]["round1"]
    assert (got["n"], got["kappa"], got["ci95"], got["po"]) == (8, expected["kappa"], expected["ci95"], expected["po"])
    assert report["strata"]["flores_devtest"]["round_vs_round"] == {}
    assert report["run"] == {"run_id": "run_x", "judge_batch_size": 10} and report["model"] == "m"


def test_all_rounds_give_every_round_pair(mod: ModuleType, tmp_path: Path) -> None:
    report = _main(mod, tmp_path, _run(tmp_path, (1, 2, 3)))
    pairs = report["strata"]["flores_devtest"]["round_vs_round"]
    assert sorted(pairs) == ["round1_vs_round2", "round1_vs_round3", "round2_vs_round3"]
    assert pairs["round1_vs_round3"]["kappa"] == 1.0  # same letters, same A/B order
    # round 2 is swapped: the same letters mean the other system, so it is compared on verdict_system
    assert pairs["round1_vs_round2"]["po"] < 1.0


def test_missing_round_one_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_dir = _run(tmp_path, (2,))
    with pytest.raises(SystemExit) as exc:
        mod.main(["--judgments-dir", str(run_dir), "--labels", str(tmp_path / "labels.jsonl"),
                  "--output", str(tmp_path / "out.json")])
    assert exc.value.code == 2
    assert len(capsys.readouterr().err.strip().splitlines()) == 1
    assert not (tmp_path / "out.json").exists()


def test_output_holds_no_ids_or_text_and_flags_diagnostics(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = _main(mod, tmp_path, _run(tmp_path, (1, 2)))
    text = (tmp_path / "out.json").read_text(encoding="utf-8") + capsys.readouterr().out
    for needle in [*HEAD, *DIAG, SECRET, "flores_devtest_9999", "rationale"]:
        assert needle not in text
    assert report["strata"]["diagnostics"]["reported"] is False
    assert report["strata"]["flores_devtest"]["reported"] is True
    assert report["strata"]["diagnostics"]["n_items"] == 4


def test_duplicate_human_label_id_exits_2(mod: ModuleType, tmp_path: Path) -> None:
    run_dir = _run(tmp_path, (1,))
    _write(tmp_path / "labels.jsonl", [{"id": HEAD[0], "verdict_system": "TIE"}] * 2)
    with pytest.raises(SystemExit) as exc:
        mod.main(["--judgments-dir", str(run_dir), "--labels", str(tmp_path / "labels.jsonl"),
                  "--output", str(tmp_path / "out.json")])
    assert exc.value.code == 2
