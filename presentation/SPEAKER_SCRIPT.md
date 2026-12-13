# CH2TR speaker script

**Project 4 · Monday, 14 December 2026 · two minutes**

Say the six MAIN slides. Click through the FLIP slides in a second or two (or skip them); they are there for questions.

## 1. Title [0:00–0:15] · MAIN

We translate Simplified Chinese into Turkish. Our question: should the system go straight from Chinese to Turkish, or go through English, as most systems do in practice? Both routes use the same model, so the route is the only thing that changes.

*(Flip slides 2–3: who needs the pair, and the setup: NLLB-200 600M, forced target tag, beam 4, frozen test set.)*

## 4. BLEU results [0:15–0:40] · MAIN

BLEU first, as the floor. Going through English helped NLLB, from 10.36 to 11.69 BLEU, but hurt M2M100, from 10.95 to 10.22. The best system is the OPUS-MT English pivot: 14.04 BLEU, 43.26 chrF++. So "pivot is better" is not a rule; it depends on the model.

## 5. Confidence intervals [0:40–0:55] · MAIN

Each line is a 95% paired bootstrap interval. NLLB gains from the pivot, M2M100 loses, and OPUS beats NLLB pivot. None of these crosses zero, and all three repeat on a second test set, NTREX-128. In the reverse direction, Turkish to Chinese, there is no clear winner.

*(Flip slide 6: BLEU scores Chinese as zero with the default tokenizer.)*

## 7. Human evaluation [0:55–1:15] · MAIN

I labelled 60 blind pairs without knowing which system was A or B. Pivot was preferred 28 times, direct 18, with 14 ties, and the pivot was rated more fluent. A sign test gives p = 0.18, so this is a direction, not proof. One annotator, Turkish side only.

*(Flip slides 8–9: the three-round judge protocol, and the saved English showing which hop broke.)*

## 10. Problems we hit [1:15–1:35] · MAIN

Chinese has different codes in the dataset and in the model. BLEU scores Chinese as zero without the right tokenizer. We may not re-host the test set, so we commit hashes. Beam 8 produced runaway outputs. We lost the unblinding key and rebuilt it by exact text match. And nobody on the team reads Chinese.

*(Flip slide 11: bonus work.)*

## 12. Takeaway [1:35–1:50] · MAIN

English is a detour, not a rule. It helped one model and hurt another, and both effects repeated on a second test set. The best and fastest system went through English. Fluent Turkish can still be wrong, and the saved English shows where. Thank you.
