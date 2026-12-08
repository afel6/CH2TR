"""Offline unit tests for data diagnostics, stratification, and SHA-256 leakage audit."""

from __future__ import annotations

from pathlib import Path

from ch2tr.data.diagnostics import load_diagnostics
from ch2tr.data.flores import split_id_rows, stratify_devtest
from ch2tr.data.leakage import compute_leakage_audit
from ch2tr.utils.hashing import sha256_text

ROOT = Path(__file__).resolve().parent.parent


def test_primary_diagnostics_counts_and_seeds() -> None:
    diags = load_diagnostics(ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl")
    assert len(diags) == 50
    seeds = [d for d in diags if d["authorship"] == "seed-from-research-report"]
    drafted = [d for d in diags if d["authorship"] == "drafted-by-agent-pattern, unchecked"]
    assert len(seeds) == 10
    assert len(drafted) == 40
    # Verify seed 1 and seed 10 verbatim
    assert seeds[0]["source_zh"] == "博物馆把这幅画借给了市政府。"
    assert seeds[0]["reference_tr"] == "Müze bu tabloyu belediyeye ödünç verdi."
    assert seeds[-1]["category"] == "formality_long_sentence"
    cats = [d["category"] for d in diags]
    assert cats.count("gender_loss") == 5  # zh marks gender (她/他); Turkish o loses it
    assert "gender_neutral" not in cats


def test_reverse_diagnostics_counts() -> None:
    rev = load_diagnostics(ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl")
    assert len(rev) == 10
    cats = [r["category"] for r in rev]
    assert cats.count("gender_reverse") == 4
    assert cats.count("kinship_reverse") == 3
    assert cats.count("politeness_reverse") == 3


def test_stratify_devtest_returns_exact_count() -> None:
    synthetic = [
        {
            "id": f"flores_devtest_{i:04d}",
            "flores_id": i,
            "domain": "wikinews" if i % 2 == 0 else "wikivoyage",
            "length_bucket": ["short", "medium", "long"][i % 3],
        }
        for i in range(1012)
    ]
    sample = stratify_devtest(synthetic, sample_n=250, seed=42)
    assert len(sample) == 250
    assert len({r["id"] for r in sample}) == 250


def test_split_id_rows_hold_ids_and_hashes_only() -> None:
    recs = [
        {"id": "flores_devtest_0001", "split": "devtest", "source_zh": "源句。", "reference_tr": "Kaynak.", "domain": "x"},
        {"id": "diag_01", "split": "diagnostic", "source_zh": "博物馆。", "reference_tr": "Müze."},
    ]
    rows = split_id_rows(recs)
    assert [r["split"] for r in rows] == ["devtest", "diagnostic"]
    for row, rec in zip(rows, recs):
        assert set(row) == {"id", "split", "sha256_src", "sha256_ref"}
        assert row["sha256_src"] == sha256_text(rec["source_zh"])
        assert row["sha256_ref"] == sha256_text(rec["reference_tr"])


def test_leakage_audit_zero_and_nonzero() -> None:
    clean = compute_leakage_audit(
        train_texts=["今天天气很好，我们去公园散步。"],
        eval_sets={"devtest": ["博物馆把这幅画借给了市政府。"]},
    )
    assert clean["overlaps_found"] == 0
    assert clean["certificate"] == "ZERO_OVERLAP_VERIFIED"

    dirty = compute_leakage_audit(
        train_texts=["博物馆把这幅画借给了市政府。"],
        eval_sets={"devtest": ["博物馆把这幅画借给了市政府。"]},
    )
    assert dirty["exact_overlaps_found"] == 1
    assert dirty["overlaps_found"] >= 1
    assert dirty["certificate"] == "LEAKAGE_DETECTED"
