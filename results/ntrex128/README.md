# NTREX-128 second test set (zh↔tr, n = 1,997)

Results from the full NTREX-128 benchmark plus an independent reproduction of the 50 + 10 diagnostics runs.
Run 2026-12-10 on an RTX 5070 Ti Laptop GPU (sm_120). Code: repo scripts `02_run_nllb.py`, `03_run_opus_pivot.py`, `04_eval_metrics.py`.
Settings: FP32, batch 8, 1 warm-up batch, max_new_tokens 512, beam 4 official (sweep 1/4/8), pinned HF revisions.
Metrics re-scored with `04_eval_metrics.py` from main @ 0fe599a: byte-identical to the original scoring.

| Path | Content |
|---|---|
| `REPORT.md` | All result tables (BLEU, chrF++, timing, VRAM, bootstrap CIs) |
| `MANIFEST.json` | Every run: settings, model revisions, timestamps, SHA-256 of inputs, predictions, intermediate English and result files. `<local_runs>/` marks paths on the run machine |
| `metrics/` | `04_eval_metrics.py` CSVs and paired-bootstrap JSON (n = 3000, seed 42) |
| `diagnostics_provisional/` | Diagnostics reproduction scores. **Provisional**: references not yet natively checked (PROTOCOL v1.1 §7); never pool with NTREX or FLORES+ |
| `diagnostics_repro_vs_omar.json` | Hash comparison with `outputs/translations/diagnostics_handoff_inventory.json` |
| `oom_diagnosis.md` | Why NLLB runs needed `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (allocator only; no output change) |

`MANIFEST.json` `results_sha256` hashes the run machine's CRLF copies; git stores these text files with LF, so recompute after `unix2dos` to compare.
Not included: predictions and intermediate English (gitignored, `outputs/**/*.jsonl`), the NTREX text, raw per-job logs.
`04_eval_metrics.py` labels the scored rows "devtest" (its fixed name for non-diagnostic ids); here they are NTREX-128.
NTREX-128 is English-original, which structurally favours the pivot (`docs/decisions.md`).
