# CH2TR cheat sheet · 14 December 2026

Chinese→Turkish, direct vs English pivot. Beam 4 fixed before any run; same items for every system.
Talk (`presentation/SLIDE_OUTLINE.md:9-13`): Raouf 1 (20 s), 2 (30 s), "Raşit?" at 0:50; Raşit 3 (25 s), 4 (20 s), 5 (25 s).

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

**Direct vs pivot, sentence-level chrF++ mean difference, 95% CI, paired bootstrap 3,000 resamples, seed 42.**
The slides say pivot − direct: NLLB +1.87, M2M100 −1.04; NTREX NLLB +1.50, M2M100 −1.11; tr→zh −0.21.

| Comparison | FLORES+ devtest (`:60-62`) | NTREX-128 (`:142-146`, `:174-175`) |
|---|---|---|
| NLLB | pivot − direct +1.87 [+1.32, +2.42] | direct − pivot −1.50 [−1.92, −1.11] |
| M2M100 | direct − pivot +1.04 [+0.59, +1.48] | direct − pivot +1.11 [+0.82, +1.40] |
| OPUS pivot vs NLLB pivot | +2.56 [+1.95, +3.19] | NLLB − OPUS −1.44 [−1.87, −1.00] |
| NLLB Turkish→Chinese | not run | direct − pivot +0.21 [−0.06, +0.50], p = 0.141 |

All other listed differences p < 0.001; Holm over the ten FLORES+ pairs changes no conclusion (`:71-75`).

**Human, 60 FLORES+ pairs, NLLB beam 4, one annotator (Raşit), Turkish only** (`:312-333`): pivot 28, direct 18,
tie 14; sign test on 46 decisive pairs p = 0.18; fluency 3.17 vs 2.85 (descriptive).

**Judge κ, FLORES+ devtest, n = 60** (`results/kappa_report.json`; NIM `moonshotai/kimi-k3.1-pro`, temperature 0,
`v1-batch-terse`, one judge, all three rounds at 00:13:44 TST on 14 December, after the 23:00 deadline): the κ
between the human labels and the judge's final label **0.2749 [0.1033, 0.4465]** (slide: 0.275, 0.10–0.45);
human vs round 3 0.328; swap round 1 vs 2 0.3633 [0.1438, 0.5829]; position flips 14/60; 25/60 need human review;
round 1 alone 0.3668. Council (Fleiss') κ `null`: one judge. Caveats: warning band (< 0.60); one Turkish-only
annotator, so a sanity check, not bilingual calibration; diagnostics not reported; no result rests on a judge.
**Exploratory, round 1, post-deadline** (`results/kappa_inter_judge_exploratory.json`): human vs blinded Claude
(`claude-opus-5-5` subagents, same family as our coding assistant) 0.425 [0.2405, 0.6095]; NIM vs Claude 0.3896.
`minimax-m3.1-flash`, resumed to all three rounds (`results/third_judge_exploratory.md:183-216`): κ between the human
labels and its final label 0.2199 [0.0413, 0.3984]; swap κ 0.6501, flips 5/60; round 1 vs Claude 0.6226, vs kimi 0.373.
Free NIM attempts stopped early by our script still wrote 20, 5, 15, 55 and 20 round-1 rows; no κ from a partial round.

**Speed, s/sentence, batch-amortised, `test_300` beam 4, RTX 3060** (`:199-205`): OPUS pivot 0.132 · NLLB direct
0.199 · M2M100 direct 0.223 · M2M100 pivot 0.419 · NLLB pivot 0.461.

**n's and seeds:** dev 997 · devtest 1,012 · `test_300` = 250 devtest + 50 diagnostics · NTREX 1,997 · human
sheet 100 (60 devtest + 40 diagnostics, diagnostics not reported) · judge 100 items × 3 rounds. Seeds: 42
(bootstrap), 20261214 (`test_300` draw; Fleiss bootstrap); 3,000 = resamples. Beam search, `do_sample=False`,
so no sampling seed (`README.md:132`; `docs/judging.md:169`). Verifier: 43 hashed files (`SUBMISSION.md:13`).
Graded commit: deadline `main` `f0ab93c`.

**Licences** (`NOTICE`): code MIT · FLORES+ CC BY-SA 4.0, gated, never committed · NTREX-128 CC BY-SA 4.0, no
text committed · NLLB CC BY-NC 4.0 · M2M100 MIT · OPUS-MT CC BY 4.0 (en-zh Apache-2.0) · COMET-DA Apache-2.0 ·
COMETKiwi CC BY-NC-SA, gated.

**Five likely questions** (the first three close `presentation/SPEAKER_SCRIPT.md:29-33`)

1. *Can you trust the LLM judge?* Not yet: κ 0.275 against one Turkish-only annotator, 14 of 60 verdicts
   changed when A and B were swapped, so no result rests on it; the exploratory judges change nothing.
2. *Is the human preference significant?* No, p = 0.18 on 46 decisive pairs, one annotator, English-original
   test set: a lean, not proof.
3. *Where is the pre-registered council κ?* Fleiss' κ needs two judges; only NIM ran, so it is `null`.
4. *Is pivot better?* Model-dependent: it helped NLLB and hurt M2M100 on both test sets; OPUS-MT pivot was best.
5. *Is FLORES+ text in the repo?* No: ids, hashes and scores only; a test fails on any CJK text that is not
   from our own diagnostics; FLORES+ text never goes to Gemini.
