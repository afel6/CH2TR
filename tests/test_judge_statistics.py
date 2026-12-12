"""Kappa correctness, undefined kappa, rate bases, strata, safe export, calibration and the offline end-to-end flow."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ch2tr.judging.calibration import calibration_summary, construct_statement, label_problems, labels_by_direction
from ch2tr.judging.council import round_mapping
from ch2tr.judging.export import build_safe_export, safe_row, write_review_queue
from ch2tr.judging.kappa import LABELS, cohen_kappa, compute_kappa_report, fleiss_kappa, wilson_ci
from ch2tr.judging.synthetic import make_synthetic_items
from ch2tr.utils.hashing import read_jsonl, sha256_file, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
DIAG_FILES = [ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl", ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"]


def _random_labels(seed: int, n: int) -> list[str]:
    rng = random.Random(seed)
    return [rng.choice(LABELS) for _ in range(n)]


@pytest.mark.parametrize("seed", range(5))
def test_cohen_matches_sklearn(seed: int) -> None:
    sklearn = pytest.importorskip("sklearn.metrics")
    a, b = _random_labels(seed, 60), _random_labels(seed + 100, 60)
    b[:30] = a[:30]
    assert cohen_kappa(a, b)["kappa"] == pytest.approx(sklearn.cohen_kappa_score(a, b, labels=LABELS), abs=1e-4)


@pytest.mark.parametrize("seed", range(5))
def test_fleiss_matches_statsmodels(seed: int) -> None:
    np = pytest.importorskip("numpy")
    inter = pytest.importorskip("statsmodels.stats.inter_rater")
    raters = [_random_labels(seed + k, 40) for k in range(3)]
    raters[1][:20] = raters[0][:20]
    table = np.array([[sum(r[i] == lbl for r in raters) for lbl in LABELS] for i in range(40)])
    got = fleiss_kappa(raters)
    assert got["kappa"] == pytest.approx(inter.fleiss_kappa(table), abs=1e-4)
    assert got["ci95"][0] <= got["kappa"] <= got["ci95"][1]


def test_known_cohen_value() -> None:
    # 2x2 textbook case: po = 0.7, pe = 0.5 -> kappa 0.4
    a = ["DIRECT"] * 5 + ["PIVOT"] * 5
    b = ["DIRECT"] * 4 + ["PIVOT"] + ["DIRECT"] * 2 + ["PIVOT"] * 3
    ck = cohen_kappa(a, b)
    assert (ck["po"], ck["pe"], ck["kappa"]) == (0.7, 0.5, 0.4)


def test_undefined_kappa_is_none_not_one_or_zero() -> None:
    same = ["DIRECT"] * 8
    assert cohen_kappa(same, same)["kappa"] is None
    assert cohen_kappa(same, same)["status"].startswith("undefined")
    assert fleiss_kappa([same, same, same])["kappa"] is None
    assert cohen_kappa([], [])["kappa"] is None
    # two raters each constant on different labels: p_e = 0, so kappa is defined (0.0), not undefined
    assert cohen_kappa(["DIRECT"] * 4, ["PIVOT"] * 4)["kappa"] == 0.0


def test_wilson_interval() -> None:
    low, high = wilson_ci(5, 10)
    assert low == pytest.approx(0.2366, abs=1e-3) and high == pytest.approx(0.7634, abs=1e-3)
    assert wilson_ci(0, 0) is None


def _rows(rnd: int, labels: dict[str, str]) -> list[dict[str, Any]]:
    """System labels -> positional rows with the round's mapping."""
    inv = {v: k for k, v in round_mapping(rnd).items()}
    return [{"id": i, "round": rnd, "mapping": round_mapping(rnd), "verdict": inv.get(s, s)} for i, s in labels.items()]


def _labels(n: int, seed: int, prefix: str = "flores_devtest_") -> dict[str, str]:
    return {f"{prefix}{i:04d}": lbl for i, lbl in enumerate(_random_labels(seed, n))}


