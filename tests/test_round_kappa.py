"""06b_round_kappa.py: per-round judge kappa from complete or fully covered partial round files, gated on locked
human labels; ids-free, text-free output."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from judge_stubs import load_script

from ch2tr.judging.council import remap_verdict_to_system, round_mapping
from ch2tr.judging.kappa import cohen_kappa

SECRET = "SECRET-RATIONALE-测试"
N_HEAD = 40
HEAD = [f"flores_devtest_{i:04d}" for i in range(1, N_HEAD + 1)]
DIAG = [f"diag_zh_{i:04d}" for i in range(1, 13)]
IDS = HEAD + DIAG
_VERDICT_CYCLE = ["A", "B", "TIE", "A", "B", "REVIEW", "A", "B", "A", "TIE", "B", "A"]
_HUMAN_CYCLE = ["DIRECT", "PIVOT", "TIE", "PIVOT", "PIVOT", "REVIEW", "DIRECT", "DIRECT", "DIRECT", "TIE", "PIVOT",
                "PIVOT"]
VERDICTS = [_VERDICT_CYCLE[i % 12] for i in range(len(IDS))]
HUMAN = [_HUMAN_CYCLE[i % 12] for i in range(len(IDS))]
VERDICT_OF = dict(zip(IDS, VERDICTS, strict=True))


@pytest.fixture
def mod() -> ModuleType:
    return load_script("06b_round_kappa.py")


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _judge_row(item_id: str, rnd: int) -> dict[str, Any]:
    v = VERDICT_OF.get(item_id, "A")
    return {"id": item_id, "round": rnd, "verdict": v,
            "verdict_system": remap_verdict_to_system(v, round_mapping(rnd)), "rationale": SECRET}


def _label_rows() -> list[dict[str, str]]:
    return [{"id": i, "annotator": "ann_a", "scope": "monolingual_tr", "verdict_system": h, "notes": SECRET}
            for i, h in zip(IDS, HUMAN, strict=True)]


def _install_labels(tmp_path: Path, rows: list[dict[str, Any]], *, run_dir: Path | None = None,
                    lock: bool = True, manifest_sha: bool = True) -> None:
    """Write the labels file, its lock and (optionally) the manifest's recorded hash, all matching the new file."""
    labels = tmp_path / "labels.jsonl"
    _write(labels, rows)
    if lock:
        (tmp_path / "labels.sha256").write_text(_sha(labels) + "\n", encoding="utf-8")
    if manifest_sha and run_dir is not None:
        path = run_dir / "run_manifest.json"
        path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")),
                                    "human_labels_sha256": _sha(labels)}), encoding="utf-8")


def _run(tmp_path: Path, rounds: tuple[int, ...] = (1,), *, partial: dict[int, list[str]] | None = None,
         manifest: dict[str, Any] | None = None) -> Path:
    """A run folder: complete files for `rounds`, partial files holding the given ids per round, a manifest
    (`manifest` entries override; a None value drops the key) and locked labels for every item."""
    run_dir = tmp_path / "run_x"
    run_dir.mkdir()
    for rnd in rounds:
        _write(run_dir / f"round{rnd}_nim_judge.jsonl", [_judge_row(i, rnd) for i in IDS])
    for rnd, ids in (partial or {}).items():
        _write(run_dir / f"partial_round{rnd}_nim_judge.jsonl", [_judge_row(i, rnd) for i in ids])
    full = {"run_id": "run_x", "judge_batch_size": 10, "judges": [{"name": "nim_judge", "model": "m"}],
            "expected_item_ids": list(IDS),
            "expected_counts": {"nim_judge": {f"round{r}": len(IDS) for r in (1, 2, 3)}}}
    full.update(manifest or {})
    (run_dir / "run_manifest.json").write_text(
        json.dumps({k: v for k, v in full.items() if v is not None}), encoding="utf-8")
    _install_labels(tmp_path, _label_rows(), run_dir=run_dir, manifest_sha=not (manifest and "human_labels_sha256" in manifest))
    return run_dir


def _argv(tmp_path: Path, run_dir: Path) -> list[str]:
    return ["--judgments-dir", str(run_dir), "--labels", str(tmp_path / "labels.jsonl"),
            "--labels-lock", str(tmp_path / "labels.sha256"), "--output", str(tmp_path / "out.json")]


def _main(mod: ModuleType, tmp_path: Path, run_dir: Path) -> dict[str, Any]:
    assert mod.main(_argv(tmp_path, run_dir)) == 0
    return json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))


