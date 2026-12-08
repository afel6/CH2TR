"""Offline 5-sentence smoke tests for direct and pivot translation pipelines."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from ch2tr.translation.base import MockTranslator, is_likely_source_copy, run_translation_job, traditional_only_chars
from ch2tr.translation.opus import OPUS_EN_ZH_TGT_TOKEN, check_target_token, with_target_token

ROOT = Path(__file__).resolve().parent.parent


def test_opus_en_zh_target_token_prefix() -> None:
    assert OPUS_EN_ZH_TGT_TOKEN == ">>cmn_Hans<<"
    assert with_target_token(["Hello.", "Hi"], OPUS_EN_ZH_TGT_TOKEN) == [">>cmn_Hans<< Hello.", ">>cmn_Hans<< Hi"]
    assert with_target_token(["Hello."], None) == ["Hello."]


class _FakeTokenizer:
    unk_token_id = 1

    def __init__(self, vocab: dict[str, int]) -> None:
        self.vocab = vocab

    def convert_tokens_to_ids(self, token: str) -> int:
        return self.vocab.get(token, self.unk_token_id)


def test_target_token_must_be_in_vocab() -> None:
    check_target_token(_FakeTokenizer({">>cmn_Hans<<": 7}), ">>cmn_Hans<<", "m")
    with pytest.raises(SystemExit):
        check_target_token(_FakeTokenizer({}), ">>cmn_Hans<<", "m")


def test_opus_tr2zh_hop2_gets_cmn_hans_token(monkeypatch: pytest.MonkeyPatch) -> None:
    spec = importlib.util.spec_from_file_location("opus_cli", ROOT / "scripts/03_run_opus_pivot.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    built: list[tuple[str, str | None]] = []

    def fake_marian(model_id: str, device: str | None = None, target_token: str | None = None) -> MockTranslator:
        built.append((model_id, target_token))
        return MockTranslator(model_id)

    monkeypatch.setattr(mod, "MarianTranslator", fake_marian)
    monkeypatch.setattr(mod, "run_translation_job", lambda **_: {"num_outputs": 0, "empty_outputs": 0, "latency_summary": {"mean_sec": 0}})
    for direction in ("tr2zh", "zh2tr"):
        monkeypatch.setattr(sys, "argv", ["03", "--direction", direction, "--input", "x.jsonl"])
        mod.main()
    assert built == [
        ("Helsinki-NLP/opus-mt-tc-big-tr-en", None),
        ("Helsinki-NLP/opus-mt-en-zh", ">>cmn_Hans<<"),
        ("Helsinki-NLP/opus-mt-zh-en", None),
        ("Helsinki-NLP/opus-mt-tc-big-en-tr", None),
    ]


def test_traditional_tripwire() -> None:
    assert traditional_only_chars("這個問題") == {"這", "個", "問", "題"}
    assert not traditional_only_chars("这个问题很重要。")


class _TraditionalTranslator(MockTranslator):
    def translate_batch(self, texts: list[str], src_lang: str, tgt_lang: str, num_beams: int = 4) -> list[str]:
        return ["這是測試" for _ in texts]


def test_zh_target_run_dies_on_traditional_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=MockTranslator(),
            hop2_translator=_TraditionalTranslator(),
            input_path=ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl",
            output_dir=tmp_path,
            system_name="opus_pivot_tr2zh",
            pipeline="pivot",
            direction="tr2zh",
            src_lang="tr",
            pivot_lang="en",
            tgt_lang="zh",
            limit=2,
        )
    assert "Simplified" in capsys.readouterr().err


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
