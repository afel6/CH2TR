"""Portable translation verification, GPU smoke, benchmark, and handoff utilities.

Run via:
    .venv\\Scripts\\python -m ch2tr.translation.diagnostics_tools <subcommand> [options]

Subcommands:
    verify-models   Verify all 6 CH2TR HF models, revisions, vocabs, and GPU load VRAM.
    smoke           Run a small genuine GPU smoke check across all 8 translation pipelines.
    benchmark       Benchmark batch sizes, greedy vs. beam=4, and FP32 vs. FP16 on permitted inputs.
    verify-runs     Validate all isolated translation runs under outputs/translations/.
    build-handoff   Generate a portable, text-free handoff inventory JSON from verified manifests.

Never reads or exposes protected FLORES+ text.
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ch2tr.translation.base import (
    MISSING_INTERMEDIATE,
    MISSING_PREDICTIONS,
    REPO_ROOT,
    _portable_path,
    run_translation_job,
    verify_translation_run,
)
from ch2tr.translation.nllb import (
    VERIFIED_MODEL_REVISIONS,
    M2M100Translator,
    NLLBTranslator,
    _extract_revision,
    _extract_tokenizer_revision,
    _verify_loaded_revision,
    get_verified_revision,
)
from ch2tr.translation.opus import (
    OPUS_EN_TR,
    OPUS_EN_ZH,
    OPUS_EN_ZH_TGT_TOKEN,
    OPUS_TR_EN,
    OPUS_ZH_EN,
    MarianTranslator,
)
from ch2tr.utils.hashing import write_json
from ch2tr.utils.logging import die

DEFAULT_FWD_DIAG = REPO_ROOT / "data" / "diagnostics" / "zh_tr_diagnostics.jsonl"
DEFAULT_REV_DIAG = REPO_ROOT / "data" / "diagnostics" / "zh_tr_diagnostics_reverse.jsonl"


def verify_models_cmd(device: str, pin_verified: bool, report_out: Path | None) -> list[dict[str, Any]]:
    import torch  # type: ignore
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, MarianMTModel, MarianTokenizer  # type: ignore

    specs = [
        ("nllb", "facebook/nllb-200-distilled-600M", AutoTokenizer, AutoModelForSeq2SeqLM),
        ("m2m100", "facebook/m2m100_418M", AutoTokenizer, AutoModelForSeq2SeqLM),
        ("opus_zh_en", OPUS_ZH_EN, MarianTokenizer, MarianMTModel),
        ("opus_en_tr", OPUS_EN_TR, MarianTokenizer, MarianMTModel),
        ("opus_tr_en", OPUS_TR_EN, MarianTokenizer, MarianMTModel),
        ("opus_en_zh", OPUS_EN_ZH, MarianTokenizer, MarianMTModel),
    ]
    rows: list[dict[str, Any]] = []
    mib = 1024.0 * 1024.0
    for tag, model_id, tok_cls, mdl_cls in specs:
        req_rev = get_verified_revision(model_id) if pin_verified else None
        kw = {"revision": req_rev} if req_rev else {}
        t0 = time.perf_counter()
        tok = tok_cls.from_pretrained(model_id, **kw)
        mdl = mdl_cls.from_pretrained(model_id, dtype=torch.float32, **kw).to(device)
        mdl.eval()
        if device.startswith("cuda") and torch.cuda.is_available():
            torch.cuda.synchronize()
            alloc_mb = round(torch.cuda.memory_allocated() / mib, 2)
            resv_mb = round(torch.cuda.memory_reserved() / mib, 2)
        else:
            alloc_mb, resv_mb = 0.0, 0.0
        load_sec = round(time.perf_counter() - t0, 3)

        actual_model_rev = _verify_loaded_revision(req_rev, _extract_revision(mdl, fallback="unknown"), model_id, "model")
        actual_tok_rev = _verify_loaded_revision(
            req_rev, _extract_tokenizer_revision(tok, model_id, fallback=actual_model_rev), model_id, "tokenizer"
        )

        vocab_check: dict[str, Any] = {}
        if tag == "nllb":
            for code in ("zho_Hans", "eng_Latn", "tur_Latn", "cmn_Hans"):
                vocab_check[code] = int(tok.convert_tokens_to_ids(code))
            vocab_check["unk_id"] = int(tok.unk_token_id)
        elif tag == "m2m100":
            for code in ("zh", "en", "tr"):
                vocab_check[code] = int(tok.get_lang_id(code))
        elif tag == "opus_en_zh":
            vocab_check[OPUS_EN_ZH_TGT_TOKEN] = int(tok.convert_tokens_to_ids(OPUS_EN_ZH_TGT_TOKEN))
            vocab_check["unk_id"] = int(tok.unk_token_id)

        rows.append(
            {
                "tag": tag,
                "model_id": model_id,
                "pinned_revision_requested": req_rev,
                "model_revision": actual_model_rev,
                "tokenizer_revision": actual_tok_rev,
                "load_sec": load_sec,
                "fp32_vram_allocated_mb": alloc_mb,
                "fp32_vram_reserved_mb": resv_mb,
                "vocab_check": vocab_check,
            }
        )
        del mdl, tok
        gc.collect()
        if device.startswith("cuda") and torch.cuda.is_available():
            torch.cuda.empty_cache()

    if report_out is not None:
        write_json(
            report_out,
            {
                "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "device": device,
                "pin_verified_revisions": pin_verified,
                "models": rows,
            },
        )
    print(f"Verified {len(rows)}/6 models (pin_verified={pin_verified})")
    return rows


def smoke_cmd(
    device: str,
    limit: int,
    pin_verified: bool,
    fwd_input: Path,
    rev_input: Path,
    report_out: Path | None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="ch2tr_smoke_") as tmp:
        out_root = Path(tmp)
        nllb_rev = get_verified_revision("facebook/nllb-200-distilled-600M") if pin_verified else None
        nllb = NLLBTranslator(device=device, dtype="fp32", revision=nllb_rev)
        try:
            for sys_name, pipe, direction, in_p, src, piv, tgt in [
                ("nllb_direct", "direct", "zh2tr", fwd_input, "zho_Hans", None, "tur_Latn"),
                ("nllb_pivot", "pivot", "zh2tr", fwd_input, "zho_Hans", "eng_Latn", "tur_Latn"),
                ("nllb_direct_tr2zh", "direct", "tr2zh", rev_input, "tur_Latn", None, "zho_Hans"),
                ("nllb_pivot_tr2zh", "pivot", "tr2zh", rev_input, "tur_Latn", "eng_Latn", "zho_Hans"),
            ]:
                m = run_translation_job(
                    translator=nllb,
                    input_path=in_p,
                    output_dir=out_root,
                    system_name=sys_name,
                    pipeline=pipe,
                    direction=direction,
                    src_lang=src,
                    pivot_lang=piv,
                    tgt_lang=tgt,
                    num_beams=4,
                    batch_size=min(4, limit),
                    limit=limit,
                    dataset_id=f"smoke{limit}",
                    warmup_batches=1,
                    write_legacy_aliases=False,
                )
                errs = verify_translation_run(m["run_dir"], input_path=in_p, allow_mock=False)
                if errs:
                    die(f"Smoke verification failed for {sys_name}: {'; '.join(errs)}", exit_code=2)
                rows.append(_smoke_row(m))
        finally:
            nllb.close()

        m2m_rev = get_verified_revision("facebook/m2m100_418M") if pin_verified else None
        m2m = M2M100Translator(device=device, dtype="fp32", revision=m2m_rev)
        try:
            for sys_name, pipe, piv in [("m2m100_direct", "direct", None), ("m2m100_pivot", "pivot", "en")]:
                m = run_translation_job(
                    translator=m2m,
                    input_path=fwd_input,
                    output_dir=out_root,
                    system_name=sys_name,
                    pipeline=pipe,
                    direction="zh2tr",
                    src_lang="zh",
                    pivot_lang=piv,
                    tgt_lang="tr",
                    num_beams=4,
                    batch_size=min(4, limit),
                    limit=limit,
                    dataset_id=f"smoke{limit}",
                    warmup_batches=1,
                    write_legacy_aliases=False,
                )
                errs = verify_translation_run(m["run_dir"], input_path=fwd_input, allow_mock=False)
                if errs:
                    die(f"Smoke verification failed for {sys_name}: {'; '.join(errs)}", exit_code=2)
                rows.append(_smoke_row(m))
        finally:
            m2m.close()

        for sys_name, direction, in_p, h1_id, h2_id, h2_tok, src, tgt in [
            ("opus_pivot", "zh2tr", fwd_input, OPUS_ZH_EN, OPUS_EN_TR, None, "zh", "tr"),
            ("opus_pivot_tr2zh", "tr2zh", rev_input, OPUS_TR_EN, OPUS_EN_ZH, OPUS_EN_ZH_TGT_TOKEN, "tr", "zh"),
        ]:
            h1_rev = get_verified_revision(h1_id) if pin_verified else None
            h2_rev = get_verified_revision(h2_id) if pin_verified else None
            op1 = MarianTranslator(h1_id, device=device, dtype="fp32", revision=h1_rev)
            op2 = MarianTranslator(h2_id, device=device, dtype="fp32", target_token=h2_tok, revision=h2_rev)
            try:
                m = run_translation_job(
                    translator=op1,
                    hop2_translator=op2,
                    input_path=in_p,
                    output_dir=out_root,
                    system_name=sys_name,
                    pipeline="pivot",
                    direction=direction,
                    src_lang=src,
                    pivot_lang="en",
                    tgt_lang=tgt,
                    num_beams=4,
                    batch_size=min(4, limit),
                    limit=limit,
                    dataset_id=f"smoke{limit}",
                    warmup_batches=1,
                    write_legacy_aliases=False,
                )
                errs = verify_translation_run(m["run_dir"], input_path=in_p, allow_mock=False)
                if errs:
                    die(f"Smoke verification failed for {sys_name}: {'; '.join(errs)}", exit_code=2)
                rows.append(_smoke_row(m))
            finally:
                op1.close()
                op2.close()

    if report_out is not None:
        write_json(report_out, {"generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "runs": rows})
    print(f"Smoke complete: {len(rows)}/8 pipelines verified")
    return rows


def _smoke_row(m: dict[str, Any]) -> dict[str, Any]:
    return {
        "system": m["system"],
        "direction": m["direction"],
        "pipeline": m["pipeline"],
        "model_id": m["model_id"],
        "revision": m["revision"],
        "tokenizer_revision": m["tokenizer_revision"],
        "hop2_model_id": m["hop2_model_id"],
        "hop2_revision": m["hop2_revision"],
        "target_token": m["target_token"],
        "num_outputs": m["num_outputs"],
        "empty_outputs": m["empty_outputs"],
        "source_copy_flags": m["source_copy_flags"],
        "truncation_summary": m["truncation_summary"],
        "gpu_memory_mb": m["gpu_memory_mb"],
        "latency_summary": m["latency_summary"],
    }


def benchmark_cmd(
    device: str,
    input_path: Path,
    pin_verified: bool,
    report_out: Path,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    fp32_configs = [(1, 4), (4, 4), (8, 4), (16, 4), (1, 1), (8, 1)]
    fp16_configs = [(8, 4), (8, 1)]

    with tempfile.TemporaryDirectory(prefix="ch2tr_bench_") as tmp:
        out_root = Path(tmp)
        for dtype, configs in (("fp32", fp32_configs), ("fp16", fp16_configs)):
            nllb_rev = get_verified_revision("facebook/nllb-200-distilled-600M") if pin_verified else None
            tr = NLLBTranslator(device=device, dtype=dtype, revision=nllb_rev)
            try:
                for bs, beams in configs:
                    for sys_name, pipe, piv in [("nllb_direct", "direct", None), ("nllb_pivot", "pivot", "eng_Latn")]:
                        m = run_translation_job(
                            translator=tr,
                            input_path=input_path,
                            output_dir=out_root,
                            system_name=sys_name,
                            pipeline=pipe,
                            direction="zh2tr",
                            src_lang="zho_Hans",
                            pivot_lang=piv,
                            tgt_lang="tur_Latn",
                            num_beams=beams,
                            batch_size=bs,
                            dataset_id=f"bench_{dtype}_bs{bs}",
                            warmup_batches=1,
                            write_legacy_aliases=False,
                        )
                        rows.append(_bench_row(m))
            finally:
                tr.close()

            m2m_rev = get_verified_revision("facebook/m2m100_418M") if pin_verified else None
            tr = M2M100Translator(device=device, dtype=dtype, revision=m2m_rev)
            try:
                for bs, beams in configs:
                    for sys_name, pipe, piv in [("m2m100_direct", "direct", None), ("m2m100_pivot", "pivot", "en")]:
                        m = run_translation_job(
                            translator=tr,
                            input_path=input_path,
                            output_dir=out_root,
                            system_name=sys_name,
                            pipeline=pipe,
                            direction="zh2tr",
                            src_lang="zh",
                            pivot_lang=piv,
                            tgt_lang="tr",
                            num_beams=beams,
                            batch_size=bs,
                            dataset_id=f"bench_{dtype}_bs{bs}",
                            warmup_batches=1,
                            write_legacy_aliases=False,
                        )
                        rows.append(_bench_row(m))
            finally:
                tr.close()

            h1_rev = get_verified_revision(OPUS_ZH_EN) if pin_verified else None
            h2_rev = get_verified_revision(OPUS_EN_TR) if pin_verified else None
            op1 = MarianTranslator(OPUS_ZH_EN, device=device, dtype=dtype, revision=h1_rev)
            op2 = MarianTranslator(OPUS_EN_TR, device=device, dtype=dtype, revision=h2_rev)
            try:
                for bs, beams in configs:
                    m = run_translation_job(
                        translator=op1,
                        hop2_translator=op2,
                        input_path=input_path,
                        output_dir=out_root,
                        system_name="opus_pivot",
                        pipeline="pivot",
                        direction="zh2tr",
                        src_lang="zh",
                        pivot_lang="en",
                        tgt_lang="tr",
                        num_beams=beams,
                        batch_size=bs,
                        dataset_id=f"bench_{dtype}_bs{bs}",
                        warmup_batches=1,
                        write_legacy_aliases=False,
                    )
                    rows.append(_bench_row(m))
            finally:
                op1.close()
                op2.close()

    write_json(
        report_out,
        {
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "input_file": _portable_path(input_path),
            "pin_verified_revisions": pin_verified,
            "recommended_official_config": {"precision": "fp32", "batch_size": 8, "warmup_batches": 1},
            "measurements": rows,
        },
    )
    print(f"Benchmark complete: {len(rows)} measurements -> {_portable_path(report_out)}")
    return rows


def _bench_row(m: dict[str, Any]) -> dict[str, Any]:
    lat = m["latency_summary"]
    gpu = m["gpu_memory_mb"] or {}
    trunc = m["truncation_summary"]
    return {
        "system": m["system"],
        "pipeline": m["pipeline"],
        "precision": m["precision"],
        "num_beams": m["decoding"]["num_beams"],
        "batch_size": m["decoding"]["batch_size"],
        "num_inputs": m["num_inputs"],
        "init_time_sec": m["init_time_sec"],
        "warmup_sec": m["warmup_sec"],
        "total_sec": lat["total_sec"],
        "hop1_total_sec": lat.get("hop1_total_sec"),
        "hop2_total_sec": lat.get("hop2_total_sec"),
        "throughput_sent_per_sec": lat["throughput_sentences_per_sec"],
        "amortized_sec_per_sent": lat["amortized_sec_per_sentence"],
        "is_individual_latency": lat["is_individual_sentence_latency"],
        "p50_sec": lat["p50_sec"],
        "p95_sec": lat["p95_sec"],
        "peak_alloc_mb": gpu.get("peak_allocated_mb"),
        "peak_reserved_mb": gpu.get("peak_reserved_mb"),
        "total_vram_mb": gpu.get("total_vram_mb"),
        "input_truncations": trunc["input_truncations"],
        "output_max_token_hits": trunc["output_max_token_hits"],
        "source_copy_flags": m["source_copy_flags"],
        "oom": False,
    }


def _only_missing_artifacts(errs: list[str]) -> bool:
    """True when the predictions file is missing and every other error is a missing git-ignored artefact."""
    return any(e.startswith(MISSING_PREDICTIONS) for e in errs) and all(
        e.startswith((MISSING_PREDICTIONS, MISSING_INTERMEDIATE)) for e in errs
    )


def verify_runs_cmd(
    output_root: Path, allow_mock: bool = False, skip_missing_predictions: bool = False
) -> list[dict[str, Any]]:
    """Verify every run under output_root; exit 2 on any error.

    skip_missing_predictions: a run whose only problems are its absent predictions file and, for a pivot, its absent
    intermediate English file (both git-ignored, so a fresh clone has neither) is reported as skipped instead of
    failed. Every check that does not need those files still runs and still fails the run: genuine completed run, no
    empty outputs, num_outputs == num_inputs, and, where the files are present, the input SHA-256 and record count and
    the intermediate English SHA-256 and count.
    """
    manifests = sorted(output_root.glob("*/*/*/run-manifest.json"))
    if not manifests:
        die(f"No isolated run manifests found under {output_root}", exit_code=2)
    summary: list[dict[str, Any]] = []
    failed: list[str] = []
    skipped = 0
    for mp in manifests:
        m = json.loads(mp.read_text(encoding="utf-8"))
        in_p = Path(m["input_file"])
        if not in_p.exists() and not in_p.is_absolute():
            in_p = REPO_ROOT / in_p
        errs = verify_translation_run(mp.parent, input_path=in_p if in_p.exists() else None, allow_mock=allow_mock)
        if skip_missing_predictions and _only_missing_artifacts(errs):
            skipped += 1
        elif errs:
            failed.append(f"{_portable_path(mp)}: {'; '.join(errs)}")
        summary.append(
            {
                "system": m["system"],
                "dataset_id": m["dataset_id"],
                "direction": m["direction"],
                "pipeline": m["pipeline"],
                "decoding": m["decoding"],
                "precision": m["precision"],
                "model_id": m["model_id"],
                "revision": m["revision"],
                "tokenizer_revision": m["tokenizer_revision"],
                "hop2_model_id": m["hop2_model_id"],
                "hop2_revision": m["hop2_revision"],
                "hop2_tokenizer_revision": m["hop2_tokenizer_revision"],
                "target_token": m["target_token"],
                "input_file": m["input_file"],
                "input_sha256": m["input_sha256"],
                "num_outputs": m["num_outputs"],
                "empty_outputs": m["empty_outputs"],
                "source_copy_flags": m["source_copy_flags"],
                "truncation_summary": m["truncation_summary"],
                "predictions_file": m["predictions_file"],
                "predictions_sha256": m["predictions_sha256"],
                "intermediate_en_file": m["intermediate_en_file"],
                "intermediate_en_sha256": m["intermediate_en_sha256"],
                "manifest_file": m["manifest_file"],
                "run_status": m["run_status"],
                "is_mock": m["is_mock"],
                "verified": len(errs) == 0,
            }
        )
    if failed:
        die("Run verification failed:\n  " + "\n  ".join(failed), exit_code=2)
    note = (f"; skipped {skipped} run(s) whose git-ignored predictions file is not in this checkout "
            "(checks that need the predictions were not run)") if skipped else ""
    print(f"Verified {len(summary) - skipped} isolated translation run(s) under {_portable_path(output_root)} "
          f"(0 errors){note}")
    return summary


def build_handoff_cmd(output_root: Path, handoff_out: Path, allow_mock: bool = False) -> dict[str, Any]:
    runs = verify_runs_cmd(output_root, allow_mock=allow_mock)
    payload: dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "owner": "Omar Alzyod (2409015412, Devinci101)",
        "scope_note": (
            "Permitted team-created diagnostics only (50 primary + 10 reverse). "
            "Diagnostic references are unchecked pending Rasit and external native review; "
            "never pool with FLORES+ devtest. Official FLORES+ runs remain blocked on BLOCKED.md items 4a and 10."
        ),
        "reverse_naming_note": (
            "configs/models.yaml keys the reverse OPUS-MT entry as 'opus_pivot_reverse', while "
            "scripts/03_run_opus_pivot.py and tests/test_translation.py emit system name 'opus_pivot_tr2zh' "
            "(matching 'nllb_direct_tr2zh' and 'nllb_pivot_tr2zh'). Preserved for backward compatibility."
        ),
        "verified_model_revisions": VERIFIED_MODEL_REVISIONS,
        "recommended_official_config": {"precision": "fp32", "batch_size": 8, "warmup_batches": 1, "device": "cuda"},
        "teammate_consumers": {
            "Abdullah (abdu3061, Metrics)": {
                "consumes": "Isolated predictions.jsonl + run-manifest.json SHA-256 hashes",
                "command_note": (
                    "Pass --predictions <isolated_predictions.jsonl> ... to scripts/04_eval_metrics.py "
                    "(use --score-diagnostics for diagnostics; --target-lang zh for tr2zh). "
                    "NOTE: 04_eval_metrics.py rejects two files with the same 'system' field in one call; "
                    "coordinate before comparing beam=1 vs beam=4 of the same system in a single invocation."
                ),
            },
            "Mohamed (mokamaleldin, Judge Council)": {
                "consumes": "Aligned direct + pivot predictions.jsonl and intermediate_en.jsonl joined locally with source/reference on id",
                "target_path": "outputs/judgments/paired_test_300.jsonl (gitignored; built locally, never sent to Gemini for FLORES+)",
            },
            "Rasit (Rxd3, Linguistics & MQM)": {
                "consumes": "diagnostics_primary_50 and diagnostics_reverse_10 direct-vs-pivot predictions.jsonl + intermediate_en.jsonl",
            },
            "Raouf (afel6, Lead / QA)": {
                "consumes": "run-manifest.json files, runs_index.json, model_revisions.json, rtx3060_benchmark_report.json, and this inventory",
            },
        },
        "total_verified_runs": len(runs),
        "runs": runs,
    }
    write_json(handoff_out, payload)
    print(f"Wrote verified handoff inventory ({len(runs)} runs) -> {_portable_path(handoff_out)}")
    return payload


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CH2TR translation verification, benchmark, and handoff tools.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_vm = sub.add_parser("verify-models", help="Verify all 6 HF models, revisions, and vocabularies.")
    p_vm.add_argument("--device", default="cuda")
    p_vm.add_argument("--pin-verified-revisions", action="store_true")
    p_vm.add_argument("--report-out", type=Path, default=None)

    p_sm = sub.add_parser("smoke", help="Run genuine GPU smoke tests across all 8 pipelines.")
    p_sm.add_argument("--device", default="cuda")
    p_sm.add_argument("--limit", type=int, default=4)
    p_sm.add_argument("--pin-verified-revisions", action="store_true")
    p_sm.add_argument("--fwd-input", type=Path, default=DEFAULT_FWD_DIAG)
    p_sm.add_argument("--rev-input", type=Path, default=DEFAULT_REV_DIAG)
    p_sm.add_argument("--report-out", type=Path, default=None)

    p_bm = sub.add_parser("benchmark", help="Run controlled RTX 3060 batch/beam/dtype benchmark.")
    p_bm.add_argument("--device", default="cuda")
    p_bm.add_argument("--input", type=Path, default=DEFAULT_FWD_DIAG)
    p_bm.add_argument("--pin-verified-revisions", action="store_true")
    p_bm.add_argument("--report-out", type=Path, default=REPO_ROOT / "outputs/translations/rtx3060_benchmark_report.json")

    p_vr = sub.add_parser("verify-runs", help="Validate all isolated translation runs under output-dir.")
    p_vr.add_argument("--output-dir", type=Path, default=REPO_ROOT / "outputs/translations")
    p_vr.add_argument("--allow-mock", action="store_true")
    p_vr.add_argument("--skip-missing-predictions", action="store_true",
                      help="Skip (do not fail) runs whose only problems are an absent predictions file and, for a "
                           "pivot, an absent intermediate English file, e.g. on a fresh clone where the "
                           "FLORES+-derived outputs are git-ignored; every other check still runs and still fails "
                           "the run")

    p_bh = sub.add_parser("build-handoff", help="Build portable verified handoff inventory JSON.")
    p_bh.add_argument("--output-dir", type=Path, default=REPO_ROOT / "outputs/translations")
    p_bh.add_argument("--handoff-out", type=Path, default=REPO_ROOT / "outputs/translations/diagnostics_handoff_inventory.json")
    p_bh.add_argument("--allow-mock", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "verify-models":
        verify_models_cmd(args.device, args.pin_verified_revisions, args.report_out)
    elif args.cmd == "smoke":
        smoke_cmd(args.device, args.limit, args.pin_verified_revisions, args.fwd_input, args.rev_input, args.report_out)
    elif args.cmd == "benchmark":
        benchmark_cmd(args.device, args.input, args.pin_verified_revisions, args.report_out)
    elif args.cmd == "verify-runs":
        verify_runs_cmd(args.output_dir, allow_mock=args.allow_mock,
                        skip_missing_predictions=args.skip_missing_predictions)
    elif args.cmd == "build-handoff":
        build_handoff_cmd(args.output_dir, args.handoff_out, allow_mock=args.allow_mock)


if __name__ == "__main__":
    main(sys.argv[1:])
