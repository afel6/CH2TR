# CH2TR speaker script

**Project 4 · Monday, 14 December 2026 · two minutes, five slides**

Spoken text: 275 words (headings, cue lines and the questions below excluded), about 140 words a minute. Timings and sources are in [SLIDE_OUTLINE.md](SLIDE_OUTLINE.md).

Suggested speakers: Raouf (Abdalraouf Alkabir) slides 1–2, Raşit (Raşit Isaoglu) slides 3–5, with one handover at 0:50. No committed file assigns slides; slide 3 is spoken in the first person ("I judged 60 pairs") by the blind annotator, Raşit.

## 1. Chinese → Turkish: straight, or through English? [0:00–0:20 · 20 s · Raouf]

Hi, we're CH2TR: Chinese into Turkish, for traders, students and travellers. Direct Chinese–Turkish data is scarce, so most systems quietly go through English. Does that detour hurt? We ran both routes through the same NLLB model on the same 1,012 FLORES+ sentences.

## 2. Pivot helped NLLB, hurt M2M100 [0:20–0:50 · 30 s · Raouf]

BLEU is our floor. Pivoting helped NLLB, 10.4 to 11.7, but hurt M2M100, 11.0 to 10.2; the best system, OPUS-MT, goes through English, at 14.0. In chrF++, the 95% intervals exclude zero: plus 1.87 for NLLB, minus 1.04 for M2M100, and our second test set, NTREX-128, agrees. Turkish to Chinese, NLLB on NTREX: no clear winner. So the effect is real, but depends on model and direction. Raşit?

## 3. Beyond BLEU: a blind human check [0:50–1:15 · 25 s · Raşit]

Beyond BLEU, I judged 60 pairs blind: pivot won 28, direct 18, 14 ties, and pivot read more fluently. But p is 0.18: a lean, not proof. Our LLM judge finished all three rounds after the deadline: kappa 0.275 against my labels, interval 0.10 to 0.45, weak agreement. One annotator, Turkish only: a sanity check, not bilingual calibration.

## 4. Problems we hit, and what we did [1:15–1:35 · 20 s · Raşit]

Problems: Chinese has one code in the dataset, another in the model, and the wrong one fails. Default BLEU scores a perfect Chinese sentence zero, so we use the Chinese tokenizer. We lost the unblinding key and rebuilt it by exact text match. None of us reads Chinese.

## 5. English is a detour, not a rule [1:35–2:00 · 25 s · Raşit]

English is a detour, not a rule: it helped one model and hurt another, on both test sets, and the best and fastest system, OPUS-MT, goes through English. Fluent isn't correct: a watch became 'the table' in the English step; only saving the English showed it. Limits: English-first test sets, one annotator, one judge with weak agreement. Thank you!

## Three likely questions

- *Can you trust the LLM judge?* Not yet: its κ against one Turkish-only annotator is 0.275 (95% CI 0.10–0.45, n = 60, warning band) and it changed 14 of 60 verdicts when A and B were swapped, so no result rests on it; an exploratory, post-deadline second judge, blinded Claude subagents (the same model family as our coding assistant), reached κ 0.425 with the human labels in round 1 (95% CI 0.24–0.61, n = 60), and the two judges agreed with each other at κ 0.39; an exploratory post-deadline NIM `minimax-m3.1-flash` run also finished all three rounds (κ 0.371 vs human, swap κ 0.735), while the other free models' runs were incomplete (`results/kappa_inter_judge_exploratory.json`, `results/exploratory_judges/minimax/kappa_report.json`, `results/third_judge_exploratory.md`).
- *Is the human preference for the pivot significant?* No: an exact sign test on the 46 decisive pairs gives p = 0.18, from one annotator, and FLORES+ was translated mostly from English, which can favour the pivot, so we read it as a lean.
- *Where is the pre-registered council κ?* Fleiss' κ needs at least two judges and only the NIM judge ran (Claude and Gemini did not), so `council_fleiss_kappa` is `null` in `results/kappa_report.json`; the κ we show is the secondary human-vs-judge κ on the judge's final label.
