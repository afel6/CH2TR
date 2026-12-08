"""Offline unit tests for 3-judge council, 10-item dry-run, swap remapping, and Kappa."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("sklearn")
pytest.importorskip("statsmodels")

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
        round3_by_judge={"mock_1": r3},
        human_labels=human,
    )
    assert validate_kappa_report(report) == []
    assert report["swap_remapped_cohens_kappa"] == 1.0
    assert report["pct_consistent"] == 100.0
    assert report["pct_swapped_flip_disagreements"] == 0.0
    assert report["human_vs_llm_kappa"]["n_items"] == 10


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
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr} stdout={proc.stdout}"
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert validate_kappa_report(report) == []
    # 11 of 12 (item x judge) pairs consistent, 1 swapped-flip disagreement (s4 on j1)
    assert report["pct_consistent"] == pytest.approx(91.67, abs=0.05)
    assert report["pct_swapped_flip_disagreements"] == pytest.approx(8.33, abs=0.05)
    assert report["human_vs_llm_kappa"]["n_items"] == 6
