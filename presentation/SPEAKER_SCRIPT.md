# CH2TR speaker script

**Project 4 · Monday, 14 December 2026 · two minutes, five slides**

Read at a normal pace; slide 2 is about 30 seconds, the others about 22.

## 1. Chinese → Turkish: straight, or through English? [0:00–0:20]

Hi, we're CH2TR: Chinese into Turkish, for traders, students and travellers. Direct data is scarce, so most systems go through English. Does that detour hurt? We tested both routes with the same NLLB model on the same 1,012 sentences.

## 2. Pivot helped NLLB, hurt M2M100 [0:20–0:50]

BLEU is our floor. Pivoting helped NLLB, 10.4 to 11.7, but hurt M2M100, 11 to 10.2. Best was OPUS-MT through English, at 14. The 95% confidence intervals don't cross zero, and the second test set, NTREX, agrees. Turkish to Chinese, NLLB on NTREX: no clear winner. So it's real, but depends on model and direction.

## 3. Beyond BLEU: a blind human check [0:50–1:12]

Beyond BLEU, I judged 60 pairs blind: pivot won 28, direct 18, 14 ties; pivot read more fluently. But p is 0.18: a lean, not proof. Our LLM judge runs three rounds: blind, swapped, then with reference. Free-tier rate limits stopped it, so kappa isn't computed; batching is built and tested. Turkish-only labels make any kappa a sanity check, not bilingual calibration.

## 4. Problems we hit, and what we did [1:12–1:36]

Problems: Chinese has one code in the dataset, another in the model, and the wrong one fails. Default BLEU scores a perfect Chinese sentence zero, so we use the Chinese tokenizer. We lost the unblinding key and rebuilt it by exact text match. And none of us reads Chinese.

## 5. English is a detour, not a rule [1:36–2:00]

English is a detour, not a rule: it helped one model, hurt another, on both test sets, and the best, fastest system went through English. Fluent isn't correct: a watch became 'the table' in the English step; only saving the English caught it. Limits: English-first test sets, one annotator, kappa not computed. Thank you!
