"""Offline unit tests for sacreBLEU (13a vs zh), chrF++, paired bootstrap, and CSV header."""

from __future__ import annotations

from pathlib import Path

import pytest

sacrebleu = pytest.importorskip("sacrebleu")

from ch2tr.evaluation.metrics import (
    compute_bleu_chrf,
    paired_bootstrap_ci,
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


def test_paired_bootstrap_ci() -> None:
    a = [60.0, 62.0, 58.0, 65.0, 61.0]
    b = [50.0, 51.0, 49.0, 52.0, 50.0]
    res = paired_bootstrap_ci(a, b, n_resamples=500, seed=42)
    assert res["mean_diff"] > 9.0
    assert res["ci95_low"] > 0.0
    assert res["p_value"] < 0.05
