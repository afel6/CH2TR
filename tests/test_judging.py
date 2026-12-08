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
