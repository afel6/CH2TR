"""Offline unit tests for 3-judge council, 10-item dry-run, swap remapping, and Kappa."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("sklearn")
pytest.importorskip("statsmodels")

from judge_stubs import COUNCIL_KEYS, load_script

from ch2tr.judging.council import (
    MockJudgeClient,
    aggregate_council_round,
    aggregate_round1_round2,
    remap_verdict_to_system,
    run_judge_rounds,
)
from ch2tr.judging.kappa import compute_kappa_report
from ch2tr.schemas.validators import validate_kappa_report
from ch2tr.utils.hashing import read_jsonl


def test_swap_remapping_and_escalation() -> None:
    assert remap_verdict_to_system("A", {"A": "DIRECT", "B": "PIVOT"}) == "DIRECT"
    assert remap_verdict_to_system("B", {"A": "PIVOT", "B": "DIRECT"}) == "DIRECT"
    assert remap_verdict_to_system("TIE", {"A": "PIVOT", "B": "DIRECT"}) == "TIE"
    assert remap_verdict_to_system("REVIEW", {"A": "DIRECT", "B": "PIVOT"}) == "REVIEW"

    # 2-of-3 majority
    assert aggregate_council_round(["DIRECT", "DIRECT", "PIVOT"]) == "DIRECT"
    # 3-way split -> REVIEW
    assert aggregate_council_round(["DIRECT", "PIVOT", "TIE"]) == "REVIEW"
    # 2+ REVIEW -> REVIEW
    assert aggregate_council_round(["REVIEW", "REVIEW", "DIRECT"]) == "REVIEW"
    # Round 1 <-> Round 2 flip -> REVIEW
    assert aggregate_round1_round2("DIRECT", "PIVOT") == "REVIEW"
    assert aggregate_round1_round2("DIRECT", "DIRECT") == "DIRECT"
    assert aggregate_round1_round2("DIRECT", "REVIEW") == "REVIEW"
    assert aggregate_round1_round2("REVIEW", "PIVOT") == "REVIEW"
    assert aggregate_round1_round2("TIE", "DIRECT") == "REVIEW"
    assert aggregate_round1_round2("TIE", "TIE") == "TIE"


def test_ten_item_dry_run_and_kappa(tmp_path: Path) -> None:
    items = [
        {
            "id": f"item_{i:02d}",
            "source_zh": "博物馆把这幅画借给了市政府。",
            "reference_tr": "Müze bu tabloyu belediyeye ödünç verdi.",
            "direct_tr": "Müze tabloyu belediyeye ödünç verdi.",
            "pivot_tr": "Belediye tabloyu müzeye verdi.",
        }
        for i in range(10)
    ]
    res = run_judge_rounds(items=items, judges=[MockJudgeClient("mock_1")], output_dir=tmp_path)
    assert res["total_records"] == 30  # 10 items x 3 rounds x 1 judge

    run_dir = Path(res["run_dir"])
    r1 = read_jsonl(run_dir / "round1_mock_1.jsonl")
    r2 = read_jsonl(run_dir / "round2_mock_1.jsonl")
    r3 = read_jsonl(run_dir / "round3_mock_1.jsonl")
    assert len(r1) == len(r2) == len(r3) == 10

    human = [{"id": f"item_{i:02d}", "verdict_system": "DIRECT"} for i in range(10)]
    report = compute_kappa_report(
        round1_by_judge={"mock_1": r1, "mock_2": r1},
        round2_by_judge={"mock_1": r2, "mock_2": r2},
        round3_by_judge={"mock_1": r3, "mock_2": r3},
        human_labels=human,
    )
    assert validate_kappa_report(report) == []
    # Ten identical items give one label throughout: p_e = 1, so kappa is undefined (None), never a perfect 1.0.
    assert report["swap_remapped_cohens_kappa"] is None
    assert report["swap_kappa_detail"]["status"].startswith("undefined")
    assert report["swap_band"] == "undefined"
    assert report["pct_consistent"] == 100.0
    assert report["pct_swapped_flip_disagreements"] == 0.0
    assert report["human_vs_llm_kappa"]["n_items"] == 10


def _rows(rnd: int, verdicts: dict[str, str]) -> list[dict]:
    mapping = {"A": "PIVOT", "B": "DIRECT"} if rnd == 2 else {"A": "DIRECT", "B": "PIVOT"}
    return [{"id": i, "round": rnd, "mapping": mapping, "verdict": v} for i, v in verdicts.items()]


def test_kappa_headline_is_devtest_only_and_diagnostics_separate() -> None:
    dev = {f"flores_devtest_{i:04d}": v for i, v in enumerate(["A", "B", "A", "TIE"])}
    dev_r2 = {k: {"A": "B", "B": "A"}.get(v, v) for k, v in dev.items()}  # perfectly swap-consistent
    diag = {"diag_01": "A", "rev_01": "A"}  # Round 2 also says A -> DIRECT/PIVOT flip
    r1 = {"j1": _rows(1, dev | diag), "j2": _rows(1, dev | diag)}
    r2 = {"j1": _rows(2, dev_r2 | diag), "j2": _rows(2, dev_r2 | diag)}
    report = compute_kappa_report(r1, r2)
    assert report["n_items"] == 4
    assert report["swap_remapped_cohens_kappa"] == 1.0  # diagnostics' flips not pooled in
    assert report["pct_swapped_flip_disagreements"] == 0.0
    diag_report = report["diagnostics_stratum"]
    assert diag_report["n_items"] == 2
    assert diag_report["pct_swapped_flip_disagreements"] == 100.0
    assert compute_kappa_report(
        {"j1": _rows(1, dev)}, {"j1": _rows(2, dev_r2)}
    )["diagnostics_stratum"] is None


def test_human_vs_llm_kappa_has_ci_and_construct_note() -> None:
    dev = {f"flores_devtest_{i:04d}": v for i, v in enumerate(["A", "B", "A", "B", "TIE", "A"])}
    dev_r2 = {k: {"A": "B", "B": "A"}.get(v, v) for k, v in dev.items()}
    human = [{"id": k, "verdict_system": s} for k, s in zip(dev, ["DIRECT", "PIVOT", "DIRECT", "DIRECT", "TIE", "DIRECT"])]
    human.append({"id": "diag_01", "verdict_system": "DIRECT"})  # never pooled into the headline
    rep = compute_kappa_report({"j1": _rows(1, dev)}, {"j1": _rows(2, dev_r2)}, human_labels=human)["human_vs_llm_kappa"]
    assert rep["n_items"] == 6
    assert rep["ci95_low"] < rep["cohens_kappa"] < rep["ci95_high"]
    assert -1.0 <= rep["ci95_low"] and rep["ci95_high"] <= 1.0
    assert "not the same construct" in rep["construct_note"]


def test_kappa_ci_formula() -> None:
    from ch2tr.judging.kappa import kappa_ci95

    # po=0.8, pe=0.5, n=50 -> SE = sqrt(0.16 / (50 * 0.25)) = 0.1131
    low, high = kappa_ci95(0.6, po=0.8, pe=0.5, n=50)
    assert low == pytest.approx(0.6 - 1.96 * 0.11314, abs=1e-3)
    assert high == pytest.approx(0.6 + 1.96 * 0.11314, abs=1e-3)
    assert kappa_ci95(1.0, po=1.0, pe=1.0, n=10) == (None, None)


def test_compute_kappa_cli_offline_synthetic(tmp_path: Path) -> None:
    import json
    import subprocess
    import sys

    from ch2tr.utils.hashing import write_jsonl

    jdir = tmp_path / "judgments"
    jdir.mkdir()
    # 6 synthetic items across 2 judges; Round 1 A=DIRECT/B=PIVOT, Round 2 swapped A=PIVOT/B=DIRECT
    r1_j1 = [
        {"id": f"s{i}", "round": 1, "judge": "j1", "mapping": {"A": "DIRECT", "B": "PIVOT"}, "verdict": v}
        for i, v in enumerate(["A", "A", "B", "TIE", "A", "REVIEW"])
    ]
    r2_j1 = [
        {"id": f"s{i}", "round": 2, "judge": "j1", "mapping": {"A": "PIVOT", "B": "DIRECT"}, "verdict": v}
        for i, v in enumerate(["B", "B", "A", "TIE", "A", "REVIEW"])  # item s4 flips DIRECT -> PIVOT
    ]
    r1_j2 = [
        {"id": f"s{i}", "round": 1, "judge": "j2", "mapping": {"A": "DIRECT", "B": "PIVOT"}, "verdict": v}
        for i, v in enumerate(["A", "B", "B", "TIE", "A", "REVIEW"])
    ]
    r2_j2 = [
        {"id": f"s{i}", "round": 2, "judge": "j2", "mapping": {"A": "PIVOT", "B": "DIRECT"}, "verdict": v}
        for i, v in enumerate(["B", "A", "A", "TIE", "B", "REVIEW"])
    ]
    write_jsonl(jdir / "round1_j1.jsonl", r1_j1)
    write_jsonl(jdir / "round2_j1.jsonl", r2_j1)
    write_jsonl(jdir / "round1_j2.jsonl", r1_j2)
    write_jsonl(jdir / "round2_j2.jsonl", r2_j2)
    write_jsonl(jdir / "council.jsonl", [dict.fromkeys(COUNCIL_KEYS, None) | {"id": f"s{i}"} for i in range(6)])
    # 06 reports only complete runs with a manifest whose output hashes still match (mock: synthetic only)
    from ch2tr.judging.manifest import atomic_write_json, output_hashes

    names = ["round1_j1.jsonl", "round2_j1.jsonl", "round1_j2.jsonl", "round2_j2.jsonl", "council.jsonl"]
    atomic_write_json(jdir / "run_manifest.json", {
        "run_id": "run_test", "status": "complete", "mode": "mock", "direction": "zh-tr",
        "expected_item_ids": [f"s{i}" for i in range(6)],
        "expected_counts": {j: {"round1": 6, "round2": 6} for j in ("j1", "j2")},
        "judges": [{"name": "j1"}, {"name": "j2"}], "output_sha256": output_hashes(jdir, names),
    })
    human_path = tmp_path / "human.jsonl"
    write_jsonl(
        human_path,
        [
            {"id": f"s{i}", "verdict_system": v}
            for i, v in enumerate(["DIRECT", "DIRECT", "PIVOT", "TIE", "REVIEW", "REVIEW"])
        ],
    )
    out_json = tmp_path / "kappa_report.json"

    repo_root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [
            sys.executable,
            str(repo_root / "scripts/06_compute_kappa.py"),
            "--judgments-dir",
            str(jdir),
            "--human-labels",
            str(human_path),
            "--output",
            str(out_json),
            "--no-figures",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr} stdout={proc.stdout}"
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert validate_kappa_report(report) == []
    assert report["synthetic"] is True and "MOCK" in report["banner"]
    # 11 of 12 (item x judge) pairs consistent, 1 swapped-flip disagreement (s4 on j1)
    assert report["pct_consistent"] == pytest.approx(91.67, abs=0.05)
    assert report["pct_swapped_flip_disagreements"] == pytest.approx(8.33, abs=0.05)
    assert report["human_vs_llm_kappa"]["n_items"] == 6
    # council.jsonl sits in the dir but is not a judgment round
    assert set(report["per_judge_swap"]) == {"j1", "j2"}


def test_stopped_run_file_name_is_ignored_by_git_and_by_kappa_loader(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parent.parent
    if shutil.which("git") is None:
        pytest.skip("git not installed")
    name = "outputs/judgments/run_20260101T000000Z/partial_round2_nim_judge.jsonl"
    proc = subprocess.run(["git", "check-ignore", "-q", name], cwd=root, check=False)
    if proc.returncode == 128:
        pytest.skip("not a git checkout")
    assert proc.returncode == 0  # a stopped run's file must never be committed
    from ch2tr.utils.hashing import write_jsonl

    write_jsonl(tmp_path / "partial_round2_nim_judge.jsonl", [{"id": "s0", "round": 2}])
    kappa06 = load_script("06_compute_kappa.py")
    assert kappa06._load_round_files(tmp_path, "round2") == {}  # a partial file is not a finished round
