# CH2TR local GPU benchmark — MOH, 2026-12-10

Host MOH, NVIDIA GeForce RTX 5070 Ti Laptop GPU (12 GB, sm_120), Python 3.12.10, torch 2.14.1+cu130, transformers 4.57.6, sacreBLEU 2.6.0.
Repo afel6/CH2TR @ 6d0ffca (unmodified; repo scripts 02/03/04 only). Settings: fp32, batch 8, warmup 1, max_new_tokens 512,
pinned HF revisions, beam 4 official. Seed: none needed (do_sample=False); bootstrap seed 42, n=3000.
NLLB NTREX runs used `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (allocator only; see logs/oom_diagnosis.md).
Every run: `results/MANIFEST.json` (settings, revisions, timestamps, SHA-256 of inputs, predictions, intermediate English, results).

Note: `04_eval_metrics.py` labels the scored stratum "devtest" (fixed name for non-diagnostic ids); here it is NTREX-128, n=1,997.
NTREX-128 is English-original (zh and tr both translated from English), which structurally favours the pivot (docs/decisions.md).

## 1. NTREX-128 zh→tr, beam 4 (n = 1,997)

| System | BLEU (13a) | chrF++ | sec/sent (amortised) | peak VRAM MB | max-token hits |
|---|---|---|---|---|---|
| nllb_direct | 7.85 | 35.85 | 0.179 | 4,307 | 40 |
| nllb_pivot | 9.20 | 37.46 | 0.260 | 4,569 | 8 |
| m2m100_direct | 8.28 | 36.28 | 0.152 | 2,876 | 0 |
| m2m100_pivot | 7.64 | 35.17 | 0.220 | 2,913 | 0 |
| opus_pivot | 10.48 | 38.88 | 0.101 | 1,526 | 0 |

Paired bootstrap, chrF++ (A − B, 95 % CI): NLLB direct − pivot −1.51 [−1.92, −1.11]; M2M100 direct − pivot +1.11 [+0.82, +1.41];
NLLB pivot − OPUS pivot −1.44 [−1.87, −1.00]; all p < 0.001.

## 2. NLLB beam sweep on NTREX (n = 1,997)

| Beams | direct BLEU | direct chrF++ | direct sec/sent | pivot BLEU | pivot chrF++ | pivot sec/sent | direct − pivot chrF++ [95 % CI] |
|---|---|---|---|---|---|---|---|
| 1 | 6.11 | 33.79 | 0.102 | 8.45 | 36.18 | 0.142 | −2.01 [−2.46, −1.57] |
| 4 | 7.85 | 35.85 | 0.179 | 9.20 | 37.46 | 0.260 | −1.51 [−1.92, −1.11] |
| 8 | 7.91 | 35.89 | 0.323 | 9.13 | 37.39 | 0.367 | −1.34 [−1.74, −0.95] |

## 3. NTREX reverse tr→zh, beam 4 (n = 1,997, `--tokenize zh`)

| System | BLEU (zh) | chrF++ | sec/sent |
|---|---|---|---|
| nllb_direct_tr2zh | 18.82 | 14.43 | 0.112 |
| nllb_pivot_tr2zh | 18.23 | 14.03 | 0.218 |

Direct − pivot chrF++ +0.21 [−0.06, +0.50], p = 0.14 (not significant).

## 4. Diagnostics reproduction (Omar's 13 runs) — provisional, references not yet natively checked

All 13 runs re-run with identical inputs (input SHA-256 match) and pinned revisions (match).
Intermediate English SHA-256: 7/7 pivot runs identical to Omar's. `predictions_sha256`: 0/13 match, because every prediction
row stores `latency_sec`, so that hash changes on every run; final hypotheses cannot be compared without Omar's
(gitignored) predictions.jsonl. Model-load VRAM identical to his report (2354.34 / 1853.97 / 297.58 / 903.86 MiB).

| System | beam 1 BLEU / chrF++ | beam 4 BLEU / chrF++ |
|---|---|---|
| nllb_direct | 10.90 / 38.86 | 12.29 / 43.00 |
| nllb_pivot | 16.99 / 45.29 | 17.49 / 45.88 |
| m2m100_direct | 14.03 / 42.80 | 18.52 / 46.46 |
| m2m100_pivot | 15.05 / 41.28 | 16.12 / 43.55 |
| opus_pivot | 18.72 / 44.45 | 21.42 / 48.26 |

Reverse (10 items, beam 4, zh tokenizer): nllb_direct_tr2zh 36.86 / 26.82; nllb_pivot_tr2zh 35.36 / 26.25; opus_pivot_tr2zh 41.97 / 31.55.
