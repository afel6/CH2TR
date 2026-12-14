"""Offline unit tests for sacreBLEU (13a vs zh), chrF++, paired bootstrap, and CSV header."""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

sacrebleu = pytest.importorskip("sacrebleu")

from ch2tr.evaluation.metrics import (
    compute_bleu_chrf,
    compute_meteor,
    paired_bootstrap_ci,
    require_scoring_python,
    write_metrics_csv,
)


def test_sacrebleu_chinese_tokenize_zh_vs_13a() -> None:
    zh_sent = ["博物馆把这幅画借给了市政府。"]
    # Confirm 13a fails on identical Chinese while mandatory zh tokenizer scores 100.0
    bleu_13a = sacrebleu.metrics.BLEU(tokenize="13a").corpus_score(zh_sent, [zh_sent]).score
    assert bleu_13a == pytest.approx(0.0, abs=1e-4)

    res_zh = compute_bleu_chrf(hyps=zh_sent, refs=zh_sent, target_lang="zh")
    assert res_zh["bleu_tokenize"] == "zh"
    assert res_zh["bleu"] == pytest.approx(100.0, abs=1e-2)


def test_turkish_metrics_and_csv_header(tmp_path: Path) -> None:
    refs = [
        "Müze bu tabloyu belediyeye ödünç verdi.",
        "Toplantıdan sonra saygıdeğer bir profesörü ziyaret ettik.",
        "O kalın kitabı ben çoktan bitirdim.",
        "Dün okula gitmedi, üstelik bundan sonra da gitmeyecek.",
        "8 Aralık 2026'da Zhang Wei İstanbul'da bir konuşma yaptı.",
    ]
    res = compute_bleu_chrf(hyps=refs, refs=refs, target_lang="tr")
    assert res["bleu_tokenize"] == "13a"
    assert res["bleu"] > 99.0
    assert res["chrf_pp"] > 99.0

    csv_path = tmp_path / "metrics_summary.csv"
    write_metrics_csv([{"system": "smoke", "bleu": res["bleu"], "chrf_pp": res["chrf_pp"]}], csv_path, res["sacrebleu_version"])
    first_line = csv_path.read_text(encoding="utf-8").splitlines()[0]
    assert first_line.startswith("# python_version=")
    assert f"sacrebleu_version={res['sacrebleu_version']}" in first_line


ROOT = Path(__file__).resolve().parent.parent
needs_py312 = pytest.mark.skipif(sys.version_info[:2] != (3, 12), reason="scoring runs are pinned to Python 3.12")
# Synthetic stand-ins written for this test; not FLORES+ text (their SHA-256 differs from data/splits/devtest_1012.ids.jsonl).
REFS = {
    "flores_devtest_0001": "Müze bu tabloyu belediyeye ödünç verdi.",
    "flores_devtest_0002": "O kalın kitabı ben çoktan bitirdim.",
    "flores_devtest_0003": "Dün okula gitmedi, üstelik bundan sonra da gitmeyecek.",
    "diag_01": "Toplantıdan sonra saygıdeğer bir profesörü ziyaret ettik.",
}


def _eval_args(tmp_path: Path, pivot_ids: list[str] | None = None, pivot_first_word_only: bool = False) -> list[str]:
    """Write refs + direct/pivot predictions; returns the 04_eval_metrics.py arguments (no interpreter)."""
    all_refs = {**REFS, "flores_devtest_0004": "Kitap masada."}
    refs = tmp_path / "refs.jsonl"
    refs.write_text("".join(json.dumps({"id": i, "source_zh": "源。", "reference_tr": t}) + "\n" for i, t in all_refs.items()), "utf-8")
    preds = []
    for sys_name, ids in (("direct", list(REFS)), ("pivot", pivot_ids or list(REFS))):
        p = tmp_path / f"{sys_name}.jsonl"
        hyp = (lambda t: t.split()[0]) if pivot_first_word_only and sys_name == "pivot" else (lambda t: t)
        p.write_text("".join(json.dumps({"id": i, "system": sys_name, "hypothesis": hyp(all_refs[i])}) + "\n" for i in ids), "utf-8")
        preds.append(str(p))
    return ["--references", str(refs), "--predictions", *preds, "--output-csv", str(tmp_path / "m.csv"),
            "--output-bootstrap", str(tmp_path / "bs.json"), "--paired-bs-n", "50"]


