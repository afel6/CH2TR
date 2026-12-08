#!/usr/bin/env python3
"""Run NLLB-200-distilled-600M or M2M100-418M direct and pivot translations."""

from __future__ import annotations

import argparse

from ch2tr.translation.base import MockTranslator, run_translation_job
from ch2tr.translation.nllb import M2M100Translator, NLLBTranslator


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NLLB or M2M100 direct/pivot translation.")
    parser.add_argument("--model", choices=["nllb", "m2m100_418M"], default="nllb")
    parser.add_argument("--mode", choices=["direct", "pivot", "both"], default="both")
    parser.add_argument("--direction", choices=["zh2tr", "tr2zh"], default="zh2tr")
    parser.add_argument("--input", required=True, help="Input JSONL path")
    parser.add_argument("--output-dir", default="outputs/translations")
    parser.add_argument("--num-beams", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--mock", action="store_true", help="Offline deterministic smoke mode")
    args = parser.parse_args()

    if args.model == "nllb":
        model_id = "facebook/nllb-200-distilled-600M"
        # NLLB model codes (NOT FLORES+ dataset configs)
        zh_code, en_code, tr_code = "zho_Hans", "eng_Latn", "tur_Latn"
        prefix = "nllb"
        translator = MockTranslator(model_id=model_id) if args.mock else NLLBTranslator(model_id, device=args.device)
    else:
        model_id = "facebook/m2m100_418M"
        zh_code, en_code, tr_code = "zh", "en", "tr"
        prefix = "m2m100"
        translator = MockTranslator(model_id=model_id) if args.mock else M2M100Translator(model_id, device=args.device)

    src_lang = zh_code if args.direction == "zh2tr" else tr_code
    tgt_lang = tr_code if args.direction == "zh2tr" else zh_code
    dir_suffix = "" if args.direction == "zh2tr" else "_tr2zh"

    modes = ["direct", "pivot"] if args.mode == "both" else [args.mode]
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
            num_beams=args.num_beams,
            batch_size=args.batch_size,
            limit=args.limit,
        )
        print(
            f"[{sys_name}] outputs={manifest['num_outputs']} empty={manifest['empty_outputs']} "
            f"mean_sec={manifest['latency_summary']['mean_sec']}"
        )


if __name__ == "__main__":
    main()
