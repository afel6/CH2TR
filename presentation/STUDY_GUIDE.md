# CH2TR presentation study guide

**For Raouf (`afel6`) and Raşit İsaoğlu (`Rxd3`) · Monday, 14 December 2026 · two minutes, five slides**

Companions: [one-page cheat sheet](CHEAT_SHEET.md) and [questions a professor may ask](PROFESSOR_QA.md)
(question ids such as K3 below point there). Paths are repository paths; `file:12` means line 12.

**Status of this guide (read first).**

- It follows `presentation/SPEAKER_SCRIPT.md` and `presentation/SLIDE_OUTLINE.md` as committed at
  `0f7e4b3`. The timed script is being revised on 14 December; this guide will be aligned after that merge.
  Until then, where the script and this guide differ, say what the script says.
- The judge κ changed overnight. Committed `main` reports the round-1 κ 0.367 (first post-deadline addendum,
  `results/kappa_rounds_partial.json`). The complete three-round run finished at 00:13:44 TST on
  14 December; its figures (human vs final label κ 0.2749) are in `results/kappa_report.json` and the
  `docs/decisions.md` entry "2026-12-14 (after the deadline): complete three-round single-judge κ, second
  addendum", from the `feat/council-kappa` branch, merging to `main` on 14 December. Use the number the
  revised script uses, and know both (K3).
- An exploratory blinded Claude-subagent judge may be added on 14 December; see the docs if it is there.
  This guide gives no numbers for it.

## 1. Who owns what

**Choice: one guide with the parts separated, not two files.** The repository shows that your parts differ
(table below), but the talk is two minutes long and either of you may have to answer any number when the
other freezes. Two files would copy the same numbers twice and drift apart; one file keeps one source for
each number and marks whose part each slide and each question group is.