def test_report_rates_are_labelled_per_vote_or_per_item() -> None:
    a, b = _labels(30, 1), _labels(30, 2)
    r1 = {"j1": _rows(1, a), "j2": _rows(1, b)}
    r2 = {"j1": _rows(2, a), "j2": _rows(2, b)}
    r3 = {"j1": [r | {"source_ref_conflict": i % 5 == 0} for i, r in enumerate(_rows(3, a))], "j2": _rows(3, a)}
    rep = compute_kappa_report(r1, r2, r3)
    assert rep["per_judge_swap"]["j1"]["pct_consistent"] == 100.0
    assert rep["round3"]["source_ref_conflict_per_vote"]["n"] == 60
    assert rep["round3"]["source_ref_conflict_per_item"]["n"] == 30
    assert rep["council_review_rate_per_item"]["n"] == 30
    assert set(rep["fleiss_by_round"]) == {"round1", "round2", "round3"}
    assert {"j1_vs_j2_round1", "j1_vs_j2_round2", "j1_vs_j2_round3"} <= set(rep["pairwise_kappa"])
    assert "per_vote" in rep["rate_basis_note"]


@pytest.mark.parametrize(
    "corrupt",
    ["duplicate", "mapping", "verdict_system"],
)
def test_inconsistent_rows_are_refused(corrupt: str) -> None:
    a = _labels(6, 3)
    r1 = _rows(1, a)
    if corrupt == "duplicate":
        r1.append(dict(r1[0]))
    elif corrupt == "mapping":
        r1[0]["mapping"] = round_mapping(2)
    else:
        r1[0]["verdict_system"] = "PIVOT" if r1[0]["verdict"] == "A" else "DIRECT"
    with pytest.raises(SystemExit):
        compute_kappa_report({"j1": r1}, {"j1": _rows(2, a)})


def test_supplementary_judge_stays_out_of_the_council() -> None:
    a, b, c = _labels(20, 4), _labels(20, 5), _labels(20, 6)
    r1 = {"j1": _rows(1, a), "j2": _rows(1, b), "jev_judge": _rows(1, c)}
    r2 = {"j1": _rows(2, a), "j2": _rows(2, b), "jev_judge": _rows(2, c)}
    rep = compute_kappa_report(r1, r2, supplementary_judges=["jev_judge"])
    base = compute_kappa_report({k: v for k, v in r1.items() if k != "jev_judge"},
                                {k: v for k, v in r2.items() if k != "jev_judge"})
    assert rep["council_judges"] == ["j1", "j2"] and rep["supplementary_judges"] == ["jev_judge"]
    assert rep["council_final_distribution"] == base["council_final_distribution"]
    assert rep["council_fleiss_kappa"] == base["council_fleiss_kappa"]
    assert "jev_judge" in rep["supplementary"]


def test_human_labels_duplicates_refused_and_coverage_reported() -> None:
    a = _labels(10, 7)
    human = [{"id": i, "verdict_system": s} for i, s in list(a.items())[:8]] + [{"id": "flores_devtest_9999",
                                                                                 "verdict_system": "TIE"}]
    rep = compute_kappa_report({"j": _rows(1, a)}, {"j": _rows(2, a)}, human_labels=human)["human_vs_llm_kappa"]
    assert rep["n_items"] == 8 and rep["n_human_labels_without_judgment"] == 1
    assert rep["n_judged_items_without_human_label"] == 2
    with pytest.raises(SystemExit):
        compute_kappa_report({"j": _rows(1, a)}, {"j": _rows(2, a)}, human_labels=human + human[:1])


# ---- safe export ----

