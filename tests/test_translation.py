"""Offline unit and regression tests for direct and pivot translation pipelines."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ch2tr.translation.base import (
    REPO_ROOT,
    MockTranslator,
    _portable_path,
    is_likely_source_copy,
    is_likely_wrong_english_pivot,
    resolve_decoding_config,
    run_translation_job,
    summarize_latencies,
    traditional_only_chars,
    verify_translation_run,
)
from ch2tr.translation.diagnostics_tools import build_handoff_cmd, verify_runs_cmd
from ch2tr.translation.nllb import (
    VERIFIED_MODEL_REVISIONS,
    M2M100Translator,
    NLLBTranslator,
    _resolve_device,
    _resolve_dtype,
    _verify_loaded_revision,
    get_verified_revision,
)
from ch2tr.translation.opus import OPUS_EN_ZH_TGT_TOKEN, check_target_token, with_target_token

ROOT = Path(__file__).resolve().parent.parent


def _load_script(name: str, rel_path: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> Path:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return path


# --- Existing baseline tests (preserved intact) ---


def test_opus_en_zh_target_token_prefix() -> None:
    assert OPUS_EN_ZH_TGT_TOKEN == ">>cmn_Hans<<"
    assert with_target_token(["Hello.", "Hi"], OPUS_EN_ZH_TGT_TOKEN) == [">>cmn_Hans<< Hello.", ">>cmn_Hans<< Hi"]
    assert with_target_token(["Hello."], None) == ["Hello."]


class _FakeTokenizer:
    unk_token_id = 1
    eos_token_id = 2

    def __init__(self, vocab: dict[str, int]) -> None:
        self.vocab = vocab
        self.src_lang: str | None = None
        self.init_kwargs = {"_commit_hash": "abc123tok"}

    def convert_tokens_to_ids(self, token: str) -> int:
        return self.vocab.get(token, self.unk_token_id)

    def get_lang_id(self, lang: str) -> int:
        if lang not in self.vocab:
            raise KeyError(lang)
        return self.vocab[lang]


def test_target_token_must_be_in_vocab() -> None:
    check_target_token(_FakeTokenizer({">>cmn_Hans<<": 7}), ">>cmn_Hans<<", "m")
    with pytest.raises(SystemExit):
        check_target_token(_FakeTokenizer({}), ">>cmn_Hans<<", "m")


def test_opus_tr2zh_hop2_gets_cmn_hans_token(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_script("opus_cli", "scripts/03_run_opus_pivot.py")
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


# --- Regression tests: artifact isolation across datasets, beams, and repeat runs ---


def test_multiple_decoding_runs_do_not_overwrite_artifacts(tmp_path: Path) -> None:
    diag_path = ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl"
    m_beam4 = run_translation_job(
        translator=MockTranslator("facebook/nllb-200-distilled-600M"),
        input_path=diag_path,
        output_dir=tmp_path,
        system_name="nllb_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zho_Hans",
        pivot_lang="eng_Latn",
        tgt_lang="tur_Latn",
        num_beams=4,
        dataset_id="test_300",
        limit=4,
    )
    m_beam1 = run_translation_job(
        translator=MockTranslator("facebook/nllb-200-distilled-600M"),
        input_path=diag_path,
        output_dir=tmp_path,
        system_name="nllb_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zho_Hans",
        pivot_lang="eng_Latn",
        tgt_lang="tur_Latn",
        num_beams=1,
        dataset_id="test_300",
        limit=4,
    )
    assert m_beam4["run_dir"] != m_beam1["run_dir"]
    assert m_beam4["manifest_file"] != m_beam1["manifest_file"]
    assert m_beam4["predictions_file"] != m_beam1["predictions_file"]
    assert m_beam4["intermediate_en_file"] != m_beam1["intermediate_en_file"]

    # Both isolated runs remain intact and pass full integrity verification
    assert verify_translation_run(m_beam4["run_dir"], input_path=diag_path) == []
    assert verify_translation_run(m_beam1["run_dir"], input_path=diag_path) == []

    loaded_b4 = json.loads(Path(m_beam4["manifest_file"]).read_text(encoding="utf-8"))
    loaded_b1 = json.loads(Path(m_beam1["manifest_file"]).read_text(encoding="utf-8"))
    assert loaded_b4["decoding"]["num_beams"] == 4
    assert loaded_b1["decoding"]["num_beams"] == 1

    # runs_index.json tracks both runs
    index = json.loads((tmp_path / "nllb_pivot/runs_index.json").read_text(encoding="utf-8"))
    assert len(index) == 2
    assert {e["num_beams"] for e in index} == {1, 4}


def test_multiple_datasets_and_repeat_runs_coexist_without_overwriting(tmp_path: Path) -> None:
    ds_a = _write_jsonl(
        tmp_path / "devtest_synth.jsonl",
        [{"id": "s1", "source_zh": "今天天气很好。"}, {"id": "s2", "source_zh": "我们去图书馆。"}],
    )
    ds_b = _write_jsonl(
        tmp_path / "test_300_synth.jsonl",
        [{"id": "t1", "source_zh": "明天有考试。"}, {"id": "t2", "source_zh": "请按时提交。"}],
    )
    m_a = run_translation_job(
        translator=MockTranslator("facebook/m2m100_418M"),
        input_path=ds_a,
        output_dir=tmp_path / "out",
        system_name="m2m100_direct",
        pipeline="direct",
        direction="zh2tr",
        src_lang="zh",
        tgt_lang="tr",
        num_beams=4,
    )
    m_b = run_translation_job(
        translator=MockTranslator("facebook/m2m100_418M"),
        input_path=ds_b,
        output_dir=tmp_path / "out",
        system_name="m2m100_direct",
        pipeline="direct",
        direction="zh2tr",
        src_lang="zh",
        tgt_lang="tr",
        num_beams=4,
    )
    # Re-running the same dataset & beam without overwrite=True disambiguates rather than clobbering
    m_a2 = run_translation_job(
        translator=MockTranslator("facebook/m2m100_418M"),
        input_path=ds_a,
        output_dir=tmp_path / "out",
        system_name="m2m100_direct",
        pipeline="direct",
        direction="zh2tr",
        src_lang="zh",
        tgt_lang="tr",
        num_beams=4,
    )
    assert len({m_a["run_dir"], m_b["run_dir"], m_a2["run_dir"]}) == 3
    assert verify_translation_run(m_a["run_dir"], input_path=ds_a) == []
    assert verify_translation_run(m_b["run_dir"], input_path=ds_b) == []
    assert verify_translation_run(m_a2["run_dir"], input_path=ds_a) == []


# --- Input, decoding, direction, and output validation failure cases ---


def test_missing_and_empty_input_files_die(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=MockTranslator(),
            input_path=tmp_path / "does_not_exist.jsonl",
            output_dir=tmp_path,
            system_name="nllb_direct",
            pipeline="direct",
            direction="zh2tr",
            src_lang="zho_Hans",
            tgt_lang="tur_Latn",
        )
    empty_file = tmp_path / "empty.jsonl"
    empty_file.write_text("\n\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=MockTranslator(),
            input_path=empty_file,
            output_dir=tmp_path,
            system_name="nllb_direct",
            pipeline="direct",
            direction="zh2tr",
            src_lang="zho_Hans",
            tgt_lang="tur_Latn",
        )


def test_duplicate_and_missing_ids_die(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dup_file = _write_jsonl(
        tmp_path / "dup.jsonl",
        [
            {"id": "x1", "source_zh": "第一句。"},
            {"id": "x1", "source_zh": "第二句。"},
        ],
    )
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=MockTranslator(),
            input_path=dup_file,
            output_dir=tmp_path,
            system_name="nllb_direct",
            pipeline="direct",
            direction="zh2tr",
            src_lang="zho_Hans",
            tgt_lang="tur_Latn",
        )
    assert "Duplicate input id" in capsys.readouterr().err

    missing_id_file = _write_jsonl(tmp_path / "noid.jsonl", [{"source_zh": "没有编号。"}])
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=MockTranslator(),
            input_path=missing_id_file,
            output_dir=tmp_path,
            system_name="nllb_direct",
            pipeline="direct",
            direction="zh2tr",
            src_lang="zho_Hans",
            tgt_lang="tur_Latn",
        )


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"direction": "en2tr"},
        {"pipeline": "triple"},
        {"batch_size": 0},
        {"batch_size": -4},
        {"num_beams": 0},
        {"limit": 0},
        {"warmup_batches": -1},
    ],
)
def test_invalid_job_parameters_die(tmp_path: Path, bad_kwargs: dict[str, Any]) -> None:
    ds = _write_jsonl(tmp_path / "ok.jsonl", [{"id": "1", "source_zh": "测试句子。"}])
    kwargs: dict[str, Any] = {
        "translator": MockTranslator(),
        "input_path": ds,
        "output_dir": tmp_path / "out",
        "system_name": "nllb_direct",
        "pipeline": "direct",
        "direction": "zh2tr",
        "src_lang": "zho_Hans",
        "tgt_lang": "tur_Latn",
    }
    kwargs.update(bad_kwargs)
    with pytest.raises(SystemExit):
        run_translation_job(**kwargs)


def test_decoding_presets_loading_and_validation(tmp_path: Path) -> None:
    greedy = resolve_decoding_config(preset="greedy")
    beam = resolve_decoding_config(preset="beam")
    assert greedy == {"preset": "greedy", "num_beams": 1, "do_sample": False, "max_new_tokens": 512}
    assert beam == {"preset": "beam", "num_beams": 4, "do_sample": False, "max_new_tokens": 512}

    with pytest.raises(SystemExit):
        resolve_decoding_config(preset="nonexistent")
    with pytest.raises(SystemExit):
        resolve_decoding_config(num_beams=0)

    bad_presets = tmp_path / "bad_presets.json"
    bad_presets.write_text(json.dumps({"sampled": {"num_beams": 1, "do_sample": True, "max_new_tokens": 64}}), encoding="utf-8")
    with pytest.raises(SystemExit):
        resolve_decoding_config(preset="sampled", presets_path=bad_presets)


class _EmptyTranslator(MockTranslator):
    def translate_batch(self, texts: list[str], src_lang: str, tgt_lang: str, num_beams: int = 4) -> list[str]:
        return ["   " for _ in texts]


class _ShortTranslator(MockTranslator):
    def translate_batch(self, texts: list[str], src_lang: str, tgt_lang: str, num_beams: int = 4) -> list[str]:
        return ["Tek çıktı"]  # always returns 1 item regardless of batch size


def test_empty_predictions_and_count_mismatches_die(tmp_path: Path) -> None:
    ds = _write_jsonl(
        tmp_path / "two.jsonl",
        [{"id": "1", "source_zh": "第一句。"}, {"id": "2", "source_zh": "第二句。"}],
    )
    # Empty direct hypothesis
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=_EmptyTranslator(),
            input_path=ds,
            output_dir=tmp_path / "o1",
            system_name="nllb_direct",
            pipeline="direct",
            direction="zh2tr",
            src_lang="zho_Hans",
            tgt_lang="tur_Latn",
        )
    # Empty hop-1 intermediate English
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=_EmptyTranslator(),
            hop2_translator=MockTranslator(),
            input_path=ds,
            output_dir=tmp_path / "o2",
            system_name="nllb_pivot",
            pipeline="pivot",
            direction="zh2tr",
            src_lang="zho_Hans",
            pivot_lang="eng_Latn",
            tgt_lang="tur_Latn",
        )
    # Wrong output count in direct mode
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=_ShortTranslator(),
            input_path=ds,
            output_dir=tmp_path / "o3",
            system_name="nllb_direct",
            pipeline="direct",
            direction="zh2tr",
            src_lang="zho_Hans",
            tgt_lang="tur_Latn",
            batch_size=2,
        )
    # Wrong hop-1 count in pivot mode
    with pytest.raises(SystemExit):
        run_translation_job(
            translator=_ShortTranslator(),
            hop2_translator=MockTranslator(),
            input_path=ds,
            output_dir=tmp_path / "o4",
            system_name="nllb_pivot",
            pipeline="pivot",
            direction="zh2tr",
            src_lang="zho_Hans",
            pivot_lang="eng_Latn",
            tgt_lang="tur_Latn",
            batch_size=2,
        )


# --- Pivot hop language switching & NLLB / M2M100 language code validation ---


class _RecordingTranslator(MockTranslator):
    def __init__(self, model_id: str) -> None:
        super().__init__(model_id=model_id)
        self.calls: list[tuple[str, str, int, list[str]]] = []

    def translate_batch(self, texts: list[str], src_lang: str, tgt_lang: str, num_beams: int = 4) -> list[str]:
        self.calls.append((src_lang, tgt_lang, num_beams, list(texts)))
        return super().translate_batch(texts, src_lang=src_lang, tgt_lang=tgt_lang, num_beams=num_beams)


def test_pivot_switches_source_and_target_languages_between_hops(tmp_path: Path) -> None:
    ds = _write_jsonl(tmp_path / "d.jsonl", [{"id": "a1", "source_zh": "你好世界。"}])
    rec = _RecordingTranslator("facebook/nllb-200-distilled-600M")
    run_translation_job(
        translator=rec,
        input_path=ds,
        output_dir=tmp_path / "out",
        system_name="nllb_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zho_Hans",
        pivot_lang="eng_Latn",
        tgt_lang="tur_Latn",
        num_beams=4,
    )
    assert len(rec.calls) == 2
    assert rec.calls[0][:3] == ("zho_Hans", "eng_Latn", 4)
    assert rec.calls[1][:3] == ("eng_Latn", "tur_Latn", 4)
    assert rec.calls[1][3][0].startswith("English pivot mock translation")


def test_nllb_and_m2m100_language_code_validation(capsys: pytest.CaptureFixture[str]) -> None:
    nllb = NLLBTranslator.__new__(NLLBTranslator)
    nllb.model_id = "facebook/nllb-200-distilled-600M"
    nllb.tokenizer = _FakeTokenizer({"zho_Hans": 10, "eng_Latn": 11, "tur_Latn": 12})
    assert nllb._validate_lang_token("zho_Hans", role="source") == 10
    assert nllb._validate_lang_token("tur_Latn", role="target") == 12
    # Must explicitly catch the FLORES+ cmn_Hans vs NLLB zho_Hans trap
    with pytest.raises(SystemExit):
        nllb._validate_lang_token("cmn_Hans", role="source")
    assert "zho_Hans" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        nllb._validate_lang_token("invalid_Lang", role="target")

    m2m = M2M100Translator.__new__(M2M100Translator)
    m2m.model_id = "facebook/m2m100_418M"
    m2m.tokenizer = _FakeTokenizer({"zh": 20, "en": 21, "tr": 22})
    assert m2m._validate_lang_id("zh", role="source") == 20
    assert m2m._validate_lang_id("tr", role="target") == 22
    with pytest.raises(SystemExit):
        m2m._validate_lang_id("zho_Hans", role="source")


def test_fp16_rejected_on_cpu_and_invalid_dtype_dies(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_torch = SimpleNamespace(float16="fp16_obj", float32="fp32_obj")
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    assert _resolve_dtype("fp32", "cpu") == ("fp32_obj", "fp32")
    assert _resolve_dtype("fp16", "cuda") == ("fp16_obj", "fp16")
    with pytest.raises(SystemExit):
        _resolve_dtype("fp16", "cpu")
    with pytest.raises(SystemExit):
        _resolve_dtype("int8", "cuda")


def test_cuda_unavailable_fails_loudly_in_resolve_device(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cuda = SimpleNamespace(is_available=lambda: False)
    fake_torch = SimpleNamespace(__version__="0.0+fake", cuda=fake_cuda)
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    with pytest.raises(SystemExit):
        _resolve_device("cuda")
    with pytest.raises(SystemExit):
        _resolve_device("cuda:0")


# --- Latency methodology, script anomaly flags, and run integrity verification ---


def test_latency_summary_distinguishes_batch_amortized_vs_individual() -> None:
    indiv = summarize_latencies([0.1, 0.2, 0.3], batch_size=1, batch_elapsed_secs=[0.1, 0.2, 0.3])
    assert indiv["is_individual_sentence_latency"] is True
    assert indiv["timing_methodology"] == "per_sentence_batch_size_1"
    assert "note" not in indiv

    batched = summarize_latencies([0.05] * 8, batch_size=8, batch_elapsed_secs=[0.40])
    assert batched["is_individual_sentence_latency"] is False
    assert batched["timing_methodology"] == "batch_amortized_not_individual_sentence_latency"
    assert batched["amortized_sec_per_sentence"] == 0.05
    assert batched["throughput_sentences_per_sec"] == 20.0
    assert "amortized" in batched["note"].lower()


def test_wrong_english_pivot_script_flag() -> None:
    assert is_likely_wrong_english_pivot("The museum lent the painting.") is False
    assert is_likely_wrong_english_pivot("博物馆借出了画。") is True
    assert is_likely_wrong_english_pivot("   ") is True


def test_verify_translation_run_detects_tampering_and_mock_flag(tmp_path: Path) -> None:
    diag_path = ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl"
    manifest = run_translation_job(
        translator=MockTranslator("facebook/nllb-200-distilled-600M"),
        input_path=diag_path,
        output_dir=tmp_path,
        system_name="nllb_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zho_Hans",
        pivot_lang="eng_Latn",
        tgt_lang="tur_Latn",
        num_beams=4,
        limit=3,
    )
    assert manifest["is_mock"] is True
    assert manifest["run_status"] == "mock_smoke"
    assert verify_translation_run(manifest["run_dir"], input_path=diag_path, allow_mock=True) == []
    # Rejects mock run when genuine inference is required
    mock_errs = verify_translation_run(manifest["run_dir"], input_path=diag_path, allow_mock=False)
    assert any("is_mock=true" in e for e in mock_errs)

    # Tampering with predictions file triggers SHA-256 mismatch
    pred_file = Path(manifest["predictions_file"])
    pred_file.write_text(pred_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    tamper_errs = verify_translation_run(manifest["run_dir"], input_path=diag_path, allow_mock=True)
    assert any("SHA-256 mismatch" in e for e in tamper_errs)


def test_three_consecutive_identical_runs_and_legacy_alias_isolation(tmp_path: Path) -> None:
    ds = _write_jsonl(
        tmp_path / "identical.jsonl",
        [{"id": "i1", "source_zh": "第一句。"}, {"id": "i2", "source_zh": "第二句。"}],
    )
    manifests = []
    for _ in range(3):
        m = run_translation_job(
            translator=MockTranslator("facebook/nllb-200-distilled-600M"),
            input_path=ds,
            output_dir=tmp_path / "out",
            system_name="nllb_pivot",
            pipeline="pivot",
            direction="zh2tr",
            src_lang="zho_Hans",
            pivot_lang="eng_Latn",
            tgt_lang="tur_Latn",
            num_beams=4,
            dataset_id="identical_ds",
        )
        manifests.append(m)

    # All 3 runs have distinct isolated directories and identical input SHA-256
    run_dirs = [m["run_dir"] for m in manifests]
    assert len(set(run_dirs)) == 3
    assert len({m["input_sha256"] for m in manifests}) == 1

    # Legacy alias points to the latest run while all 3 isolated runs remain intact and verified
    legacy_manifest = json.loads((tmp_path / "out/nllb_pivot/run-manifest.json").read_text(encoding="utf-8"))
    assert legacy_manifest["run_dir"] == run_dirs[-1]
    for m in manifests:
        assert verify_translation_run(m["run_dir"], input_path=ds, allow_mock=True) == []
        assert Path(m["predictions_file"]).exists()
        assert Path(m["intermediate_en_file"]).exists()
        assert Path(m["manifest_file"]).exists()

    # runs_index.json tracks all 3 runs with their canonical paths
    index = json.loads((tmp_path / "out/nllb_pivot/runs_index.json").read_text(encoding="utf-8"))
    assert len(index) == 3
    assert [e["run_dir"] for e in index] == run_dirs
    for entry, m in zip(index, manifests):
        assert entry["manifest_file"] == m["manifest_file"]
        assert entry["predictions_file"] == m["predictions_file"]
        assert entry["intermediate_en_file"] == m["intermediate_en_file"]


def test_verify_translation_run_catches_missing_incomplete_and_modified_artifacts(tmp_path: Path) -> None:
    ds = _write_jsonl(
        tmp_path / "check.jsonl",
        [{"id": "c1", "source_zh": "你好。"}, {"id": "c2", "source_zh": "再见。"}],
    )
    m = run_translation_job(
        translator=MockTranslator("facebook/nllb-200-distilled-600M"),
        input_path=ds,
        output_dir=tmp_path / "out",
        system_name="nllb_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zho_Hans",
        pivot_lang="eng_Latn",
        tgt_lang="tur_Latn",
        num_beams=4,
    )
    run_dir = Path(m["run_dir"])
    assert verify_translation_run(run_dir, input_path=ds, allow_mock=True) == []
    assert any("not a genuine completed run" in e for e in verify_translation_run(run_dir, input_path=ds, allow_mock=False))

    # Missing manifest
    assert any("Manifest not found" in e for e in verify_translation_run(tmp_path / "missing_dir"))

    # Modified intermediate_en triggers SHA-256 + text mismatch
    inter_file = Path(m["intermediate_en_file"])
    orig_inter = inter_file.read_text(encoding="utf-8")
    inter_file.write_text(orig_inter.replace("English pivot", "Tampered pivot"), encoding="utf-8")
    inter_errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert any("SHA-256 mismatch for intermediate English" in e for e in inter_errs)
    assert any("Intermediate English text mismatch" in e for e in inter_errs)
    inter_file.write_text(orig_inter, encoding="utf-8")

    # Incomplete predictions (truncated to 1 line)
    pred_file = Path(m["predictions_file"])
    orig_pred = pred_file.read_text(encoding="utf-8")
    pred_file.write_text(orig_pred.splitlines()[0] + "\n", encoding="utf-8")
    inc_errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert any("Predictions count 1 != manifest num_outputs 2" in e for e in inc_errs)

    # Missing predictions file
    pred_file.unlink()
    miss_errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert any("Predictions file missing" in e for e in miss_errs)


def _pivot_run_without_predictions(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A mock pivot run under tmp_path/out whose git-ignored predictions file has been removed."""
    ds = _write_jsonl(
        tmp_path / "check.jsonl",
        [{"id": "c1", "source_zh": "你好。"}, {"id": "c2", "source_zh": "再见。"}],
    )
    m = run_translation_job(
        translator=MockTranslator("facebook/nllb-200-distilled-600M"),
        input_path=ds,
        output_dir=tmp_path / "out",
        system_name="nllb_pivot",
        pipeline="pivot",
        direction="zh2tr",
        src_lang="zho_Hans",
        pivot_lang="eng_Latn",
        tgt_lang="tur_Latn",
        num_beams=4,
    )
    Path(m["predictions_file"]).unlink()
    return Path(m["run_dir"]), ds, Path(m["intermediate_en_file"])