def _refuse(mod: ModuleType, tmp_path: Path, run_dir: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """Run expecting a refusal: exit 2, exactly one stderr line, no output file. Returns that line."""
    with pytest.raises(SystemExit) as exc:
        mod.main(_argv(tmp_path, run_dir))
    assert exc.value.code == 2
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1
    assert not (tmp_path / "out.json").exists()
    return lines[0]


def _judge_labels(rnd: int, ids: list[str]) -> list[str]:
    return [remap_verdict_to_system(VERDICT_OF[i], round_mapping(rnd)) for i in ids]


def test_round_one_only_matches_cohen_kappa(mod: ModuleType, tmp_path: Path) -> None:
    report = _main(mod, tmp_path, _run(tmp_path, (1,)))
    assert report["rounds_complete"] == [1] and report["rounds_missing"] == [2, 3]
    expected = cohen_kappa(HUMAN[:N_HEAD], _judge_labels(1, HEAD))
    got = report["strata"]["flores_devtest"]["human_vs_judge"]["round1"]
    assert (got["n"], got["kappa"], got["ci95"], got["po"]) == (N_HEAD, expected["kappa"], expected["ci95"],
                                                                expected["po"])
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
    _refuse(mod, tmp_path, _run(tmp_path, (2,)), capsys)


def test_output_holds_no_ids_or_text_and_flags_diagnostics(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = _main(mod, tmp_path, _run(tmp_path, (1,), partial={2: IDS}))
    text = (tmp_path / "out.json").read_text(encoding="utf-8") + capsys.readouterr().out
    for needle in [*IDS, SECRET, "flores_devtest_9999", "rationale", "ann_a"]:
        assert needle not in text
    assert "inputs" in report
    assert report["strata"]["diagnostics"]["reported"] is False
    assert report["strata"]["flores_devtest"]["reported"] is True
    assert report["strata"]["diagnostics"]["n_items"] == len(DIAG)


def test_duplicate_human_label_id_exits_2(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_dir = _run(tmp_path, (1,))
    rows = _label_rows()
    _install_labels(tmp_path, [*rows[:-1], rows[0]], run_dir=run_dir)
    _refuse(mod, tmp_path, run_dir, capsys)


# partial round files

def test_fully_covering_partial_round_is_used(mod: ModuleType, tmp_path: Path) -> None:
    run_dir = _run(tmp_path, (1,), partial={2: IDS})
    report = _main(mod, tmp_path, run_dir)
    assert report["rounds_complete"] == [1, 2]
    assert report["inputs"]["round_files"]["round2"] == {
        "file": "partial_round2_nim_judge.jsonl", "sha256": _sha(run_dir / "partial_round2_nim_judge.jsonl"),
        "partial": True}
    expected = cohen_kappa(HUMAN[:N_HEAD], _judge_labels(2, HEAD))
    got = report["strata"]["flores_devtest"]["human_vs_judge"]["round2"]
    assert (got["n"], got["kappa"], got["po"]) == (N_HEAD, expected["kappa"], expected["po"])


def test_partial_missing_an_expected_id_is_refused(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _refuse(mod, tmp_path, _run(tmp_path, (1,), partial={2: IDS[:-1]}), capsys)


def test_partial_with_unexpected_id_is_refused(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _refuse(mod, tmp_path, _run(tmp_path, (1,), partial={2: [*IDS[:-1], "flores_devtest_9999"]}), capsys)


def test_partial_with_repeated_id_is_refused(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _refuse(mod, tmp_path, _run(tmp_path, (1,), partial={2: [*IDS[:-1], IDS[0]]}), capsys)


@pytest.mark.parametrize("manifest", [
    {"expected_counts": None},
    {"expected_counts": ["nim_judge"]},
    {"expected_counts": {"nim_judge": {}}},
    {"expected_item_ids": None},
    {"expected_item_ids": "all"},
])
def test_partial_without_usable_expectations_is_refused(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], manifest: dict[str, Any]
) -> None:
    _refuse(mod, tmp_path, _run(tmp_path, (1,), partial={2: IDS}, manifest=manifest), capsys)


def test_complete_file_wins_over_partial(mod: ModuleType, tmp_path: Path) -> None:
    report = _main(mod, tmp_path, _run(tmp_path, (1, 2), partial={2: IDS[:1]}))
    assert report["rounds_complete"] == [1, 2]
    assert report["inputs"]["round_files"]["round2"]["partial"] is False
    assert report["inputs"]["round_files"]["round2"]["file"] == "round2_nim_judge.jsonl"


def test_round_file_that_is_a_directory_is_refused_not_missing(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_dir = _run(tmp_path, (1,), partial={2: IDS})
    (run_dir / "round2_nim_judge.jsonl").mkdir()
    _refuse(mod, tmp_path, run_dir, capsys)


# round-row consistency

@pytest.mark.parametrize("change", [
    {"verdict_system": "PIVOT"},  # round 1 maps verdict A to DIRECT
    {"mapping": {"A": "PIVOT", "B": "DIRECT"}},  # not round 1's mapping
])
def test_round_row_that_contradicts_its_round_is_refused(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], change: dict[str, Any]
) -> None:
    run_dir = _run(tmp_path, (1,))
    path = run_dir / "round1_nim_judge.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["verdict"] == "A"
    rows[0].update(change)
    _write(path, rows)
    _refuse(mod, tmp_path, run_dir, capsys)


def test_judge_label_helper_keeps_verdict_first_rule(mod: ModuleType) -> None:
    row = {"verdict": "a", "verdict_system": "PIVOT"}
    assert mod._judge_label(1)(row) == remap_verdict_to_system("A", round_mapping(1))


# human labels integrity

def test_manifest_labels_hash_mismatch_is_refused(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_dir = _run(tmp_path, (1,), manifest={"human_labels_sha256": "0" * 64})
    assert "Human-vs-judge comparison refused" in _refuse(mod, tmp_path, run_dir, capsys)


def test_lock_with_other_hash_is_refused(mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_dir = _run(tmp_path, (1,))
    (tmp_path / "labels.sha256").write_text("f" * 64 + "\n", encoding="utf-8")
    assert "Human-vs-judge comparison refused" in _refuse(mod, tmp_path, run_dir, capsys)


def test_label_row_breaking_the_contract_is_refused_even_with_matching_hashes(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_dir = _run(tmp_path, (1,))
    rows = _label_rows()
    del rows[3]["annotator"]
    _install_labels(tmp_path, rows, run_dir=run_dir)
    assert "Human-vs-judge comparison refused" in _refuse(mod, tmp_path, run_dir, capsys)


def _drop_labels(tmp_path: Path, run_dir: Path) -> None:
    (tmp_path / "labels.jsonl").unlink()


def _drop_lock(tmp_path: Path, run_dir: Path) -> None:
    (tmp_path / "labels.sha256").unlink()


def _labels_become_dir(tmp_path: Path, run_dir: Path) -> None:
    (tmp_path / "labels.jsonl").unlink()
    (tmp_path / "labels.jsonl").mkdir()


def _drop_manifest(tmp_path: Path, run_dir: Path) -> None:
    (run_dir / "run_manifest.json").unlink()


def _manifest_not_json(tmp_path: Path, run_dir: Path) -> None:
    (run_dir / "run_manifest.json").write_text("{not json", encoding="utf-8")


def _manifest_not_object(tmp_path: Path, run_dir: Path) -> None:
    (run_dir / "run_manifest.json").write_text("[1, 2]", encoding="utf-8")


@pytest.mark.parametrize("break_it", [_drop_labels, _drop_lock, _labels_become_dir, _drop_manifest,
                                      _manifest_not_json, _manifest_not_object])
def test_missing_or_unreadable_inputs_are_refused_in_one_line(
    mod: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], break_it: Callable[[Path, Path], None]
) -> None:
    run_dir = _run(tmp_path, (1,))
    break_it(tmp_path, run_dir)
    _refuse(mod, tmp_path, run_dir, capsys)


# report provenance

def test_report_records_hashes_of_the_bytes_read(mod: ModuleType, tmp_path: Path) -> None:
    run_dir = _run(tmp_path, (1, 2))
    inputs = _main(mod, tmp_path, run_dir)["inputs"]
    assert inputs["labels_sha256"] == _sha(tmp_path / "labels.jsonl")
    assert inputs["labels_lock_sha256"] == _sha(tmp_path / "labels.sha256")
    assert inputs["run_manifest_sha256"] == _sha(run_dir / "run_manifest.json")
    assert inputs["round_files"] == {
        f"round{r}": {"file": f"round{r}_nim_judge.jsonl", "sha256": _sha(run_dir / f"round{r}_nim_judge.jsonl"),
                      "partial": False} for r in (1, 2)}