def test_safe_export_drops_free_text_and_bad_shapes() -> None:
    row = {"id": "flores_devtest_0001", "round": 1, "judge": "nim_judge", "verdict": "A", "verdict_system": "DIRECT",
           "rationale": "quotes FLORES+ text", "errors_A": ["copied text"], "conflict_note": "text",
           "error_codes_A": ["omission"], "error_codes_B": ["free text smuggled"], "prompt_sha256": "a" * 64,
           "model": "acme/model-1", "attempts": 2}
    out = safe_row(row)
    assert "rationale" not in out and "errors_A" not in out and "conflict_note" not in out
    assert out["error_codes_A"] == ["omission"] and "error_codes_B" not in out
    payload = build_safe_export({"mode": "live", "run_id": "r", "status": "complete"}, {"round1_nim_judge": [row]}, [])
    text = json.dumps(payload)
    assert "FLORES+ text" not in text and "copied" not in text and payload["synthetic"] is False
    mock = build_safe_export({"mode": "mock"}, {}, [])
    assert mock["synthetic"] is True and "MOCK" in mock["banner"]


def test_review_queue_is_ids_and_codes_only(tmp_path: Path) -> None:
    council = [{"id": "flores_devtest_0001", "direction": "zh-tr", "stratum": "devtest", "final": "REVIEW",
                "r3_council": "DIRECT", "review_reasons": ["round1_split"], "needs_human_review": True,
                "rationale": "secret"},
               {"id": "flores_devtest_0002", "final": "DIRECT", "needs_human_review": False}]
    n = write_review_queue(tmp_path / "q.csv", council, synthetic=False)
    text = (tmp_path / "q.csv").read_text("utf-8")
    assert n == 1 and "flores_devtest_0001" in text and "0002" not in text and "secret" not in text


# ---- calibration ----

def _labels_file(tmp_path: Path, rows: list[dict[str, Any]]) -> tuple[Path, Path]:
    path, lock = tmp_path / "labels.jsonl", tmp_path / "labels.sha256"
    write_jsonl(path, rows)
    lock.write_text(sha256_file(path) + "\n", encoding="utf-8")
    return path, lock


def _label(i: int, **kw: Any) -> dict[str, Any]:
    return {"id": f"flores_devtest_{i:04d}", "annotator": "afel6", "scope": "hop2_en_to_tr_and_monolingual_tr",
            "verdict_system": "DIRECT", "notes": "", **kw}


def test_calibration_accepts_a_locked_complete_set(tmp_path: Path) -> None:
    path, lock = _labels_file(tmp_path, [_label(i) for i in range(100)])
    assert label_problems(path, lock) == []


@pytest.mark.parametrize(
    ("rows", "needle"),
    [
        ([_label(i) for i in range(49)], "need at least 50"),
        ([_label(i) for i in range(101)], "more than the 100"),
        ([_label(i) for i in range(99)] + [_label(0)], "duplicate"),
        ([_label(i) for i in range(99)] + [_label(99, verdict_system="BETTER")], "verdict_system"),
        ([_label(i) for i in range(99)] + [_label(99, judge_hint="x")], "contract"),
        ([_label(i) for i in range(99)] + [_label(99, notes=None)], "wrong type"),
    ],
    ids=["below-minimum", "above-target", "duplicate", "label", "extra-field", "type"],
)
def test_calibration_problems(tmp_path: Path, rows: list[dict[str, Any]], needle: str) -> None:
    path, lock = _labels_file(tmp_path, rows)
    assert any(needle in p for p in label_problems(path, lock))


def test_calibration_lock_and_coverage(tmp_path: Path) -> None:
    path, lock = _labels_file(tmp_path, [_label(i) for i in range(100)])
    with path.open("a", encoding="utf-8") as f:
        f.write("\n")
    assert any("changed after they were locked" in p for p in label_problems(path, lock))
    path, lock = _labels_file(tmp_path, [_label(i) for i in range(100)])
    expected = {f"flores_devtest_{i:04d}" for i in range(1, 101)}
    assert any("not items of this run" in p for p in label_problems(path, lock, expected_ids=expected))
    assert label_problems(path, lock, expected_ids={f"flores_devtest_{i:04d}" for i in range(300)}) == []
    assert label_problems(tmp_path / "missing.jsonl", lock)