def test_missing_predictions_still_runs_manifest_level_checks(tmp_path: Path) -> None:
    run_dir, ds, inter_file = _pivot_run_without_predictions(tmp_path)
    errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert len(errs) == 1 and errs[0].startswith("Predictions file missing")

    # tampered manifest counts are still caught
    mp = run_dir / "run-manifest.json"
    orig_manifest = mp.read_text(encoding="utf-8")
    manifest = json.loads(orig_manifest)
    manifest["num_outputs"] = 1
    mp.write_text(json.dumps(manifest), encoding="utf-8")
    errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert any("Manifest num_outputs 1 != num_inputs 2" in e for e in errs)
    assert any("Intermediate English count 2 != manifest num_outputs 1" in e for e in errs)
    mp.write_text(orig_manifest, encoding="utf-8")

    # a changed input file is still caught by its SHA-256
    orig_ds = ds.read_text(encoding="utf-8")
    ds.write_text(orig_ds.replace("再见", "晚安"), encoding="utf-8")
    errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert any("Input file SHA-256 does not match" in e for e in errs)
    ds.write_text(orig_ds, encoding="utf-8")

    # a modified intermediate English file is still caught by its SHA-256
    tampered = inter_file.read_text(encoding="utf-8").replace("English pivot", "Tampered pivot")
    inter_file.write_text(tampered, encoding="utf-8")
    errs = verify_translation_run(run_dir, input_path=ds, allow_mock=True)
    assert any("SHA-256 mismatch for intermediate English" in e for e in errs)


