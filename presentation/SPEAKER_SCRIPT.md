# CH2TR speaker script

**Project 4 · Monday, 14 December 2026 · two minutes, five slides**

Read at a normal pace; slide 2 is about 30 seconds, the others about 22.

## 1. Chinese → Turkish: straight, or through English? [0:00–0:20]

Hi, we're CH2TR. We translate Chinese into Turkish, for Turkish traders, students and travellers who work with China. There's almost no direct data for this pair, so most systems quietly go through English. Does that detour hurt? We tested both routes with the same NLLB model and the same 1,012 sentences, so the route is the only thing that changes.

## 2. Pivot helped NLLB, hurt M2M100 [0:20–0:50]

BLEU is our floor. Going through English helped NLLB, 10.4 to 11.7, but hurt M2M100, 11 down to 10.2. The best system was OPUS-MT through English, at 14. On the right, the 95% confidence intervals: none crosses zero, and a second test set, NTREX, shows the same thing. We also ran the reverse, Turkish to Chinese, with NLLB on NTREX: there the interval crosses zero, so no clear winner. So the effect is real, but it depends on the model and the direction.

## 3. Beyond BLEU: a blind human check [0:50–1:12]

BLEU isn't enough, so I judged 60 pairs blind. Pivot won 28, direct 18, 14 ties, and the pivot read more fluently. But p is 0.18, so it's a lean, not proof. The LLM judge runs three rounds, blind, swapped, then with the reference, and is calibrated with kappa against my labels. It's built; the live kappa is still pending.

## 4. Problems we hit, and what we did [1:12–1:36]

Things that went wrong: Chinese has one code in the dataset and another in the model, and the wrong one just fails. Default BLEU gives a perfect Chinese sentence zero, so we use the Chinese tokenizer. We lost the unblinding key and rebuilt it by exact text match. And nobody on the team reads Chinese, so the human check is Turkish-only.

## 5. English is a detour, not a rule [1:36–2:00]

So: English is a detour, not a rule. It helped one model and hurt another, on both test sets. The best and fastest system went through English. And fluent isn't correct: a watch became 'the table' in the English step, and we only saw it because we saved the English. Limits: English-first test sets, one annotator, kappa pending. Thank you!
