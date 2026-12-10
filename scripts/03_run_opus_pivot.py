#!/usr/bin/env python3
"""Run OPUS-MT two-hop English pivot (zh->en->tr or reverse tr->en->zh)."""

from __future__ import annotations

import argparse
from typing import Any

from ch2tr.translation.base import MockTranslator, resolve_decoding_config, run_translation_job
from ch2tr.translation.nllb import get_verified_revision
from ch2tr.translation.opus import (
    OPUS_EN_TR,
    OPUS_EN_ZH,
    OPUS_EN_ZH_TGT_TOKEN,
    OPUS_TR_EN,
    OPUS_ZH_EN,
    MarianTranslator,
)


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
    parser = argparse.ArgumentParser(description="Run OPUS-MT two-hop English pivot translation.")
    parser.add_argument("--direction", choices=["zh2tr", "tr2zh"], default="zh2tr")
    parser.add_argument("--input", required=True, help="Input JSONL path")
    parser.add_argument("--output-dir", default="outputs/translations")
    parser.add_argument("--preset", choices=["greedy", "beam"], default=None, help="Decoding preset from configs/decoding/presets.json")
    parser.add_argument("--num-beams", type=int, default=None, help="Override beam size (defaults to preset/4)")
    parser.add_argument("--max-new-tokens", type=int, default=None, help="Override max_new_tokens (defaults to preset/512)")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", default=None)
    parser.add_argument("--dtype", choices=["fp32", "fp16"], default="fp32")
    parser.add_argument("--hop1-revision", default=None, help="Explicit HF commit SHA for hop-1 model and tokenizer")
    parser.add_argument("--hop2-revision", default=None, help="Explicit HF commit SHA for hop-2 model and tokenizer")
    parser.add_argument(
        "--pin-verified-revisions",
        action="store_true",
        help="Pin both OPUS-MT hops to their verified CH2TR HF commit SHAs",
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

    if args.direction == "zh2tr":
        hop1_id, hop2_id = OPUS_ZH_EN, OPUS_EN_TR
        hop2_token = None
        src_lang, pivot_lang, tgt_lang = "zh", "en", "tr"
        sys_name = "opus_pivot"
    else:
        hop1_id, hop2_id = OPUS_TR_EN, OPUS_EN_ZH
        hop2_token = OPUS_EN_ZH_TGT_TOKEN  # multi-target en->zh: force Simplified (cmn_Hans)
        src_lang, pivot_lang, tgt_lang = "tr", "en", "zh"
        sys_name = "opus_pivot_tr2zh"

    hop1_rev = args.hop1_revision or (get_verified_revision(hop1_id) if args.pin_verified_revisions else None)
    hop2_rev = args.hop2_revision or (get_verified_revision(hop2_id) if args.pin_verified_revisions else None)

    hop1_kwargs: dict[str, Any] = {}
    hop2_kwargs: dict[str, Any] = {}
    if decoding["max_new_tokens"] != 512:
        hop1_kwargs["max_new_tokens"] = decoding["max_new_tokens"]
        hop2_kwargs["max_new_tokens"] = decoding["max_new_tokens"]
    if args.dtype != "fp32":
        hop1_kwargs["dtype"] = args.dtype
        hop2_kwargs["dtype"] = args.dtype
    if hop1_rev is not None:
        hop1_kwargs["revision"] = hop1_rev
    if hop2_rev is not None:
        hop2_kwargs["revision"] = hop2_rev

    if args.mock:
        hop1: Any = MockTranslator(model_id=hop1_id, revision=hop1_rev or "mock")
        hop2: Any = MockTranslator(model_id=hop2_id, revision=hop2_rev or "mock")
    else:
        hop1 = MarianTranslator(hop1_id, device=args.device, **hop1_kwargs)
        hop2 = MarianTranslator(hop2_id, device=args.device, target_token=hop2_token, **hop2_kwargs)

    try:
        manifest = run_translation_job(
            translator=hop1,
            hop2_translator=hop2,
            input_path=args.input,
            output_dir=args.output_dir,
            system_name=sys_name,
            pipeline="pivot",
            direction=args.direction,
            src_lang=src_lang,
            pivot_lang=pivot_lang,
            tgt_lang=tgt_lang,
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
        for tr in (hop1, hop2):
            closer = getattr(tr, "close", None)
            if callable(closer):
                closer()


if __name__ == "__main__":
    main()