| Area | Who did it | Who answers in Q&A | Evidence |
|---|---|---|---|
| Research question, protocol, repository, CI, verifier | Raouf (Lead, Integration & QA) | Raouf | `TEAM_TASKS.md:10`; `contributions/Abdalraouf_Alkabir_2309015482_afel6.md:17-19` |
| Final report and README results | Raouf | Raouf | Raouf's record `:22`, `:27` |
| Translation runs (34 runs including one reproduction, RTX 3060) | Omar Alzyod | Raouf | `contributions/OMAR_ALZYOD_2409015412_Devinci101.md:58-68`; `results/final/report.md:191-193` |
| METEOR, COMETKiwi, COMET-DA | Abdullah Gamal (PR #18) | Raouf | `results/final/report.md:25-29` |
| FLORES+ access, splits, leakage audit | Almutesim Alakili (PR #5) | Raouf | `docs/decisions.md:79-81`; `SUBMISSION.md:21` |
| NTREX-128 second test set | Raouf (PR #9) | Raouf | Raouf's record `:31`, `:41` |
| Judge council code and κ statistics | Mohamed Kamaleldin Eliwa (PR #10) | Raouf | `TEAM_TASKS.md:14`; Mohamed's record |
| Live NIM judge run and κ | Raouf | Raouf | `TEAM_TASKS.md:26`; `docs/decisions.md:163-174` |
| 100 blind human labels | Raşit | Raşit | `contributions/Rasit_Isaoglu_2309015397_Rxd3.md:19`; `results/final/report.md:250-252` |
| Unblinding by exact text match | Raouf (tool-assisted, Claude); Raşit saw neither key nor mapping | Raouf | Raouf's record `:36`; `results/final/report.md:295-298` |
| Diagnostics, MQM table, spot check, contrast cases | Raşit | Raşit | Raşit's record `:20-23` |
| Deck, slide outline, speaker script | Raşit (PRs #15, #16) | Raşit | Raşit's record `:24`; `SUBMISSION.md:23` |

**Speaking split (suggested; the repository assigns no slide to anyone).** One hard constraint: slide 3
says "I judged 60 pairs blind" (`presentation/SPEAKER_SCRIPT.md:17`), so Raşit speaks slide 3, or the line is
reworded. Suggested, with one handover at 0:50:

- **Raouf, slides 1–2 (0:00–0:50):** the question and the scores he integrated into the report, NTREX-128
  included (his run).
- **Raşit, slides 3–5 (0:50–2:00):** his human evaluation, the problems slide, and the close, whose example
  (`diag_31`) comes from his MQM table.

**Q&A split.** Raouf: Methodology, Baselines and fairness, LLM judge and κ, Data, NTREX-128,
Reproducibility, Statistics, Team. Raşit: Human evaluation, the Turkish and diagnostic examples, the deck.
Both: Limitations, Ethics, What next.

## 2. The talk, slide by slide

Each slide: what to say (the script line), why it matters, the numbers to know cold with their source,
and the follow-ups to expect.

### Slide 1 · Chinese → Turkish: straight, or through English? · 0:00–0:20 · Raouf (suggested)

**Say:** `presentation/SPEAKER_SCRIPT.md:9`. Who needs the pair, the question, and the design: both routes,
same model, same sentences.

**Why it matters:** direct Chinese–Turkish data is scarce, so English pivoting is the default; the
controlled test is whether the detour costs quality when the weights are held fixed.

| Number | Meaning | Source |
|---|---|---|
| 1,012 | FLORES+ v5.0 devtest sentences, the headline test set | `experiments/PROTOCOL.md:24` |
| 600M | NLLB-200 distilled 600M, same weights for both routes | `experiments/PROTOCOL.md:13-14` |
| 418M | M2M100, same weights for both routes | `experiments/PROTOCOL.md:15-16` |
| 4 | beam width, fixed before any run | `experiments/PROTOCOL.md:30`; `docs/decisions.md:133` |
| 5 | systems: NLLB and M2M100 direct and pivot, OPUS-MT pivot | `results/final/report.md:17-23` |

**Follow-ups:** M1, M2, B1, B3.

### Slide 2 · Pivot helped NLLB, hurt M2M100 · 0:20–0:50 · Raouf (suggested)

**Say:** `presentation/SPEAKER_SCRIPT.md:13`. BLEU is the floor; the pivot effect depends on the model;
the confidence intervals exclude zero; NTREX-128 agrees; Turkish→Chinese has no clear winner.

**Why it matters:** this is the main finding. "Pivot is better" is model-dependent, not a rule.

| Number | Meaning | Source |
|---|---|---|
| BLEU 10.36 → 11.69 | NLLB direct → pivot (script rounds to 10.4 → 11.7) | `results/final/report.md:20-22` |
| BLEU 10.95 → 10.22 | M2M100 direct → pivot (script: 11 → 10.2) | `results/final/report.md:21-23` |
| BLEU 14.04, chrF++ 43.26 | OPUS-MT pivot, best on all five metrics | `results/final/report.md:19` |
| +1.87 [+1.32, +2.42] | NLLB pivot − direct, sentence-level chrF++, 95% CI, p < 0.001 | `results/final/report.md:60` |
| +1.04 [+0.59, +1.48] | M2M100 direct − pivot, same test, p < 0.001 | `results/final/report.md:61` |
| −1.50 [−1.92, −1.11] | NTREX-128 NLLB direct − pivot (pivot better) | `results/final/report.md:144` |
| +1.11 [+0.82, +1.40] | NTREX-128 M2M100 direct − pivot (direct better) | `results/final/report.md:145` |
| +0.21 [−0.06, +0.50], p = 0.141 | NTREX-128 Turkish→Chinese, NLLB direct − pivot: no clear winner. The deck shows the same result as pivot − direct, −0.21 [−0.50, +0.06] | `results/final/report.md:174-175`; `presentation/SLIDE_OUTLINE.md:8` |

**Follow-ups:** B2, B6, B7, S1, S2, N2, N3.

### Slide 3 · Beyond BLEU: a blind human check · 0:50–1:12 · Raşit

**Say:** `presentation/SPEAKER_SCRIPT.md:17`. Sixty blind pairs, pivot preferred but not significantly;
then the LLM judge and its κ, with the Turkish-only caveat. The κ sentence is the part being revised.

**Why it matters:** metrics can mislead, so a human check is required; the honest reading is "a lean, not
proof", and the judge is a sanity check only.

| Number | Meaning | Source |
|---|---|---|
| 28 / 18 / 14 | pivot preferred / direct preferred / tie, 60 FLORES+ devtest pairs, NLLB beam 4 | `results/final/report.md:312-317` |
| p = 0.18 (0.1839) | exact two-sided sign test on the 46 decisive pairs | `results/final/report.md:329-330` |
| 3.17 vs 2.85 | mean Turkish fluency (1–5), pivot vs direct; descriptive, no test | `results/final/report.md:319-322` |
| 0.367 [0.171, 0.563] | κ, human vs judge round 1 only, n = 60 (in the committed script) | `results/final/report.md:361-362`; `results/kappa_rounds_partial.json` |
| 0.2749 [0.1033, 0.4465] | κ, human vs the judge's final label (rounds 1 and 2), n = 60, po 0.4667 | `results/kappa_report.json` (`human_vs_llm_kappa`) |
| 0.3633 [0.1438, 0.5829] | swap-remapped κ, judge round 1 vs round 2 | `results/kappa_report.json` (`swap_kappa_detail`) |
| 14 of 60 | position flips between round 1 and round 2 | `results/kappa_report.json` (`position_flip_per_vote`) |
| 25 of 60 | items needing human review | `results/kappa_report.json` (`needs_human_review_per_item`) |

Every κ here is in the McHugh warning band (< 0.60). The judge is `moonshotai/kimi-k3.1-pro` on the NVIDIA
NIM free tier, temperature 0, prompt `v1-batch-terse`, one judge, finished after the 23:00 deadline.

**Follow-ups:** H1–H7, K1–K13.

### Slide 4 · Problems we hit, and what we did · 1:12–1:36 · Raşit (suggested)

**Say:** `presentation/SPEAKER_SCRIPT.md:21`. Four problems and the fix for each.

**Why it matters:** each problem would have silently corrupted a result; the fixes are checks in code, not
promises.

| Fact | Meaning | Source |
|---|---|---|
| `cmn_Hans` vs `zho_Hans` | FLORES+ code vs NLLB code for Simplified Chinese; loading FLORES+ with `zho_Hans` fails | `docs/decisions.md:23-25` |
| 0.00 vs 100.0 | BLEU of identical Chinese text with the `13a` tokeniser vs `--tokenize zh` (sacreBLEU 2.6.0) | `README.md:104`; `tests/test_evaluation.py:28-34` |
| 99 of 100 | rows matched exactly one item in one orientation; 0 unmatched, 0 ambiguous | `results/final/report.md:288-289` |
| 1 | diagnostic row with byte-identical candidates, labelled `TIE`; orientation unknown, nothing guessed | `results/final/report.md:291-295` |
| 30 / 30 | devtest rows with A = direct / A = pivot after the rebuild, as designed | `results/final/report.md:289-291` |

**Follow-ups:** M4, M5, H6, H4.

### Slide 5 · English is a detour, not a rule · 1:36–2:00 · Raşit (suggested)

**Say:** `presentation/SPEAKER_SCRIPT.md:25`. The takeaway, the fluent-but-wrong example, the limits.

**Why it matters:** it states the claim at its true size and names the limits before the professor does.

| Fact | Meaning | Source |
|---|---|---|
| 0.132 s | OPUS-MT pivot seconds per sentence (batch-amortised), the fastest of the five | `results/final/report.md:199-205` |
| `diag_31` | NLLB pivot: "table" appears in the English hop and is carried into Turkish (hop-1 error); a team diagnostic, so it may be quoted | `analysis/mqm_error_table.md:132`, `:176` |
| English-original | FLORES+ and NTREX-128 were translated mainly from English, which may favour the pivot | `docs/decisions.md:46-49`; `README.md:239` |

**Follow-ups:** M6, M7, L1, L2, T1.

## 3. Terms to explain in one sentence

- **Pivot:** translate Chinese → English, then English → Turkish; English is never the source or final
  target (`experiments/PROTOCOL.md:7`).
- **chrF++:** an F-score over character n-grams plus word n-grams (`word_order=2`), so it gives partial
  credit for Turkish suffixes that BLEU counts as wrong words (`experiments/PROTOCOL.md:36`; `README.md:14`).
- **COMETKiwi / COMET-DA:** neural metrics, reference-free and reference-based; both treated as likely
  out-of-distribution for Chinese→Turkish, and without CIs here (`results/final/report.md:406-410`).
- **Paired bootstrap:** resample the same 1,012 sentences 3,000 times for both systems and read the 95%
  interval of the mean per-sentence difference (`results/final/report.md:52-56`).
- **Sign test:** drop ties, count wins, ask how likely that split is under a fair coin (p = 0.18 for 28 vs 18).
- **Cohen's κ:** agreement between two raters corrected for chance agreement; 0 is chance, 1 is perfect.
- **Swap-remapped κ:** the judge sees A/B in one order (round 1) and swapped (round 2); labels are mapped
  back to systems first, then compared (`experiments/PROTOCOL.md:48`).
- **Final label:** round 1 if it equals round 2, otherwise `REVIEW` (`docs/judging.md:100`).
- **Fleiss' κ:** agreement among several raters; with one judge there is nothing to compare (K7).
- **McHugh warning band:** κ below 0.60 under the McHugh (2012) rules of thumb used by the code; a label,
  not a test (`results/kappa_report.json`, `interpretation_note`).

## 4. Wording that keeps us accurate

- Say "pivot helped NLLB and hurt M2M100", not "pivot is better".
- Say "a lean, not proof" for the human result (p = 0.18), never "significant".
- Say "a sanity check, not bilingual calibration" for every κ; never call the judge calibrated.
- Say "post-deadline addendum" for any κ; at the 23:00 deadline `main` was `f0ab93c`, with no κ.
- Say "one annotator, a team member, Turkish only" for the human labels.
- Quote example text only from team diagnostics (`diag_*`), never from FLORES+ or NTREX-128.

## 5. Before you walk in

- Read the revised `presentation/SPEAKER_SCRIPT.md` once more and check which κ it uses.
- Print `presentation/CHEAT_SHEET.md`; keep `presentation/PROFESSOR_QA.md` open on a laptop.
- Agree who takes which question group (section 1) and who hands over at 0:50.
