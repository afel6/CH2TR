#!/usr/bin/env python3
"""Run OPUS-MT two-hop English pivot (zh->en->tr or reverse tr->en->zh)."""

from __future__ import annotations

import argparse

from ch2tr.translation.base import MockTranslator, run_translation_job
from ch2tr.translation.opus import (
    OPUS_EN_TR,
    OPUS_EN_ZH,
    OPUS_EN_ZH_TGT_TOKEN,
    OPUS_TR_EN,
    OPUS_ZH_EN,
    MarianTranslator,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OPUS-MT two-hop English pivot translation.")
    parser.add_argument("--direction", choices=["zh2tr", "tr2zh"], default="zh2tr")
    parser.add_argument("--input", required=True, help="Input JSONL path")
    parser.add_argument("--output-dir", default="outputs/translations")
    parser.add_argument("--num-beams", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--mock", action="store_true", help="Offline deterministic smoke mode")
    args = parser.parse_args()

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

    if args.mock:
        hop1 = MockTranslator(model_id=hop1_id)
        hop2 = MockTranslator(model_id=hop2_id)
    else:
        hop1 = MarianTranslator(hop1_id, device=args.device)
        hop2 = MarianTranslator(hop2_id, device=args.device, target_token=hop2_token)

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