def test_calibration_minimum_target_and_actual(tmp_path: Path) -> None:
    """Team rule: >= 50 locked labels before a full run, 100 planned; a partial set passes but says so."""
    path, lock = _labels_file(tmp_path, [_label(i) for i in range(50)])
    assert label_problems(path, lock) == []
    assert label_problems(path, lock, minimum=60) != []
    assert label_problems(path, lock, minimum=101, target=100) == [
        "invalid calibration thresholds: need 1 <= minimum (101) <= target (100)"]
    rows = [_label(i) for i in range(40)] + [_label(100 + i, id=f"diag_{i:02d}", verdict_system="REVIEW")
                                            for i in range(20)]
    s = calibration_summary(rows)
    assert (s["minimum_required"], s["target"], s["completed"], s["meets_minimum"]) == (50, 100, 60, True)
    assert (s["decided"], s["review"], s["coverage_of_target"]) == (40, 20, 0.6)
    assert s["by_stratum"] == {"devtest": 40, "diagnostics": 20}
    assert any("60 of the 100" in x for x in s["limitations"])
    assert any("only 40 labels carry a decision" in x for x in s["limitations"])
    full = calibration_summary([_label(i) for i in range(100)])
    assert full["limitations"] == [] and full["coverage_of_target"] == 1.0


def test_construct_statement_is_honest() -> None:
    rows = [_label(0)]
    assert construct_statement(rows, None)["claim"].startswith("NOT bilingual")
    assert "approved" in construct_statement(rows, "approved by Prof., 2026-12-12")["claim"]
    assert construct_statement([_label(0, scope="bilingual_zh_tr")], None)["bilingual"] is True
    split = labels_by_direction([_label(0), {**_label(1), "id": "rev_01"}])
    assert [r["id"] for r in split["tr-zh"]] == ["rev_01"]


# ---- offline end-to-end: input -> three rounds -> council -> kappa -> safe report ----

@pytest.mark.parametrize("direction", ["zh-tr", "tr-zh"])
def test_offline_mock_benchmark_end_to_end(tmp_path: Path, direction: str) -> None:
    pytest.importorskip("matplotlib")
    items = make_synthetic_items(direction, 20, DIAG_FILES, 5)
    paired = tmp_path / "paired.jsonl"
    write_jsonl(paired, items)
    run = subprocess.run([sys.executable, str(ROOT / "scripts/05_run_judges.py"), "--mock", "--direction", direction,
                          "--input", str(paired), "--output-dir", str(tmp_path / "out"),
                          "--config", str(ROOT / "configs/judges.yaml")],
                         capture_output=True, text=True, check=False, cwd=tmp_path)
    assert run.returncode == 0, run.stderr
    assert "MOCK / SYNTHETIC" in run.stdout
    (run_dir,) = (tmp_path / "out").glob("run_*")
    rep = subprocess.run([sys.executable, str(ROOT / "scripts/06_compute_kappa.py"), "--judgments-dir", str(run_dir),
                          "--human-labels", str(tmp_path / "none.jsonl")], capture_output=True, text=True, check=False)
    assert rep.returncode == 0, rep.stderr
    report = json.loads((run_dir / "kappa_report.MOCK.json").read_text("utf-8"))
    assert report["synthetic"] is True and report["direction"] == direction and report["n_items"] == 20
    assert report["diagnostics_stratum"]["n_items"] == 5
    assert "mock_gemini" not in report["council_judges"] and "mock_gemini" in report["diagnostics_stratum"]["council_judges"]
    export = (run_dir / "safe_export.MOCK.json").read_text("utf-8")
    for it in items:
        for key, val in it.items():
            if key != "id":
                assert val not in export
    assert len(list((run_dir / "figures").glob("*.png"))) >= 10
    council = read_jsonl(run_dir / "council.jsonl")
    assert [r["id"] for r in council] == [i["id"] for i in items] and {r["direction"] for r in council} == {direction}
