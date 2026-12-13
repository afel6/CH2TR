# NLLB CUDA OOM on NTREX-128 (MOH, RTX 5070 Ti Laptop 12 GB) — 2026-12-10

**Symptom.** `ntrex_nllb_zh2tr_b4`, `ntrex_nllb_zh2tr_b8`, `ntrex_nllb_tr2zh_b4` exited 1 with
`torch.AcceleratorError: CUDA error: out of memory` raised inside `generate()` → `_beam_search`.
M2M100 (beam 4), OPUS-MT (beam 4) and NLLB greedy finished on the same input.

**Reproduction.** A local probe script, not committed (repo `NLLBTranslator`, pinned revision, fp32):
- beam 8, batch 8 on NTREX: batch 0 peak 3,316 MiB, then OOM on batch 1 (`ntrex_0009..ntrex_0016`, max 61 input tokens).
- Same 8 sentences alone: OOM again (deterministic). A second attempt hung at 0 % GPU with 11.9 GB VRAM
  and 12 GB host RAM (WDDM shared-memory spill); process killed.

**Cause.** CPU, beam 8, one sentence at a time: `ntrex_0010` decodes 422 tokens (the hypothesis for `ntrex_0010` falls into
a repetition loop), `ntrex_0012` 168 tokens. With beam 8 × batch 8 = 64 hypotheses growing a KV
cache for ~420 steps, beam search reallocates/reorders the cache every step and the default CUDA
caching allocator fragments past 12 GB. Not a real working-set limit.

**Fix (allocator only, no decoding change).** `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`:
the same batch completes, peak 5,665 MiB, same 422-token output length as CPU.
Decoding settings unchanged: fp32, batch 8, warmup 1, beams as planned, max_new_tokens 512, pinned revisions.

**Consistency.** NLLB greedy was re-run with the same allocator so the beam 1/4/8 timings share one
setting. M2M100 and OPUS-MT ran with the default allocator (allocator does not change outputs).
