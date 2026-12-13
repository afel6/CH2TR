# CH2TR speaker script

**Project 4 · Monday, 14 December 2026**

Present slides 1–4. Aim to finish at about 1:40. PowerPoint skips slides 5–12, which are available for questions.

## 1. Chinese to Turkish [0:00–0:23]

A Chinese rail notice was about changing train tickets. One model turned that into a visa change. We compared direct Chinese-to-Turkish translation with translation through English, using the same NLLB model and held-out sentences.

## 2. Benchmark results [0:23–0:52]

On FLORES Plus, OPUS pivot led with fourteen point zero four BLEU and forty-three point two six chr-F plus plus. The paired test favored OPUS over each rival. Going through English helped NLLB. Direct translation worked better for M two M one hundred.

## 3. Where errors start [0:52–1:16]

The saved English showed where things went wrong. A watch became a table in the English step. In another sentence, the English correctly said “editor,” and the Turkish changed it to “publication.”

## 4. Takeaway [1:16–1:40]

On the smaller test, beam four improved both scores for all five systems. Our Turkish spot check found fluent sentences that changed the meaning. Live judge results and independent bilingual calibration are still pending.
