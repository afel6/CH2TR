# NTREX-128 zh→tr predictions (beam 4): M2M100 and OPUS-MT

Post-deadline addendum (14 December 2026, PR #42); not part of tag `submission-2026-12-14`.

| File | System | Rows | SHA-256 = `predictions_sha256` in `../MANIFEST.json` |
|---|---|---:|---|
| `m2m100_direct_beam4.jsonl` | `facebook/m2m100_418M`, direct | 1,997 | `62042e5b3bcb86b67ec1a2e06a221ce290a90ae350954edc0f843a18d331dedd` |
| `m2m100_pivot_beam4.jsonl` | `facebook/m2m100_418M`, pivot through English | 1,997 | `02fbb0752164e440eaf90482a125aec5d97f9f0aca2f38d127b1322a69e31901` |
| `opus_pivot_beam4.jsonl` | `Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr` | 1,997 | `516176750be5aa7ecc1e9e6ac189821ea1bb3c0ff92b406245e97b921e17866a` |

- **What they are:** the files the 2026-12-10 NTREX-128 runs wrote (`02_run_nllb.py`, `03_run_opus_pivot.py`; settings
  and model revisions in `../MANIFEST.json`), committed byte for byte. Fields: `id`, `system`, `direction`,
  `num_beams`, `hypothesis` (Turkish), `latency_sec`, and for the pivots `intermediate_en` (the English of hop 1).
  No Chinese source or Turkish reference text: those are in `data/ntrex128_zh_tr.jsonl`.
- **Licence:** translations of NTREX-128 (Federmann et al. 2022, CC BY-SA 4.0), shared under the same licence
  (`licenses/CC-BY-SA-4.0.txt`, `NOTICE`). Models: M2M100 418M is MIT; the OPUS-MT models are CC BY 4.0 (`NOTICE`).
  The NLLB-200 predictions (a CC BY-NC 4.0 model) are not committed.
- **Check them:** `python scripts/recompute_ntrex_metrics.py` verifies the three SHA-256 above, re-scores BLEU (`13a`)
  and chrF++ (`word_order=2`) on CPU and compares them with `../metrics/ntrex_zh2tr_beam4.csv`, and on Python 3.12 the
  paired bootstrap with `../metrics/ntrex_zh2tr_beam4_bootstrap.json`. Output on 14 December 2026:
  BLEU 8.2834 / 7.6406 / 10.4813 and chrF++ 36.2811 / 35.1655 / 38.8754 (M2M100 direct / M2M100 pivot / OPUS-MT pivot),
  all equal (`../recompute_m2m100_opus.json`). `.gitattributes` keeps these files byte-exact, and
  `results/addendum_manifest.json` hash-locks them.
