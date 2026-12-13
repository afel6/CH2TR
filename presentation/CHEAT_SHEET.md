# CH2TR cheat sheet · 14 December 2026

Chinese→Turkish, direct vs English pivot. Beam 4 fixed before any run; same items for every system.

**FLORES+ v5.0 devtest, n = 1,012** (`results/final/report.md:17-23`) and **NTREX-128, n = 1,997, exploratory** (`:134-140`)

| System | BLEU | chrF++ | COMETKiwi | COMET-DA | NTREX BLEU | NTREX chrF++ | NTREX Kiwi | NTREX DA |
|---|---|---|---|---|---|---|---|---|
| OPUS pivot | 14.04 | 43.26 | 0.7800 | 0.8212 | 10.48 | 38.88 | 0.7632 | 0.7858 |
| NLLB pivot | 11.69 | 40.78 | 0.7736 | 0.8149 | 9.20 | 37.46 | 0.7584 | 0.7868 |
| M2M100 direct | 10.95 | 40.04 | 0.7765 | 0.8028 | 8.28 | 36.28 | 0.7588 | 0.7729 |
| NLLB direct | 10.36 | 38.83 | 0.7633 | 0.7972 | 7.85 | 35.85 | 0.7553 | 0.7736 |
| M2M100 pivot | 10.22 | 38.97 | 0.7499 | 0.7855 | 7.64 | 35.17 | 0.7361 | 0.7568 |

COMET and METEOR: no CIs, scored outside the run pipeline, likely out-of-distribution for zh→tr.
NTREX Turkish→Chinese (NLLB only, BLEU `zh`): direct 18.82, pivot 18.23 (`:169-172`).

**Direct vs pivot, sentence-level chrF++ mean difference, 95% CI, paired bootstrap 3,000 resamples, seed 42**

| Comparison | FLORES+ devtest (`:60-62`) | NTREX-128 (`:142-146`, `:174-175`) |
|---|---|---|
| NLLB | pivot − direct +1.87 [+1.32, +2.42] | direct − pivot −1.50 [−1.92, −1.11] |
| M2M100 | direct − pivot +1.04 [+0.59, +1.48] | direct − pivot +1.11 [+0.82, +1.40] |
| OPUS pivot vs NLLB pivot | +2.56 [+1.95, +3.19] | NLLB − OPUS −1.44 [−1.87, −1.00] |
| NLLB Turkish→Chinese | not run | direct − pivot +0.21 [−0.06, +0.50], p = 0.141 |

All other listed differences p < 0.001; Holm over the ten FLORES+ pairs changes no conclusion (`:71-75`).

**Human, 60 FLORES+ pairs, NLLB beam 4, one annotator (Raşit), Turkish only** (`:312-333`): pivot 28, direct 18,
tie 14; sign test on 46 decisive pairs p = 0.18; fluency 3.17 vs 2.85 (descriptive).

**Judge κ, FLORES+ devtest n = 60** (`results/kappa_report.json`; NIM `moonshotai/kimi-k3.1-pro`, temperature 0,
`v1-batch-terse`, one judge, finished 00:13:44 TST 14 Dec, after the 23:00 deadline): human vs final label
**0.2749 [0.1033, 0.4465]**; human vs round 3 (reference-aware) 0.328; swap round 1 vs 2 0.3633 [0.1438, 0.5829];
position flips 14/60; 25/60 need human review; round-1 κ 0.367 (history, `results/kappa_rounds_partial.json`).
Caveats: warning band (< 0.60); one Turkish-only annotator, so a sanity check, not bilingual calibration;
Fleiss' κ n/a (one judge); diagnostics computed, not reported; the judge decides nothing about quality.

**Speed, s/sentence, batch-amortised, `test_300` beam 4, RTX 3060** (`:199-205`): OPUS pivot 0.132 · NLLB direct
0.199 · M2M100 direct 0.223 · M2M100 pivot 0.419 · NLLB pivot 0.461.

**n's and seeds:** dev 997 · devtest 1,012 · `test_300` = 250 devtest + 50 diagnostics · NTREX 1,997 · human
sheet 100 (60 devtest + 40 diagnostics, diagnostics not reported) · judge 100 items × 3 rounds. Seeds: 42
(bootstrap), 20261214 (`test_300` draw; Fleiss bootstrap); 3,000 = resamples. Beam search, `do_sample=False`,
so no sampling seed (`README.md:131`; `docs/judging.md:156`). Verifier: 41 hashed files at the deadline
(`SUBMISSION.md:13`); 43 once the κ files merge.

**Licences** (`NOTICE`): code MIT · FLORES+ CC BY-SA 4.0, gated, never committed · NTREX-128 CC BY-SA 4.0, no
text committed · NLLB CC BY-NC 4.0 · M2M100 MIT · OPUS-MT CC BY 4.0 (en-zh Apache-2.0) · COMET-DA Apache-2.0 ·
COMETKiwi CC BY-NC-SA, gated.

**Five likely questions**

1. *Is pivot better?* Model-dependent: it helped NLLB and hurt M2M100 on both test sets; OPUS-MT pivot was best.
2. *Is the human result significant?* No, p = 0.18 on 46 decisive pairs: a lean, not proof.
3. *Why is κ so low, and does it matter?* One judge, unstable under A/B swap (14/60 flips), compared with
   Turkish-only labels; no system claim rests on it.
4. *Could the English original explain the pivot gain?* Possibly; FLORES+ and NTREX-128 are English-original.
   M2M100 still lost with the pivot on both.
5. *Is FLORES+ text in the repo?* No: ids, hashes and scores only; a test fails on any CJK text that is not
   from our own diagnostics; FLORES+ text never goes to Gemini.