def test_skip_missing_predictions_does_not_hide_other_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_dir, ds, inter_file = _pivot_run_without_predictions(tmp_path)
    out_root = tmp_path / "out"

    # only git-ignored artefacts missing (predictions, then also the intermediate file): skipped, not failed
    assert len(verify_runs_cmd(out_root, allow_mock=True, skip_missing_predictions=True)) == 1
    inter_bytes = inter_file.read_bytes()
    inter_file.unlink()
    assert len(verify_runs_cmd(out_root, allow_mock=True, skip_missing_predictions=True)) == 1
    assert "skipped 1 run(s)" in capsys.readouterr().out
    inter_file.write_bytes(inter_bytes)

    # missing predictions plus a tampered count: fails even with the flag
    mp = run_dir / "run-manifest.json"
    orig_manifest = mp.read_text(encoding="utf-8")
    manifest = json.loads(orig_manifest)
    manifest["num_inputs"] = 3
    mp.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        verify_runs_cmd(out_root, allow_mock=True, skip_missing_predictions=True)
    assert exc.value.code == 2
    assert "num_outputs 2 != num_inputs 3" in capsys.readouterr().err
    mp.write_text(orig_manifest, encoding="utf-8")

    # missing predictions plus a changed input file: fails even with the flag
    ds.write_text(ds.read_text(encoding="utf-8").replace("再见", "晚安"), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        verify_runs_cmd(out_root, allow_mock=True, skip_missing_predictions=True)
    assert exc.value.code == 2
    assert "Input file SHA-256 does not match" in capsys.readouterr().err


# --- CLI script integration tests (offline mock) ---


def test_cli_02_run_nllb_and_m2m100_mock_both_directions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_script("nllb_cli", "scripts/02_run_nllb.py")
    fwd_path = ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl"
    rev_path = ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"

    # Forward NLLB both (direct + pivot) with greedy preset
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "02_run_nllb.py",
            "--model", "nllb",
            "--mode", "both",
            "--direction", "zh2tr",
            "--preset", "greedy",
            "--input", str(fwd_path),
            "--output-dir", str(tmp_path),
            "--limit", "3",
            "--mock",
        ],
    )
    mod.main()
    assert verify_translation_run(tmp_path / "nllb_direct/zh_tr_diagnostics/beam1", input_path=fwd_path) == []
    assert verify_translation_run(tmp_path / "nllb_pivot/zh_tr_diagnostics/beam1", input_path=fwd_path) == []

    # Forward M2M100 both with beam preset
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "02_run_nllb.py",
            "--model", "m2m100_418M",
            "--mode", "both",
            "--direction", "zh2tr",
            "--preset", "beam",
            "--input", str(fwd_path),
            "--output-dir", str(tmp_path),
            "--limit", "3",
            "--mock",
        ],
    )
    mod.main()
    assert verify_translation_run(tmp_path / "m2m100_direct/zh_tr_diagnostics/beam4", input_path=fwd_path) == []
    assert verify_translation_run(tmp_path / "m2m100_pivot/zh_tr_diagnostics/beam4", input_path=fwd_path) == []

    # Reverse NLLB both (tr2zh)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "02_run_nllb.py",
            "--model", "nllb",
            "--mode", "both",
            "--direction", "tr2zh",
            "--preset", "beam",
            "--input", str(rev_path),
            "--output-dir", str(tmp_path),
            "--limit", "3",
            "--mock",
        ],
    )
    mod.main()
    assert verify_translation_run(tmp_path / "nllb_direct_tr2zh/zh_tr_diagnostics_reverse/beam4", input_path=rev_path) == []
    assert verify_translation_run(tmp_path / "nllb_pivot_tr2zh/zh_tr_diagnostics_reverse/beam4", input_path=rev_path) == []


