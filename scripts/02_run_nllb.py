#!/usr/bin/env python3
"""Run NLLB-200-distilled-600M or M2M100-418M direct and pivot translations."""

from __future__ import annotations

import argparse
from typing import Any

from ch2tr.translation.base import MockTranslator, resolve_decoding_config, run_translation_job
from ch2tr.translation.nllb import M2M100Translator, NLLBTranslator, get_verified_revision


def _format_summary(sys_name: str, manifest: dict[str, Any]) -> str:
    lat = manifest.get("latency_summary", {})
    trunc = manifest.get("truncation_summary", {})
    gpu = manifest.get("gpu_memory_mb") or {}
    parts = [
        f"[{sys_name}]",
        f"outputs={manifest.get('num_outputs')}",
        f"empty={manifest.get('empty_outputs')}",
        f"src_copy={manifest.get('source_copy_flags', 0)}",
        f"mean_sec={lat.get('mean_sec')}",
    ]
    if "throughput_sentences_per_sec" in lat:
        parts.append(f"sent_per_sec={lat['throughput_sentences_per_sec']}")
    if trunc:
        parts.append(f"in_trunc={trunc.get('input_truncations', 0)}")
        parts.append(f"max_tok_hits={trunc.get('output_max_token_hits', 0)}")
    if gpu.get("peak_allocated_mb") is not None:
        parts.append(f"peak_vram_mb={gpu['peak_allocated_mb']}")
    if manifest.get("manifest_file"):
        parts.append(f"manifest={manifest['manifest_file']}")
    return " ".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NLLB or M2M100 direct/pivot translation.")
    parser.add_argument("--model", choices=["nllb", "m2m100_418M"], default="nllb")
    parser.add_argument("--mode", choices=["direct", "pivot", "both"], default="both")
    parser.add_argument("--direction", choices=["zh2tr", "tr2zh"], default="zh2tr")
    parser.add_argument("--input", required=True, help="Input JSONL path")
    parser.add_argument("--output-dir", default="outputs/translations")
    parser.add_argument("--preset", choices=["greedy", "beam"], default=None, help="Decoding preset from configs/decoding/presets.json")
    parser.add_argument("--num-beams", type=int, default=None, help="Override beam size (defaults to preset/4)")
    parser.add_argument("--max-new-tokens", type=int, default=None, help="Override max_new_tokens (defaults to preset/512)")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", default=None)
    parser.add_argument("--dtype", choices=["fp32", "fp16"], default="fp32")
    parser.add_argument("--revision", default=None, help="Explicit HF commit SHA to load for model and tokenizer")
    parser.add_argument(
        "--pin-verified-revisions",
        action="store_true",
        help="Pin model and tokenizer loading to the verified CH2TR HF commit SHA",
    )
    parser.add_argument("--dataset-name", default=None, help="Explicit dataset identifier for isolated output path")
    parser.add_argument("--run-id", default=None, help="Optional run identifier suffix for disambiguation")
    parser.add_argument("--warmup-batches", type=int, default=0, help="Warm-up batches excluded from timing")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true", help="Overwrite an existing identical run directory")
    parser.add_argument("--no-legacy-aliases", action="store_true", help="Write only isolated run directory files")
    parser.add_argument("--mock", action="store_true", help="Offline deterministic smoke mode")
    args = parser.parse_args()

    decoding = resolve_decoding_config(
        preset=args.preset,
        num_beams=args.num_beams,
        max_new_tokens=args.max_new_tokens,
    )

    if args.model == "nllb":
        model_id = "facebook/nllb-200-distilled-600M"
        # NLLB model codes (NOT FLORES+ dataset configs)
        zh_code, en_code, tr_code = "zho_Hans", "eng_Latn", "tur_Latn"
        prefix = "nllb"
        pinned_rev = args.revision or (get_verified_revision(model_id) if args.pin_verified_revisions else None)
        translator: Any = (
            MockTranslator(model_id=model_id, revision=pinned_rev or "mock")
            if args.mock
            else NLLBTranslator(
                model_id,
                device=args.device,
                max_new_tokens=decoding["max_new_tokens"],
                dtype=args.dtype,
                revision=pinned_rev,
            )
        )
    else:
        model_id = "facebook/m2m100_418M"
        zh_code, en_code, tr_code = "zh", "en", "tr"
        prefix = "m2m100"
        pinned_rev = args.revision or (get_verified_revision(model_id) if args.pin_verified_revisions else None)
        translator = (
            MockTranslator(model_id=model_id, revision=pinned_rev or "mock")
            if args.mock
            else M2M100Translator(
                model_id,
                device=args.device,
                max_new_tokens=decoding["max_new_tokens"],
                dtype=args.dtype,
                revision=pinned_rev,
            )
        )

    src_lang = zh_code if args.direction == "zh2tr" else tr_code
    tgt_lang = tr_code if args.direction == "zh2tr" else zh_code
    dir_suffix = "" if args.direction == "zh2tr" else "_tr2zh"

    modes = ["direct", "pivot"] if args.mode == "both" else [args.mode]
    try:
        for mode in modes:
            sys_name = f"{prefix}_{mode}{dir_suffix}"
            manifest = run_translation_job(
                translator=translator,
                input_path=args.input,
                output_dir=args.output_dir,
                system_name=sys_name,
                pipeline=mode,
                direction=args.direction,
                src_lang=src_lang,
                tgt_lang=tgt_lang,
                pivot_lang=en_code if mode == "pivot" else None,
                num_beams=decoding["num_beams"],
                max_new_tokens=decoding["max_new_tokens"],
                preset=decoding["preset"],
                batch_size=args.batch_size,
                limit=args.limit,
                dataset_id=args.dataset_name,
                run_id=args.run_id,
                warmup_batches=args.warmup_batches,
                overwrite=args.overwrite,
                write_legacy_aliases=not args.no_legacy_aliases,
            )
            print(_format_summary(sys_name, manifest))
    finally:
        closer = getattr(translator, "close", None)
        if callable(closer):
            closer()


if __name__ == "__main__":
    main()
