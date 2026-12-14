# CH2TR local GPU benchmark — MOH, 2026-12-10

Host MOH, NVIDIA GeForce RTX 5070 Ti Laptop GPU (12 GB, sm_120), Python 3.12.10, torch 2.14.1+cu130, transformers 4.57.6, sacreBLEU 2.6.0.
Repo afel6/CH2TR @ 6d0ffca (unmodified; repo scripts 02/03/04 only). Settings: fp32, batch 8, warmup 1, max_new_tokens 512,
pinned HF revisions, beam 4 fixed before any run ([PROTOCOL §4](../../experiments/PROTOCOL.md)). Seed: none needed
(do_sample=False); bootstrap seed 42, n=3000.
NLLB NTREX runs used `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (allocator only; see
[`results/ntrex128/oom_diagnosis.md`](oom_diagnosis.md)).
Every run: [`results/ntrex128/MANIFEST.json`](MANIFEST.json) (settings, revisions, timestamps, SHA-256 of inputs, predictions,
intermediate English, results). Its `results/REPORT.md` hash was recomputed for this edited report on 13 Dec 2026, and the
entries for the removed diagnostics CSVs were dropped; [README.md](README.md) explains how to reproduce the hashes.

Note: `04_eval_metrics.py` labels the scored stratum "devtest" (fixed name for non-diagnostic ids); here it is NTREX-128, n=1,997.
NTREX-128 is English-original (zh and tr both translated from English), which structurally favours the pivot (docs/decisions.md).
Data: NTREX-128 (Microsoft), CC BY-SA 4.0; the Chinese and Turkish files are committed unmodified in [`data/ntrex_raw/`](../../data/ntrex_raw/README.md), and the run input built from them in `data/ntrex128_zh_tr.jsonl` (licence and citation in [README.md](README.md)).

**Exploratory:** the NLLB beam sweep (section 2), the tr→zh runs (section 3) and every COMET row outside zh→tr beam 4
(section 4) are exploratory.

## 1. NTREX-128 zh→tr, beam 4 (n = 1,997)

| System | BLEU (13a) | chrF++ | sec/sent (amortised) | peak VRAM MB | max-token hits |
|---|---|---|---|---|---|
| nllb_direct | 7.85 | 35.85 | 0.179 | 4,307 | 40 |
| nllb_pivot | 9.20 | 37.46 | 0.260 | 4,569 | 8 |
| m2m100_direct | 8.28 | 36.28 | 0.152 | 2,876 | 0 |
| m2m100_pivot | 7.64 | 35.17 | 0.220 | 2,913 | 0 |
| opus_pivot | 10.48 | 38.88 | 0.101 | 1,526 | 0 |

Sentence-level chrF++ mean difference, paired bootstrap (3,000 resamples, seed 42), A − B with 95 % CI:
NLLB direct − pivot −1.50 [−1.92, −1.11]; M2M100 direct − pivot +1.11 [+0.82, +1.40];
NLLB pivot − OPUS pivot −1.44 [−1.87, −1.00]; all p < 0.001.
This is the mean of per-sentence chrF++ differences, not the difference between the corpus chrF++ scores in the table
(NLLB direct − pivot: −1.61 corpus, −1.50 sentence-level).

## 2. NLLB beam sweep on NTREX (n = 1,997): EXPLORATORY

Beam 4 was fixed before any run ([PROTOCOL §4](../../experiments/PROTOCOL.md)). This sweep shows how the scores
move with the beam width; it does not select a beam.

| Beams | direct BLEU | direct chrF++ | direct sec/sent | pivot BLEU | pivot chrF++ | pivot sec/sent | direct − pivot, sentence-level chrF++ mean difference [95 % CI] |
|---|---|---|---|---|---|---|---|
| 1 | 6.11 | 33.79 | 0.102 | 8.45 | 36.18 | 0.142 | −2.01 [−2.46, −1.57] |
| 4 | 7.85 | 35.85 | 0.179 | 9.20 | 37.46 | 0.260 | −1.50 [−1.92, −1.11] |
| 8 | 7.91 | 35.89 | 0.323 | 9.13 | 37.39 | 0.367 | −1.34 [−1.74, −0.95] |

Between beam widths (sentence-level chrF++ mean difference, same paired bootstrap, A − B): beam 1 − beam 4 is −1.90 [−2.23, −1.56] for direct and −1.39 [−1.70, −1.08]
for pivot (both p < 0.001); beam 4 − beam 8 is −0.20 [−0.41, +0.01], p = 0.07, for direct and −0.04 [−0.22, +0.13],
p = 0.67, for pivot (neither significant).

## 3. NTREX reverse tr→zh, beam 4 (n = 1,997, `--tokenize zh`): EXPLORATORY

NLLB only: no OPUS-MT or M2M100 reverse run on NTREX.

| System | BLEU (zh) | chrF++ | sec/sent |
|---|---|---|---|
| nllb_direct_tr2zh | 18.82 | 14.43 | 0.112 |
| nllb_pivot_tr2zh | 18.23 | 14.03 | 0.218 |

Direct − pivot, sentence-level chrF++ mean difference (paired bootstrap, 3,000 resamples, seed 42):
+0.21 [−0.06, +0.50], p = 0.14 (not significant).

chrF++ on Chinese: the chrF++ column is sacreBLEU `CHRF(word_order=2)` with default settings, the same as for Turkish
(`src/ch2tr/evaluation/metrics.py:48` and `:70`). Its word n-grams are split on spaces, and Chinese is written without
spaces, so word unigram and bigram matches are near zero and pull the score down (chrF++ 14.43 against BLEU 18.82).
Its character n-grams still apply, but no character-only chrF was computed, and the significance test above uses this
chrF++. For tr→zh, read BLEU with `--tokenize zh` first.
The nllb_direct_tr2zh timing comes from the later of two runs with identical output (see [README.md](README.md)).

## 4. COMETKiwi and COMET-DA on NTREX (11 runs, supplementary, no CIs)

| Run | COMETKiwi | COMET-DA |
|---|---|---|
| nllb_direct, beam 4 | 0.7553 | 0.7736 |
| nllb_pivot, beam 4 | 0.7584 | 0.7868 |
| m2m100_direct, beam 4 | 0.7588 | 0.7729 |
| m2m100_pivot, beam 4 | 0.7361 | 0.7568 |
| opus_pivot, beam 4 | 0.7632 | 0.7858 |
| nllb_direct, beam 1 (exploratory) | 0.7107 | 0.7411 |
| nllb_direct, beam 8 (exploratory) | 0.7585 | 0.7750 |
| nllb_pivot, beam 1 (exploratory) | 0.7350 | 0.7701 |
| nllb_pivot, beam 8 (exploratory) | 0.7603 | 0.7873 |
| nllb_direct_tr2zh, beam 4 (exploratory) | 0.7265 | 0.7473 |
| nllb_pivot_tr2zh, beam 4 (exploratory) | 0.7202 | 0.7452 |

Source: [`comet_metrics/ntrex128_all_systems_comet.csv`](comet_metrics/ntrex128_all_systems_comet.csv) and one CSV per
run in [`comet_metrics/per_run/`](comet_metrics/per_run/).

- **What they measure.** COMETKiwi (column `cometkiwi_da`) is reference-free quality estimation: it scores each
  translation from the source sentence alone. COMET-DA (column `comet_da_ood`) is reference-based: it compares each
  translation with the NTREX reference. Each value is the system score over the 1,997 sentences.
- **Checkpoints.** The CSVs record no checkpoint ID. `scripts/04_eval_metrics.py:188-191` fills these two columns from
  `Unbabel/wmt22-cometkiwi-da` and `Unbabel/wmt22-comet-da`, the IDs in `configs/evaluation/metrics.json`.
- **Who ran it.** Scored by Abdullah Gamal (`abdu3061`; COMETKiwi is gated and runs under his Hugging Face login,
  `BLOCKED.md` item 4b) and added in commit `fb6918e` by `afel6`. The CSVs record Python 3.12.3 and sacreBLEU 2.6.0
  (the BLEU and chrF++ run on MOH used Python 3.12.10); the BLEU and chrF++ values they repeat match `metrics/` for all
  11 runs.
- **No confidence intervals.** No COMET bootstrap file is committed, so no COMET difference here is tested for
  significance.
- **Not validated for this pair.** Neither checkpoint has been validated for Chinese and Turkish in either direction:
  the model cards do not list training pairs, and `configs/evaluation/metrics.json` treats zh-tr as likely out of
  distribution, which the column name `comet_da_ood` marks. Read these scores as a rough signal.
- **Ranking.** At beam 4, OPUS-MT pivot leads BLEU, chrF++ and COMETKiwi, but on COMET-DA NLLB pivot (0.7868) is just
  above OPUS-MT pivot (0.7858). The gap is 0.001, with no CI.

## 5. Diagnostics reproduction check (Omar's 13 runs, hashes only)

No diagnostics scores are reported: the team decided on 12 Dec 2026 to report no diagnostic-suite results while
its references await a native-speaker review. This section checks reproducibility only; the comparison is in
`diagnostics_repro_vs_omar.json`.

All 13 runs re-run with identical inputs (input SHA-256 match) and pinned revisions (match).
Intermediate English SHA-256: 8/8 pivot runs identical to Omar's (the 5 direct runs have none; their `true` in the JSON is vacuous). `predictions_sha256`: 0/13 match, because every prediction
row stores `latency_sec`, so that hash changes on every run; final hypotheses cannot be compared without Omar's
(gitignored) predictions.jsonl. Model-load VRAM identical to his report (2354.34 / 1853.97 / 297.58 / 903.86 MiB).