def test_portable_path_normalizes_repo_internal_paths() -> None:
    abs_diag = (REPO_ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl").resolve()
    assert _portable_path(abs_diag) == "data/diagnostics/zh_tr_diagnostics.jsonl"


def test_verified_revisions_and_mismatch_guard() -> None:
    assert len(VERIFIED_MODEL_REVISIONS) == 6
    nllb_sha = get_verified_revision("facebook/nllb-200-distilled-600M")
    assert len(nllb_sha) == 40
    assert _verify_loaded_revision(nllb_sha, nllb_sha, "facebook/nllb-200-distilled-600M", "model") == nllb_sha
    with pytest.raises(SystemExit):
        _verify_loaded_revision(nllb_sha, "0" * 40, "facebook/nllb-200-distilled-600M", "model")
    with pytest.raises(SystemExit):
        get_verified_revision("unknown/model")


def test_cli_pin_verified_revisions_passes_exact_shas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    mod_nllb = _load_script("nllb_rev_cli", "scripts/02_run_nllb.py")
    fwd_path = ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "02_run_nllb.py",
            "--model", "nllb",
            "--mode", "direct",
            "--pin-verified-revisions",
            "--input", str(fwd_path),
            "--output-dir", str(tmp_path),
            "--limit", "2",
            "--mock",
        ],
    )
    mod_nllb.main()
    m = json.loads((tmp_path / "nllb_direct/zh_tr_diagnostics/beam4/run-manifest.json").read_text(encoding="utf-8"))
    assert m["revision"] == VERIFIED_MODEL_REVISIONS["facebook/nllb-200-distilled-600M"]
    assert m["input_file"] == "data/diagnostics/zh_tr_diagnostics.jsonl"

    mod_opus = _load_script("opus_rev_cli", "scripts/03_run_opus_pivot.py")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "03_run_opus_pivot.py",
            "--direction", "tr2zh",
            "--pin-verified-revisions",
            "--input", str(ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"),
            "--output-dir", str(tmp_path),
            "--limit", "2",
            "--mock",
        ],
    )
    mod_opus.main()
    mo = json.loads((tmp_path / "opus_pivot_tr2zh/zh_tr_diagnostics_reverse/beam4/run-manifest.json").read_text(encoding="utf-8"))
    assert mo["revision"] == VERIFIED_MODEL_REVISIONS["Helsinki-NLP/opus-mt-tc-big-tr-en"]
    assert mo["hop2_revision"] == VERIFIED_MODEL_REVISIONS["Helsinki-NLP/opus-mt-en-zh"]

    # diagnostics_tools verify-runs & build-handoff work offline
    runs = verify_runs_cmd(tmp_path, allow_mock=True)
    assert len(runs) == 2
    handoff = build_handoff_cmd(tmp_path, tmp_path / "handoff.json", allow_mock=True)
    assert handoff["total_verified_runs"] == 2
    assert (tmp_path / "handoff.json").exists()

    # a fresh clone has the manifests but not the git-ignored predictions: fail by default, skip on request
    (tmp_path / "opus_pivot_tr2zh/zh_tr_diagnostics_reverse/beam4/predictions.jsonl").unlink()
    with pytest.raises(SystemExit) as exc:
        verify_runs_cmd(tmp_path, allow_mock=True)
    assert exc.value.code == 2
    assert len(verify_runs_cmd(tmp_path, allow_mock=True, skip_missing_predictions=True)) == 2
    assert "skipped 1 run(s)" in capsys.readouterr().out
