"""Offline 5-sentence smoke tests for direct and pivot translation pipelines."""

from __future__ import annotations

import json
from pathlib import Path

from ch2tr.translation.base import MockTranslator, is_likely_source_copy, run_translation_job

ROOT = Path(__file__).resolve().parent.parent


def test_direct_and_pivot_five_sentence_smoke(tmp_path: Path) -> None:
    diag_path = ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl"

    direct_manifest = run_translation_job(
        translator=MockTranslator("facebook/nllb-200-distilled-600M"),
        input_path=diag_path,
        output_dir=tmp_path,
        system_name="nllb_direct",
        pipeline="direct",
        direction="zh2tr",
        src_lang="zho_Hans",
        tgt_lang="tur_Latn",
        num_beams=4,
        limit=5,
    )
    assert direct_manifest["num_inputs"] == 5
    assert direct_manifest["num_outputs"] == 5
    assert direct_manifest["empty_outputs"] == 0
    assert (tmp_path / "nllb_direct/run-manifest.json").exists()

    pivot_manifest = run_translation_job(
        translator=MockTranslator("Helsinki-NLP/opus-mt-zh-en"),
        hop2_translator=MockTranslator("Helsinki-NLP/opus-mt-tc-big-en-tr"),
        input_path=diag_path,
        output_dir=tmp_path,
        system_name="opus_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zh",
        pivot_lang="en",
        tgt_lang="tr",
        num_beams=4,
        limit=5,
    )
    assert pivot_manifest["num_outputs"] == 5
    assert pivot_manifest["empty_outputs"] == 0
    inter_file = tmp_path / "opus_pivot_intermediate_en.jsonl"
    assert inter_file.exists()
    inter_rows = [json.loads(ln) for ln in inter_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(inter_rows) == 5
    assert all(r["intermediate_en"].strip() for r in inter_rows)

    # K1: derived outputs hold {id, system, hypothesis, intermediate_en}, never source/reference text
    pred_rows = [json.loads(ln) for ln in (tmp_path / "opus_pivot/predictions_beam4.jsonl").read_text("utf-8").splitlines()]
    sources = {json.loads(ln)["source_zh"] for ln in diag_path.read_text("utf-8").splitlines()[:5]}
    for row in pred_rows + inter_rows:
        assert "source" not in row
        assert not sources & {str(v) for v in row.values()}


def test_source_copy_detection() -> None:
    assert is_likely_source_copy("博物馆把这幅画借给了市政府。", "博物馆把这幅画借给了市政府。", "tr") is True
    assert is_likely_source_copy("博物馆把这幅画借给了市政府。", "Müze tabloyu verdi.", "tr") is False
    assert is_likely_source_copy("Müze tabloyu verdi.", "Müze tabloyu verdi.", "zh") is True
    assert is_likely_source_copy("Müze tabloyu verdi.", "博物馆借出了画。", "zh") is False