def _run_eval(tmp_path: Path, *flags: str) -> tuple[subprocess.CompletedProcess[str], list[dict[str, str]]]:
    cmd = [sys.executable, str(ROOT / "scripts/04_eval_metrics.py"), *_eval_args(tmp_path), *flags]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    out_csv = tmp_path / "m.csv"
    rows = list(csv.DictReader(ln for ln in out_csv.read_text("utf-8").splitlines() if not ln.startswith("#"))) if out_csv.exists() else []
    return proc, rows


def _load_eval_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("eval_metrics_cli", ROOT / "scripts/04_eval_metrics.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scoring_refuses_python_other_than_3_12(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    require_scoring_python((3, 12))
    for bad in ((3, 11), (3, 13), (3, 14)):
        with pytest.raises(SystemExit):
            require_scoring_python(bad)
    mod = _load_eval_script()
    monkeypatch.setattr(sys, "argv", ["04_eval_metrics.py", *_eval_args(tmp_path)])
    monkeypatch.setattr(sys, "version_info", (3, 11, 9, "final", 0))
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2 and not (tmp_path / "m.csv").exists()


@needs_py312
def test_comet_gets_the_same_paired_bootstrap_as_chrf(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mod = _load_eval_script()

    def fake_comet(srcs: list[str], hyps: list[str], refs: list[str] | None, model_id: str, gpus: int = 0) -> dict[str, object]:
        seg = [0.5 + 0.01 * len(h) for h in hyps]
        return {"model_id": model_id, "system_score": sum(seg) / len(seg), "segment_scores": seg}

    monkeypatch.setattr(mod, "compute_comet", fake_comet)
    monkeypatch.setattr(sys, "argv", ["04_eval_metrics.py", *_eval_args(tmp_path), "--with-comet"])
    mod.main()
    bs = json.loads((tmp_path / "bs.json").read_text("utf-8"))
    assert set(bs) == {"direct_vs_pivot_chrf_pp", "direct_vs_pivot_cometkiwi_da", "direct_vs_pivot_comet_da_ood"}
    assert bs["direct_vs_pivot_cometkiwi_da"]["n_resamples"] == 50


@needs_py312
def test_bootstrap_refuses_systems_scored_on_different_items(tmp_path: Path) -> None:
    pivot_ids = ["flores_devtest_0001", "flores_devtest_0002", "flores_devtest_0004", "diag_01"]  # same n, one id differs
    cmd = [sys.executable, str(ROOT / "scripts/04_eval_metrics.py"), *_eval_args(tmp_path, pivot_ids)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 2 and "same devtest items" in proc.stderr and "Traceback" not in proc.stderr


@needs_py312
def test_bootstrap_pairs_items_by_id_not_file_order(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mod = _load_eval_script()
    results = []
    for name, pivot_ids in (("ordered", list(REFS)), ("shuffled", list(reversed(list(REFS))))):
        run_dir = tmp_path / name
        run_dir.mkdir()
        monkeypatch.setattr(sys, "argv", ["04_eval_metrics.py", *_eval_args(run_dir, pivot_ids, pivot_first_word_only=True)])
        mod.main()
        results.append(json.loads((run_dir / "bs.json").read_text("utf-8")))
    assert results[0] == results[1]  # per-item scores differ, so a position-paired bootstrap would change the CI


@needs_py312
def test_eval_refuses_two_files_with_the_same_system_name(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mod = _load_eval_script()
    args = _eval_args(tmp_path)
    preds_at = args.index("--predictions")
    args[preds_at + 2] = args[preds_at + 1]  # direct.jsonl twice
    monkeypatch.setattr(sys, "argv", ["04_eval_metrics.py", *args])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2


def test_meteor_is_exact_match_only() -> None:
    pytest.importorskip("nltk")
    stem_variant = compute_meteor(["the houses"], ["the house"])  # English Porter stemming would match these
    no_match = compute_meteor(["the cats"], ["the house"])
    synonym = compute_meteor(["the big house"], ["the large house"])  # English WordNet would match big/large
    unrelated = compute_meteor(["the cat house"], ["the large house"])
    assert stem_variant["meteor"] == no_match["meteor"]
    assert synonym["meteor"] == unrelated["meteor"]
    assert "exact-match" in synonym["meteor_note"].lower()


@needs_py312
def test_eval_headline_excludes_diagnostics_by_default(tmp_path: Path) -> None:
    proc, rows = _run_eval(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert {(r["system"], r["stratum"], r["n"]) for r in rows} == {("direct", "devtest", "3"), ("pivot", "devtest", "3")}


@needs_py312
def test_eval_scores_diagnostics_as_separate_stratum_on_request(tmp_path: Path) -> None:
    proc, rows = _run_eval(tmp_path, "--score-diagnostics")
    assert proc.returncode == 0, proc.stderr
    strata = {(r["system"], r["stratum"], r["n"]) for r in rows}
    assert ("direct", "diagnostic", "1") in strata and ("direct", "devtest", "3") in strata
    assert len(rows) == 4


def test_paired_bootstrap_ci() -> None:
    a = [60.0, 62.0, 58.0, 65.0, 61.0]
    b = [50.0, 51.0, 49.0, 52.0, 50.0]
    res = paired_bootstrap_ci(a, b, n_resamples=500, seed=42)
    assert res["mean_diff"] > 9.0
    assert res["ci95_low"] > 0.0
    assert res["p_value"] < 0.05


@needs_py312
def test_eval_allows_same_system_with_different_num_beams(tmp_path: Path) -> None:
    refs = tmp_path / "refs.jsonl"
    dev_ids = ["flores_devtest_0001", "flores_devtest_0002", "flores_devtest_0003"]
    refs.write_text("".join(json.dumps({"id": i, "source_zh": "源。", "reference_tr": REFS[i]}) + "\n" for i in dev_ids), "utf-8")

    p_b1 = tmp_path / "nllb_beam1.jsonl"
    p_b4 = tmp_path / "nllb_beam4.jsonl"
    p_b1.write_text("".join(json.dumps({"id": i, "system": "nllb", "num_beams": 1, "hypothesis": REFS[i].split()[0]}) + "\n" for i in dev_ids), "utf-8")
    p_b4.write_text("".join(json.dumps({"id": i, "system": "nllb", "num_beams": 4, "hypothesis": REFS[i]}) + "\n" for i in dev_ids), "utf-8")

    out_csv = tmp_path / "m.csv"
    out_bs = tmp_path / "bs.json"
    cmd = [
        sys.executable,
        str(ROOT / "scripts/04_eval_metrics.py"),
        "--references",
        str(refs),
        "--predictions",
        str(p_b1),
        str(p_b4),
        "--output-csv",
        str(out_csv),
        "--output-bootstrap",
        str(out_bs),
        "--paired-bs-n",
        "50",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 0, proc.stderr

    rows = list(csv.DictReader(ln for ln in out_csv.read_text("utf-8").splitlines() if not ln.startswith("#")))
    assert {(r["system"], r["num_beams"]) for r in rows} == {("nllb", "1"), ("nllb", "4")}

    bs = json.loads(out_bs.read_text("utf-8"))
    assert "nllb[beam=1]_vs_nllb[beam=4]_chrf_pp" in bs


@needs_py312
@pytest.mark.parametrize(
    ("row0_beams", "row1_beams"),
    [
        (0, 0),
        (1, 0),
        (1, "not_a_number"),
        (1, None),
        (True, 1),
    ],
)
def test_eval_rejects_invalid_or_zero_num_beams_on_any_row(tmp_path: Path, row0_beams: object, row1_beams: object) -> None:
    refs = tmp_path / "refs.jsonl"
    dev_ids = ["flores_devtest_0001", "flores_devtest_0002"]
    refs.write_text("".join(json.dumps({"id": i, "source_zh": "源。", "reference_tr": REFS[i]}) + "\n" for i in dev_ids), "utf-8")

    preds = tmp_path / "bad_beams.jsonl"
    lines = [
        json.dumps({"id": "flores_devtest_0001", "system": "nllb", "num_beams": row0_beams, "hypothesis": REFS["flores_devtest_0001"]}),
        json.dumps({"id": "flores_devtest_0002", "system": "nllb", "num_beams": row1_beams, "hypothesis": REFS["flores_devtest_0002"]}),
    ]
    preds.write_text("\n".join(lines) + "\n", "utf-8")

    cmd = [
        sys.executable,
        str(ROOT / "scripts/04_eval_metrics.py"),
        "--references",
        str(refs),
        "--predictions",
        str(preds),
        "--output-csv",
        str(tmp_path / "m.csv"),
        "--output-bootstrap",
        str(tmp_path / "bs.json"),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr


def test_bootstrap_seed_matches_config() -> None:
    """The documented bootstrap seed and resample count are the code defaults that 04_eval_metrics.py relies on."""
    import inspect

    cfg = json.loads((ROOT / "configs/evaluation/metrics.json").read_text("utf-8"))["bootstrap"]
    params = inspect.signature(paired_bootstrap_ci).parameters
    assert params["seed"].default == cfg["seed"] == 42
    assert params["n_resamples"].default == cfg["paired_bs_n"] == 3000
