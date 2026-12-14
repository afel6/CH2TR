# CH2TR Final Report

## Direct vs English-pivot machine translation, Simplified Chinese → Turkish

> **Frozen at tag, with a post-deadline addendum.** The graded version of this
> report is the one at tag `submission-2026-12-14` (`df7f1c6`, the last merge
> before the deadline, Monday 14 December 2026, 09:00 TST). After the
> deadline, on 14 December, PR #41 merged the Jev judge run into the
> repository without changing this report. PR #42 then changed the report:
> it added the Introduction, Related work, Discussion, Conclusion and Ethics
> sections (written from the evidence already in this report) and the Jev
> paragraph, corrected documentation errors (the kimi swap count, the OPUS-MT
> baseline wording, the hedging of the main finding) and pointed to the new
> recompute scripts. PR #43 corrected wording errors in those additions. No
> headline number changed. Post-deadline sections and paragraphs carry a
> "post-deadline" marker, and sentences corrected in place carry
> "(corrected after the deadline)"; `git diff df7f1c6 -- results/final/report.md`
> shows every change, and the dated record is in `docs/decisions.md`.

## Introduction and research questions

*(Post-deadline addendum, PR #42: written from the evidence already in this
report and `README.md`.)*

English is the hub language of most machine translation resources, so a
Chinese→Turkish system can either translate directly or go through English
(Chinese→English→Turkish). The pivot route can use stronger English-centric
models, but English leaves unmarked some distinctions that Chinese or Turkish
mark, for example fine-grained kinship terms and formal vs. informal "you";
hearsay, which Turkish marks with the evidential suffix *-miş* and Chinese
states lexically (*tīngshuō*, "I heard that"), is another case. A pivot can
lose such information in its first hop (`README.md`, "Motivation"). This
report asks three questions:

1. **Does an English pivot help or hurt Simplified Chinese→Turkish
   translation, and does the answer depend on the model family?**
2. **Do the findings hold across metrics, decoding settings and a second
   test set?**
3. **What does the pivot cost in decoding time?**

The controlled comparison runs each of two multilingual models, NLLB-200
600M and M2M100 418M, both directly and through English with the same
weights, so the route is the only difference. A two-hop OPUS-MT pivot is
added as a strong pivot-only system. The answers are summarised in the
Conclusion.

## Related work

*(Post-deadline addendum, PR #42; it cites only references already listed
in Sources.)*

**Pivot vs. direct translation in multilingual models.** Fan et al. (2021)
argue that English-centric training limits translation between non-English
languages and build M2M100 to translate directly between them; the NLLB
Team (2022) scales this to 200 languages. Both release checkpoints that can
translate Chinese→Turkish directly or through English, which is what makes
the same-weights comparison here possible. OPUS-MT (Tiedemann and
Thottingal 2020) provides mostly bilingual Marian models. It has no
bilingual Chinese→Turkish model; its multilingual
`Helsinki-NLP/opus-mt-tc-bible-big-mul-mul` lists Chinese as a source and
Turkish as a target, but that same-family direct baseline was not run
(`docs/decisions.md`, 2026-12-08). The OPUS-MT system here is therefore a
pivot only, and its comparison with the direct systems changes model and
route together.

**Test sets.** FLORES-101 (Goyal et al. 2022), released here as FLORES+,
was built from English source sentences translated into each language, and
NTREX-128 (Federmann et al. 2022) translates the English WMT19 news test set
(Barrault et al. 2019). On both, the Chinese source and the Turkish
reference share an English original, which may favour a pivot (Limitations).

**Metrics and significance.** BLEU (Papineni et al. 2002), reported with
sacreBLEU signatures (Post 2018), counts word n-grams, while chrF and chrF++
(Popović 2015, 2017) score character n-grams and so give partial credit
inside agglutinative Turkish words. COMET-22 and CometKiwi (Rei et al.
2022a, 2022b) are neural metrics, reference-based and reference-free;
METEOR (Banerjee and Lavie 2005) is used only as an exact-match diagnostic.
System differences are tested with the paired bootstrap (Koehn 2004); Holm's
(1979) correction is applied to the ten devtest system comparisons, and the
beam comparisons are reported uncorrected.

**LLM judges and agreement.** The planned judge council follows the
panel-of-judges design of Verga et al. (2024), which uses several diverse
model judges instead of one. Agreement with human labels is measured with
Cohen's (1960) κ, and Fleiss' (1971) κ was pre-registered for the council;
the Landis and Koch (1977) and McHugh (2012) bands are used as vocabulary,
not as tests.

## Method and main results (FLORES+ devtest)

We compared direct Chinese→Turkish translation against English-pivot
translation (Chinese→English→Turkish) for three model families, NLLB-600M,
M2M100 and OPUS-MT (pivot only): `facebook/nllb-200-distilled-600M`,
`facebook/m2m100_418M` and the OPUS-MT pivot `Helsinki-NLP/opus-mt-zh-en`
→ `Helsinki-NLP/opus-mt-tc-big-en-tr`, each loaded at the Hub revision
pinned in `outputs/translations/model_revisions.json`. The main test set is FLORES+ devtest
(1,012 sentences), with beam width 4 as the official setting. Systems were
scored with sacreBLEU and chrF++ by the repository's `scripts/04_eval_metrics.py`
(committed, hash-locked files); the conclusions rest on these two metrics.
METEOR, COMETKiwi (reference-free) and COMET-DA (reference-based) are
supplementary: they come from Abdullah Gamal's committed file, scored outside
the run pipeline with no committed run record, so they cannot be reproduced
from this repository, and they have no confidence intervals. All systems are pretrained public models; none
was fine-tuned. All three families are Transformer encoder–decoder
(sequence-to-sequence) models: NLLB-200 distilled 600M and M2M100 418M are
multilingual, and each OPUS-MT hop is a bilingual MarianMT model.

**Baselines and comparisons.** As pre-registered in `experiments/PROTOCOL.md`
(§2 systems, §4 decoding), each multilingual model's direct system is the
baseline for its English pivot with the same weights:
`facebook/nllb-200-distilled-600M` direct (`zho_Hans → tur_Latn`) vs. pivot
(`zho_Hans → eng_Latn → tur_Latn`), and `facebook/m2m100_418M` direct
(`zh → tr`) vs. pivot (`zh → en → tr`). The OPUS-MT pivot has no direct
counterpart in this study (no bilingual OPUS-MT Chinese→Turkish model
exists; a multilingual OPUS-MT model that covers the pair, a possible
same-family direct baseline, was not run: `docs/decisions.md`, 2026-12-08),
so it is compared with the other four systems, and those comparisons mix
model and route (clarified after the deadline, PR #42: the graded text
said only that it has no direct OPUS-MT counterpart). For
decoding, greedy search (`num_beams=1`) is the baseline for the official
beam 4, compared on the 250 FLORES+ items of `test_300`.

| System | BLEU | chrF++ | METEOR (suppl.) | COMETKiwi (suppl.) | COMET-DA (suppl.) |
|---|---|---|---|---|---|
| OPUS pivot | 14.04 | 43.26 | 0.3086 | 0.7800 | 0.8212 |
| NLLB pivot | 11.69 | 40.78 | 0.2756 | 0.7736 | 0.8149 |
| M2M100 direct | 10.95 | 40.04 | 0.2633 | 0.7765 | 0.8028 |
| NLLB direct | 10.36 | 38.83 | 0.2509 | 0.7633 | 0.7972 |
| M2M100 pivot | 10.22 | 38.97 | 0.2523 | 0.7499 | 0.7855 |

BLEU and chrF++ come from committed files. The supplementary METEOR,
COMETKiwi and COMET-DA come from Abdullah Gamal's run,
`results/comet_meteor/flores_all_systems_comet_meteor.csv` (PR #18),
scored outside the repository's run pipeline and not hash-locked (see
Sources). Why these metrics were chosen (chrF++ as the primary lexical metric for
agglutinative Turkish, BLEU as the secondary baseline) and how the κ values
below are read are set out in `README.md`, "Metrics and Why We Use Them".

![Corpus chrF++ of the five systems on FLORES+ devtest](../../figures/member3/02_official_flores_chrfpp.png)

*Figure 02. Corpus chrF++ per system, FLORES+ devtest, beam 4. Data:
`outputs/translations/metrics_m3_devtest_1012.csv`.*

**Main finding.** The OPUS English-pivot system leads on BLEU and chrF++,
and on the three supplementary metrics (point estimates without confidence intervals), and its chrF++ lead over every other system is significant under a
3,000-resample paired bootstrap on sentence-level chrF++ (p < 0.001 in all
four comparisons; BLEU was not bootstrapped). Because OPUS-MT was run only
as a pivot, its lead belongs to the model as much as to the route; it is
not evidence that pivoting helps (added after the deadline, PR #42).
Pivoting through English
helped NLLB clearly (BLEU 10.36 → 11.69) but hurt M2M100 slightly
(10.95 → 10.22; both changes significant on chrF++, p < 0.001), so "pivot is
better" is model-dependent, not a universal rule. Below OPUS, the metrics
order the systems differently: the supplementary COMETKiwi puts M2M100
direct 0.003 above NLLB pivot, while BLEU, chrF++, METEOR and COMET-DA put
NLLB pivot second. That 0.003 is a point estimate with no confidence
interval and no significance test, so it does not show that the two
systems differ; it shows only that the order below OPUS is not settled by
one metric. The two primary metrics also disagree on the last two places:
BLEU puts NLLB direct above M2M100 pivot (10.36 vs 10.22), chrF++ puts it
below (38.83 vs 38.97). (Reworded after the deadline, PR #42 and PR #43:
the graded text said only that COMETKiwi ranks M2M100 direct second.)

![Direct vs pivot within the NLLB and M2M100 families](../../figures/member3/03_direct_vs_pivot_nllb_m2m100.png)

*Figure 03. Direct vs pivot with the same weights, BLEU and chrF++, FLORES+
devtest, beam 4. Data: `outputs/translations/metrics_m3_devtest_1012.csv`.*

**Significance.** The table gives the sentence-level chrF++ mean
difference (A − B) from the paired bootstrap (3,000 resamples, 95% CI,
the same 1,012 devtest items for every system), for all ten system pairs.
These are means of per-sentence differences, not differences between the
corpus chrF++ scores above.

| Comparison (A − B) | Mean difference | 95% CI | p |
|---|---|---|---|
| NLLB pivot − NLLB direct | +1.87 | [+1.32, +2.42] | < 0.001 |
| M2M100 direct − M2M100 pivot | +1.04 | [+0.59, +1.48] | < 0.001 |
| OPUS pivot − NLLB pivot | +2.56 | [+1.95, +3.19] | < 0.001 |
| OPUS pivot − M2M100 direct | +3.38 | [+2.79, +3.99] | < 0.001 |
| OPUS pivot − NLLB direct | +4.43 | [+3.78, +5.09] | < 0.001 |
| OPUS pivot − M2M100 pivot | +4.42 | [+3.83, +5.02] | < 0.001 |
| NLLB pivot − M2M100 pivot | +1.86 | [+1.26, +2.42] | < 0.001 |
| M2M100 direct − NLLB direct | +1.05 | [+0.53, +1.59] | < 0.001 |
| NLLB pivot − M2M100 direct | +0.82 | [+0.22, +1.40] | 0.009 |
| M2M100 pivot − NLLB direct | +0.01 | [−0.55, +0.58] | 0.990 |

Holm correction over these ten comparisons changes no conclusion: the
eight comparisons with p < 0.001 stay below 0.001, NLLB pivot − M2M100
direct moves from p = 0.009 to 0.019, and M2M100 pivot − NLLB direct stays
at 0.99 (`docs/MEMBER3_TRANSLATION_RESULTS.md` §12.1). The Holm-adjusted values were computed in Omar Alzyod's handoff (`docs/MEMBER3_TRANSLATION_RESULTS.md` §12); no committed script computes them, and his local run drivers (PowerShell) are not in this repository. The raw `p_value` of each comparison is in the committed bootstrap JSON, written by `scripts/04_eval_metrics.py`, so every adjusted value can be recomputed by hand from it. Confidence
intervals exist for chrF++ only.

![Paired bootstrap confidence intervals](../../figures/member3/12_paired_bootstrap_ci.png)

*Figure 12. Paired bootstrap 95% CIs on sentence-level chrF++: key devtest
comparisons (left) and same-system beam comparisons on `test_300` (right).
Data: `outputs/translations/bootstrap_m3_devtest_1012.json`,
`outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json`.*

**Beam width.** On the 250 FLORES+ items of `test_300` (a sample of
devtest; greedy vs beam 4 is the ablation prespecified in
`experiments/PROTOCOL.md` §4, and only beam 8 is exploratory), beam 4 beat greedy (beam 1) for
every system on BLEU and chrF++ (point estimates from Omar's committed
files) and on the supplementary METEOR, COMETKiwi and COMET-DA too (point estimates from the
`test_300` rows of `results/comet_meteor/flores_all_systems_comet_meteor.csv`);
the chrF++ bootstrap gain is significant at p < 0.05, uncorrected, for three of the
five systems. OPUS
greedy alone already beat every non-OPUS system at beam 4 on BLEU and
chrF++. Beam 8, an exploratory addition beyond the protocol's greedy vs
beam-4 ablation, gave no significant gain on sentence-level chrF++: in a
joint 105-pair bootstrap, none of the five same-system beam-8 vs beam-4
comparisons was significant (smallest p = 0.467). NLLB direct's corpus scores fell at beam 8 (BLEU
10.48 → 9.35, chrF++ 38.44 → 37.68; not significant on the sentence-level
chrF++ bootstrap, p = 0.725), and its beam-8 run over all 300 `test_300`
items (the 50 diagnostics included) produced 3 runaway outputs of 508+
tokens (longest 511) with low lexical diversity; the beam-4 devtest run
has one such output. Beam 4 was fixed as the official setting before any
run (`experiments/PROTOCOL.md` §4); this sweep describes how the scores
move with the beam width and does not select a beam.

![Beam 8 vs beam 4](../../figures/member3/13_beam8_vs_beam4_and_estimands.png)

*Figure 13. Exploratory beam 8 vs beam 4 CIs (left) and corpus-level vs
sentence-level chrF++ estimands (right), `test_300`, 250 FLORES+ items.
Data: `outputs/translations/metrics_m3_test_300_ablation.csv`,
`outputs/translations/metrics_m3_test_300_beam8_exploratory.csv`,
`outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json`.*

![Runaway-output audit](../../figures/member3/10_max_token_flags.png)

*Figure 10. Runaway-output audit: the manifest's max-token counter against
re-tokenised long outputs, text-free. Data:
`outputs/translations/m3_max_token_flag_analysis.json`.*

## Second test set: NTREX-128 (exploratory)

NTREX-128 (Microsoft news text, n = 1,997) was translated in both
directions as a second test set on 10 December 2026, on an RTX 5070 Ti
Laptop GPU, with the repository's scripts 02, 03 and 04 and the FLORES+
settings (FP32, batch 8, pinned revisions, beam 4 fixed before any run).
Everything in this section is exploratory: the protocol names FLORES+
devtest as the test set. NTREX-128 is also English-original, so the same
caveat about favouring the pivot applies. Licence: NTREX-128 is CC BY-SA
4.0 (Federmann et al. 2022); the Chinese and Turkish files are committed
unmodified in `data/ntrex_raw/` (upstream commit `468c6b6`, SHA-256 in
`data/ntrex_raw/README.md`), the run input built from them in
`data/ntrex128_zh_tr.jsonl` (`scripts/build_ntrex_jsonl.py --check`
rebuilds and checks it), with scores, settings and hashes in
`results/ntrex128/` (`NOTICE` item 6).

**Chinese→Turkish, beam 4 (n = 1,997).**

| System | BLEU (13a) | chrF++ | COMETKiwi | COMET-DA |
|---|---|---|---|---|
| OPUS pivot | 10.48 | 38.88 | 0.7632 | 0.7858 |
| NLLB pivot | 9.20 | 37.46 | 0.7584 | 0.7868 |
| M2M100 direct | 8.28 | 36.28 | 0.7588 | 0.7729 |
| NLLB direct | 7.85 | 35.85 | 0.7553 | 0.7736 |
| M2M100 pivot | 7.64 | 35.17 | 0.7361 | 0.7568 |

Both pivot effects keep their direction on NTREX-128. In sentence-level
chrF++ mean difference (paired bootstrap, 3,000 resamples, seed 42),
NLLB direct − pivot is −1.50 [−1.92, −1.11], M2M100 direct − pivot is
+1.11 [+0.82, +1.40], and NLLB pivot − OPUS pivot is −1.44 [−1.87, −1.00];
all p < 0.001. OPUS pivot leads BLEU, chrF++ and COMETKiwi. On COMET-DA,
NLLB pivot (0.7868) is just above OPUS pivot (0.7858). The COMET values
on NTREX-128 have no confidence intervals and carry the same
out-of-distribution caveat as on FLORES+.

**NLLB beam sweep (n = 1,997).**

| Beams | NLLB direct BLEU | NLLB direct chrF++ | NLLB pivot BLEU | NLLB pivot chrF++ |
|---|---|---|---|---|
| 1 | 6.11 | 33.79 | 8.45 | 36.18 |
| 4 | 7.85 | 35.85 | 9.20 | 37.46 |
| 8 | 7.91 | 35.89 | 9.13 | 37.39 |

Beam 1 − beam 4 is −1.90 [−2.23, −1.56] for direct and −1.39
[−1.70, −1.08] for pivot (both p < 0.001). Beam 4 − beam 8 is −0.20
[−0.41, +0.01], p = 0.068, for direct and −0.04 [−0.22, +0.13],
p = 0.665, for pivot; neither is significant. As on FLORES+, the sweep
shows how the scores move; it does not select a beam.

**Turkish→Chinese, beam 4 (n = 1,997), NLLB only.** No OPUS-MT or M2M100
reverse run exists on NTREX-128, and the reverse direction was not run on
FLORES+. BLEU uses `--tokenize zh`.

| System | BLEU (zh) | chrF++ | COMETKiwi | COMET-DA |
|---|---|---|---|---|
| NLLB direct | 18.82 | 14.43 | 0.7265 | 0.7473 |
| NLLB pivot | 18.23 | 14.03 | 0.7202 | 0.7452 |

Direct − pivot in sentence-level chrF++ mean difference is +0.21
[−0.06, +0.50], p = 0.141, not significant. chrF++ splits its word
n-grams on spaces, and Chinese is written without spaces, so word matches
are near zero and pull chrF++ below BLEU here. Read BLEU with
`--tokenize zh` first for this direction.

![FLORES+ vs NTREX-128](../../figures/member3/11_flores_vs_ntrex128_comparison.png)

*Figure 11. Corpus BLEU and chrF++ per system, FLORES+ devtest vs
NTREX-128, Chinese→Turkish, beam 4. Data:
`outputs/translations/metrics_m3_devtest_1012.csv` and
`results/ntrex128/metrics/ntrex_zh2tr_beam4.csv`.*

## Speed (descriptive)

Decoding time comes from the `latency_summary` of the five `test_300`
beam-4 run manifests
(`outputs/translations/<system>/test_300/beam4/run-manifest.json`). All
five ran on Omar Alzyod's RTX 3060 (12 GB) with FP32 and batch size 8,
over all 300 `test_300` inputs, excluding model loading and one warm-up
batch. The times are batch-amortised (batch wall-clock time divided by
batch size), not the per-sentence latency that `experiments/PROTOCOL.md`
§4 asks for; this deviation is recorded in `docs/decisions.md`
(2026-12-13).

| System | Seconds per sentence (batch-amortised) |
|---|---|
| OPUS pivot | 0.132 |
| NLLB direct | 0.199 |
| M2M100 direct | 0.223 |
| M2M100 pivot | 0.419 |
| NLLB pivot | 0.461 |

Pivoting roughly doubled the time per sentence in both families, and
OPUS pivot, the best system on quality, was also the fastest. The NLLB
direct devtest run is left out: its time is confounded by GPU memory
pressure (`docs/MEMBER3_TRANSLATION_RESULTS.md` §14). A rerun gave the
same 1,012 hypotheses (exact string match after whitespace stripping, in
id order; figure 14). These are single-GPU
measurements and are not tested for significance.

![Decoding latency](../../figures/member3/06_decoding_latency.png)

*Figure 06. Batch-amortised seconds per sentence: devtest beam 4 (left;
the NLLB direct bar is marked as confounded) and `test_300` beams 1, 4 and
8 (right). Data: `outputs/translations/member3_complete_inventory.json`.*

![Decoding throughput](../../figures/member3/07_decoding_throughput.png)

*Figure 07. Sentences per second for the same runs. Data:
`outputs/translations/member3_complete_inventory.json`.*

![Peak allocated GPU memory](../../figures/member3/08_peak_allocated_vram.png)

*Figure 08. Peak PyTorch-allocated GPU memory per system and decoding
setting. Data: `outputs/translations/member3_complete_inventory.json`.*

![Quality vs latency](../../figures/member3/09_quality_vs_latency_tradeoff.png)

*Figure 09. Corpus chrF++ against batch-amortised time on `test_300`,
beams 1, 4 and 8. Data:
`outputs/translations/metrics_m3_test_300_ablation.csv`,
`outputs/translations/metrics_m3_test_300_beam8_exploratory.csv`,
`outputs/translations/member3_complete_inventory.json`.*

![NLLB direct rerun](../../figures/member3/14_nllb_direct_repro_comparison.png)

*Figure 14. NLLB direct devtest rerun: total time and throughput (left),
allocated vs reserved memory (right). Data:
`outputs/translations/m3_nllb_direct_repro_comparison.json`.*

## Human evaluation, LLM judges and error analysis

**Human evaluation.** The design is a blind A/B comparison of NLLB direct
and NLLB pivot at beam 4 on 100 shuffled pairs (60 FLORES+ devtest pairs,
the headline set, and 40 diagnostic pairs), with system identity hidden
(`evals/README.md`, `docs/decisions.md`). Raşit Isaoglu (`Rxd3`), the
team's linguistics lead and a native Turkish speaker, labelled all 100
pairs: an overall verdict (`A`, `B`, `TIE` or `REVIEW`) and a 1–5
monolingual Turkish fluency score for each candidate. His copy had
`item_id`, `diagnostic_category` and `intermediate_en` blank, and he
never saw the unblinding key. He is a team member, not an independent
external annotator. The separate hop-2 pass, which needs the pivot's
intermediate English, was not run: the sheet's `hop2_en_to_tr_verdict`
equals `overall_blind_verdict` in all 100 rows, so the verdicts are
monolingual Turkish judgements.

The completed sheet (SHA-256
`f9af178ea6db0c09a4fbfa5cdf219b4e93ad2ef85c462aa7056ce8055e723896`)
passes `scripts/human_blind_labels.py check`: 100 slots, A 34, B 37,
TIE 29, REVIEW 0. Its seven columns that the annotator does not edit
match the sheet as sent (SHA-256
`411b2f11226070bac01437993f509c50364b0607c7f9fd8f77981fa9c3851d78`) in
700 of 700 cells.

*Unblinding.* The key file written by `build-key` (planned key holder
Mohamed Kamaleldin Eliwa; written on the borrowed RTX 5070 Ti laptop, host
name `MOH`, since returned) could not be found on the
integration laptop, its local working copies or the team Drive. On Raouf's
instruction, after labelling had closed, the slot → item and A/B mapping
was rebuilt deterministically by exact text match with
`python scripts/human_blind_labels.py reconstruct`. Each row's stripped
`candidate_A_tr`/`candidate_B_tr` pair is matched, in both orientations,
against the stripped hypothesis pairs of the NLLB `test_300` beam-4
direct and pivot prediction files, within the row's split
(`flores_devtest_*` for devtest rows, `diag_*` for diagnostic rows). The
two prediction files are the ones whose SHA-256 equals the
`predictions_sha256` committed in
`outputs/translations/nllb_direct/test_300/beam4/run-manifest.json`
(`d04fba06…aabcada`) and
`outputs/translations/nllb_pivot/test_300/beam4/run-manifest.json`
(`7f671323…479b87`); the council's paired file `paired_test_300.jsonl`
(SHA-256 `1655a002…8d60`) equals them on 300 of 300 items. The
prediction text stays uncommitted (FLORES+ terms).

99 of 100 rows match exactly one item in one orientation; none is
unmatched and none is ambiguous. All 60 devtest rows are unique, 30 with
A = DIRECT and 30 with A = PIVOT, as the balanced design requires. The
diagnostic rows give 20 with A = DIRECT, 19 with A = PIVOT and 1
undetermined: in that row the direct and pivot outputs are byte-identical,
so its orientation cannot be known. The annotator gave it `TIE` with
equal fluency, so its system-level label is `TIE` whatever the
orientation. Raouf approved this treatment; nothing was guessed. Raouf,
the integration lead, ran the reconstruction tool-assisted (Claude).
Mohamed remains the key holder of record and never annotated;
Raşit saw neither the key nor the mapping.

The labels are in `evals/human_blind_labels.jsonl` (100 records with the
contract fields `id`, `annotator`, `scope`, `verdict_system`, `notes`),
locked by `results/human_blind_labels.sha256` (the SHA-256 of the labels
file). `results/human_blind_reconstruction.json` records the method,
input hashes, match and orientation counts and the summaries, with no
text and no item ids. The 20 free-text annotator notes are withheld
(`notes` is empty in every record), because some quote candidate text.
The record also holds diagnostic and all-100 by-system summaries as data
only; they are not reported, because diagnostic results are not reported
in this submission (2026-12-12) and diagnostics are never pooled into a
headline number (2026-12-08).

| FLORES+ devtest, 60 pairs (headline) | Pairs |
|---|---|
| NLLB pivot preferred | 28 |
| NLLB direct preferred | 18 |
| Tie | 14 |
| `REVIEW` | 0 |

Mean monolingual Turkish fluency (1–5) on the same 60 pairs: NLLB pivot
3.17, NLLB direct 2.85. These means are descriptive: no significance test
was run, because per-item fluency is not exported (`docs/decisions.md`,
2026-12-10 human blind sheet entry).

| Blind sheet, before unblinding | A | B | TIE | REVIEW | Fluency A | Fluency B |
|---|---|---|---|---|---|---|
| All 100 pairs | 34 | 37 | 29 | 0 | 3.11 | 3.22 |
| FLORES+ devtest, 60 pairs | 24 | 22 | 14 | 0 | 2.98 | 3.03 |

An exact two-sided sign test on the 46 decisive devtest pairs gives
p = 0.18 (0.1839), not significant at 0.05. With 60 pairs and one
annotator this is directional evidence only, and the English-original
confound (2026-12-08) applies: a pivot advantage on devtest may partly
reflect the shared English original.

**LLM-as-a-Judge.** The judge council (NIM and Claude on FLORES+ items,
Gemini on the team's own diagnostics only; three stateless rounds with
A/B swap remapping; κ statistics in `scripts/06_compute_kappa.py`) is
implemented and tested offline with mock judges: the unit tests in
`tests/test_judge_*.py`, `scripts/05_run_judges.py --dry-run --mock`, and
an offline rehearsal on 300 synthetic items (`docs/judging.md` §10). On
2026-12-13, after the human labels were locked and the FLORES+ source
file arrived from Almutesim (20:56; it matched the committed per-row
hashes in `data/splits/test_300.ids.jsonl` on 300 of 300 rows and is not
committed), the NVIDIA NIM judge `moonshotai/kimi-k3.1-pro` was run live
at temperature 0, alone (Claude and Gemini were not run). The free-tier
key answered about one call at a time (about 70–220 s per single-item
call) and returned HTTP 429 on concurrent calls. Two runs with the
one-item-per-call v1 prompt wrote 11 of 300 and 7 of 100 round-1 rows;
a third run with the batched prompt `v1-batch` (10 items per
call; see below) had no complete round-1 row at 22:17. A fourth run, `run_20261213T192551Z` (commit `2b2745c`), used the
batched prompt `v1-batch-terse` (5 items per call; per item only the
verdict and the target-language flags, no rationale) on the 100
human-labelled items only; the other 200 test items were not judged.
Its round 1 stopped at 22:39 on HTTP 500 with 10 of 100 rows, was
resumed from its checkpoint at 23:01:34 with an unchanged config
fingerprint (no completed row judged again) and finished at 23:23 TST.
The same run then finished rounds 2 and 3 at 00:13:44 TST on 14 December
(one resume in all; 300 records, 100 items in each of three rounds). A
round-1 κ was reported first (PR #26); the three-round κ below replaces it. Within each
round the runner re-asks smaller batches when a reply is invalid or
misses items (round 1: 70 items in 5-item calls, 22 in 2-item calls, 8
singly). The pre-registered council statistic, the council Fleiss' κ of
`experiments/PROTOCOL.md` §6, cannot be computed with one judge
(`council_fleiss_kappa` is `null` in `results/kappa_report.json`;
`docs/decisions.md:179`). The human-vs-LLM κ is a secondary statistic
from the same §6 list. On the FLORES+ devtest stratum (n = 60;
`results/kappa_report.json`, from `scripts/06_compute_kappa.py`), the
human-vs-LLM κ on the judge's final label is 0.2749 (95% CI 0.1033 to
0.4465, observed agreement po 0.4667, McHugh band warning (<0.60,
McHugh 2012 rule of thumb)); the round-3 decision against the human
label gives 0.328 (0.1268 to 0.5292). The swap-remapped Cohen's κ
between rounds 1 and 2 is 0.3633 (0.1438 to 0.5829): swapping A and B
changed 21 of 60 verdicts, 14 of them DIRECT↔PIVOT position flips
(23.33%), and 57.52% of A/B votes were for "A" (clarified after the
deadline, PR #42: the graded text gave only the 14 flips, not the 21
changed verdicts). Per round,
against the human label (`results/kappa_rounds_partial.json`): round 1
0.3668 (reported first, in PR #26, as 0.367), round 2 0.3394, round 3 0.328.
Rounds 1 and 3 showed every pair as A = DIRECT, B = PIVOT and round 2
swapped them (`docs/judging.md` §3), so a single round's κ, the earlier
round-1 value included, mixes preference with position;
the round 1 vs 2 swap κ above is what measures position. The
final labels are PIVOT 25, DIRECT 14 and REVIEW 21; 25 of the 60 items
need human review (`results/review_queue.csv`). The judge thus agrees
only weakly with one Turkish-only annotator, changes its verdict with the
A/B order and is not calibrated, so no system comparison in this report
rests on it (`docs/decisions.md:180`). The human labels come
from one annotator and are blind monolingual Turkish preferences, while
the judge reads the Chinese source, so the κ is a sanity check, not
bilingual calibration. The diagnostics stratum was computed but is not
reported (2026-12-12). Run ids, counts and stop reasons are in
`results/judge_run_status_2026-12-13.md`.

**Exploratory blinded third judge (chosen post hoc, round 1 only).** On
14 December a blinded Claude judge, `claude-opus-5-5` run as 20 isolated
Claude Code subagents (the same model family as the coding assistant
used to build this pipeline; not the configured `claude_judge`), judged
the same 100 items with the same `v1-batch-terse` round-1 prompt text;
its replies were hashed before any comparison. On the FLORES+ devtest
pairs (n = 60, one Turkish-only annotator;
`results/kappa_inter_judge_exploratory.json`), human vs blinded Claude
gives κ 0.425 (95% CI 0.2405 to 0.6095), human vs the NIM judge's round
1 0.3668 (0.1705 to 0.563) and NIM vs Claude 0.3896 (0.2004 to 0.5787),
all in the warning band. The intervals overlap, the new judge's
temperature cannot be set and its position sensitivity is unmeasured,
so this changes no council κ (still undefined) and no system comparison
(`results/third_judge_exploratory.md`). A second exploratory judge,
NVIDIA NIM `minimaxai/minimax-m3.1-flash` (a different model family,
picked post hoc), finished all three rounds: it is much less
position-biased than kimi (swap κ 0.6501; 13 of 60 verdicts changed, 5 of
them DIRECT↔PIVOT flips, against 0.3633, 21 and 14; the changed-verdict
counts were added after the deadline, PR #42) but agrees with the
human no better (final label κ 0.2199 against 0.2749;
`results/exploratory_judges/minimax/kappa_report.json`), so the kimi result
stays the reported one.

**Jev judge (post-deadline addendum: run and results merged in PR #41,
this paragraph added in PR #42).** On 14 December
at 10:43 TST, after the deadline, TypeSafe AI's Jev (`jev-1.14.0`, run
`run_20261214T074301Z`) judged the same 100 items in three rounds with the
frozen one-item-per-call prompt `v1` (300 of 300 calls on the first
attempt; 248,561 input tokens, about USD 0.0104 at the list price). On the
FLORES+ devtest pairs: final-label κ 0.2031 (95% CI 0.0268 to 0.3795,
po 0.4333), round 3 0.3176, swap κ 0.6141 (14 of 60 verdicts changed, 10
DIRECT↔PIVOT flips) (`results/exploratory_judges/jev/`). It is exploratory
like minimax; no κ is computed between Jev and the other judges, because
their prompt differs.

**REVIEW-excluded sensitivity (post-deadline addendum, PR #42).** A judge's
final label is REVIEW whenever its rounds 1 and 2 disagree, and REVIEW
always counts as a disagreement with the human. Leaving out the items a
judge sent to REVIEW gives κ 0.4749 for kimi (n = 39), 0.299 for minimax
(n = 47) and 0.3105 for Jev (n = 45): higher, but all below 0.60, so the
reading above stands. `scripts/recompute_kappa.py` rebuilds the three
complete κ reports (kimi, minimax and Jev: final-label, round-3 and swap κ
with their intervals and counts) and these REVIEW-excluded values from the
committed text-free exports in `results/judgments_safe/` and the locked
human labels, and checks them against the committed reports
(`results/exploratory_judges/kappa_recompute.json`). It does not recompute
the per-round κ (`results/kappa_rounds_partial.json`), the blinded Claude
judge's κ or the inter-judge κ (0.425, 0.3668 and 0.3896 above): the script
does not compute per-round or inter-judge κ, and the blinded Claude run has no
committed per-item export.

**Error analysis.** The MQM taxonomy is in `docs/error_analysis.md`.
`analysis/mqm_error_table.md` holds one provisional, AI-assisted primary
MQM tag (PR #14) for each of the 250 forward and 30 reverse beam-4
diagnostic hypotheses; `analysis/six_contrast_cases.md` and the
AI-assisted 24-item `analysis/turkish_spot_check.md` give qualitative
examples. These are not scored results: they await the outside
native-speaker check (`analysis/diagnostic_reference_review.md`) and are
never pooled with FLORES+ or NTREX-128. Diagnostic-suite automatic scores (50 primary + 10
reverse items) are not reported in this submission: the suites'
references still await the outside native-speaker check that protocol
v1.1 (`experiments/PROTOCOL.md` §7) requires before they are scored.

## Discussion

*(Post-deadline addendum, PR #42: this section draws together results
reported above; it adds no new result.)*

**The pivot effect depends on the model, not on the route alone.** With
the same weights on both routes, English pivoting raised NLLB-200 by +1.87
sentence-level chrF++ and lowered M2M100 by 1.04 on FLORES+ devtest, and
both effects kept their direction on NTREX-128 (+1.50 and −1.11). This
study cannot say why the two families differ: hop 1 (Chinese→English) is
saved but not scored, so it does not show where the pivot loses or gains.

**The English-original test sets may favour the pivot.** FLORES+ and
NTREX-128 both start from English, so a pivot through English may recover
some of the original wording. The NLLB pivot gain could partly reflect this.
The 50 Chinese-original diagnostics, which would test it, are not scored,
because their references have had no native-speaker check.

**The highest-scoring system does not answer the pivot question.** On
FLORES+ devtest OPUS-MT leads on every metric; on NTREX-128 it leads on
BLEU, chrF++ and COMETKiwi, while NLLB pivot is just above it on COMET-DA
(0.7868 vs 0.7858). It was run only as a pivot and its two hops are
dedicated bilingual models, so its lead mixes model quality with the route.

**Metrics agree on direction, not on every rank.** BLEU and chrF++ agree on
the direction of both pivot effects, and so do the supplementary point
estimates. Below OPUS the order depends on the metric, in two places: the
supplementary COMETKiwi alone puts M2M100 direct second (by 0.003, a point
estimate with no test), and the two primary metrics disagree on the last
two places (BLEU puts NLLB direct above M2M100 pivot, 10.36 vs 10.22;
chrF++ puts it below, 38.83 vs 38.97). (Corrected in PR #43: PR #42 called
the COMETKiwi gap the one disagreement.)

**Human and LLM judgements are weak evidence here.** The blind human
labels lean towards the NLLB pivot (28 to 18) without significance
(p = 0.18), the same direction as chrF++. The three three-round LLM judges
(kimi, minimax, Jev) agree with the one Turkish-only annotator at
final-label κ 0.2031 to 0.2749; the exploratory blinded Claude judge, run
on round 1 only, reached 0.425 (95% CI 0.2405 to 0.6095), an interval that
overlaps kimi's round-1 κ (0.3668, 0.1705 to 0.563). A judge that is more
consistent under the A/B swap (minimax, Jev) does not agree with the human
any better than kimi, and leaving out REVIEW items does not lift any judge
to 0.60. Because the human read only Turkish and the judges read the
Chinese source, the two measure different things; no system comparison
rests on either.

**Decoding.** Beam 4 scored above greedy for every system on BLEU and
chrF++, but the chrF++ gain is significant for three of five systems only,
and beam 8 added nothing significant. Pivoting roughly doubles the time per
sentence in both families (descriptive, one GPU).

## Reproducibility and limitations

**Reproducibility.** Omar's translation and BLEU/chrF++ runs are recorded
with run manifests and SHA-256 hashes (PR #11, merged 12 December 2026); Abdullah's METEOR/COMETKiwi/COMET-DA file (`results/comet_meteor/`, PR #18)
was scored outside that pipeline: it has no run manifest and is not in the
handoff manifest.
Prediction files are kept private per FLORES+ terms and are not
committed. The final-stage submission check passes with the handoff
manifest (43/43 files: the 38 under `outputs/translations/`, the three
human-label files and the two judge files `results/kappa_report.json` and
`results/judgments_safe/run_20261213T192551Z.json`, added on 2026-12-14;
`results/handoff_manifest.json`). A rerun of the
NLLB direct devtest run on the same GPU reproduced all 1,012 hypotheses
exactly (string match after whitespace stripping, in id order;
`outputs/translations/m3_nllb_direct_repro_comparison.json`).
Decoding is beam search with `do_sample=False`, so it uses no sampling
seed; reproduction needs the same weights, inputs, batch composition
(batch 8) and GPU kernels. Seeds: `test_300` stratification 20261214,
paired bootstrap 42, Fleiss' κ bootstrap 20261214 (unused: one judge) and
mock-judge data 20261214; the blind A/B draw uses `secrets.SystemRandom()`
on purpose (unpredictable sides), and retry jitter affects timing only
(`README.md`, "Seeds and Randomness"). The models are loaded at the Hub
revisions pinned in `outputs/translations/model_revisions.json`.
A rerun of the diagnostics translation runs on a second GPU (RTX 5070 Ti)
gave identical intermediate English for all 8 pivot runs (SHA-256 match,
hashes only, no scores; `results/ntrex128/REPORT.md` §5). The pipeline
commands are in `docs/reproducibility.md`. After the deadline (PR #42),
the NTREX-128 beam-4 predictions of M2M100 (direct and pivot) and the
OPUS-MT pivot were committed (`results/ntrex128/predictions/`, CC BY-SA
4.0 like NTREX-128); `scripts/recompute_ntrex_metrics.py` checks their
SHA-256 against `results/ntrex128/MANIFEST.json` and re-scores them on a
CPU: BLEU 8.2834, 7.6406 and 10.4813 and chrF++ 36.2811, 35.1655 and
38.8754, equal to `results/ntrex128/metrics/ntrex_zh2tr_beam4.csv`, and
the three paired-bootstrap comparisons equal
`ntrex_zh2tr_beam4_bootstrap.json`. The NLLB predictions are not committed,
so the NLLB rows cannot be re-scored from this repository.
`results/addendum_manifest.json` holds the SHA-256 of every post-deadline
result file, which `scripts/verify_submission.py` checks beside the 43
handoff files.

**Limitations.** One language pair; one main test set (FLORES+ devtest),
with NTREX-128 as an exploratory second test set; small models
(≤600M parameters for the multilingual systems); absolute scores are low,
as expected for Chinese→Turkish with models of this size. METEOR,
COMETKiwi and COMET-DA were scored outside the run pipeline and have no
confidence intervals, because their per-segment scores are not committed,
so differences on those three metrics are point estimates, and both COMET models are treated
as likely out-of-distribution for Chinese→Turkish. FLORES+ is translated
primarily from English, so the Chinese source and the Turkish reference
share an English original, which may favour the pivot systems. Reverse
(Turkish→Chinese) results exist for NTREX-128 only, with NLLB only, and
are exploratory; the reverse direction was not run on FLORES+. Speed is
descriptive: batch-amortised times on one GPU. Diagnostic-suite results
are not reported. Human evaluation rests on a single annotator who is
also a team member and who judged the Turkish output only (no hop-2
check against the intermediate English); its 60 headline pairs give a
non-significant result (p = 0.18). Its A/B mapping was rebuilt by exact
text match because the key file could not be found, and one diagnostic
pair's orientation is undetermined (byte-identical candidates, labelled
`TIE`). The human-vs-LLM κ (0.2749, warning band,
`results/kappa_report.json`) comes from one
batched judge (`v1-batch-terse`); the pre-registered council (Fleiss') κ
could not be computed, because only one judge ran. The
human labels are blind monolingual Turkish judgements, while the judge
reads the Chinese source, so the human-vs-judge κ compares different
constructs and is a sanity check, not bilingual calibration; the
professor's request for Cohen's κ per direction against independent
bilingual judgements (`presentation/README.md`) is therefore not met in
this submission. To judge them, the 60 FLORES+ devtest sources and their
candidate translations were sent to NVIDIA NIM on a free key (the kimi and
minimax judges), to Claude Code subagents (the blinded judge) and, after
the deadline, to TypeSafe AI (the Jev judge); the round-3 calls also sent
the Turkish references. No text from these calls is committed: only
text-free per-item exports (ids, labels, hashes, in
`results/judgments_safe/`) and aggregates. The team did not verify whether
these services retain inputs or use them for training (see Ethics and data
use). (Corrected after the deadline, PR #43: the earlier wording said
nothing from these calls is committed and did not mention the references.) No reported result tests meaning preservation, and so the
pivot-loss hypothesis, directly: the human labels are blind monolingual
Turkish preferences made without the Chinese source, the diagnostic suites
are not scored, and hop 1 (Chinese→English) is saved but not scored.
CH2TR has no model of its own: every system is a pretrained public
checkpoint, and nothing was trained or fine-tuned (`docs/decisions.md`,
2026-12-08 entry on LoRA and fine-tuning). The fluency means (pivot 3.17,
direct 2.85) are descriptive, with no significance test.

### Deviations from the frozen protocol

Each deviation from `experiments/PROTOCOL.md` (v1.1) below is recorded in
`docs/decisions.md` at the line given.

- **Reverse direction:** the reverse (Turkish→Chinese) systems of
  PROTOCOL §2 were not run on FLORES+; Turkish→Chinese is reported on
  NTREX-128 only, with NLLB only, as exploratory (`docs/decisions.md:137`).
- **Latency:** PROTOCOL §4 asks for per-sentence wall-clock latency in the
  ablation; the run manifests record batch-amortised time (batch size 8),
  which the Speed section reports (`docs/decisions.md:138`).
- **COMET confidence intervals:** the COMET paired bootstrap
  (`--with-comet`, PROTOCOL §5) was not run, because the per-segment COMET
  scores are not committed; CIs are reported for sentence-level chrF++ only
  (`docs/decisions.md:134`). With no committed run record either, COMETKiwi,
  the protocol's primary neural metric (§5), is reported as supplementary,
  beside COMET-DA and METEOR; the conclusions rest on BLEU and chrF++.
- **Judge council and κ:** PROTOCOL §6 asks for a council (NIM and
  Claude must agree on FLORES+ items), one item per call, and its κ. The
  live runs used NIM alone (Claude and Gemini were not run), so Fleiss'
  κ is not applicable (one judge) (`docs/decisions.md:166`). Because the
  NIM free tier answered about one call at a time (about 70–220 s per
  single-item call, HTTP 429 on concurrent calls), Raouf approved a
  batched prompt, `v1-batch` (10 items per call): the v1 text
  word for word inside a batch wrapper, strict JSON keyed by item id,
  every id validated exactly once per round, and invalid or missing
  items asked again in halves, then one at a time
  (`docs/decisions.md:165`). Items in one call can influence each other,
  so a κ from it is a batched-prompt κ, not a `v1` κ. The
  `v1-batch-terse` run (5 items per call, no rationale) finished all
  three rounds at 00:13:44 TST on 14 December; the reported κ
  (`results/kappa_report.json`) comes from this one judge, and the
  pre-registered council Fleiss' κ is not computable
  (`docs/decisions.md:179`; run details in
  `results/judge_run_status_2026-12-13.md`). With Turkish-only human
  labels, the human-vs-judge κ is a sanity check, not bilingual
  calibration.
- **Diagnostic suites:** not scored and not reported, because their
  references still await the outside native-speaker check that must come
  first (`docs/decisions.md:130`).
- **Human labels:** the A/B mapping was rebuilt by exact text match
  instead of the key-based export, because the key file could not be found
  (`docs/decisions.md:145`); the separate hop-2 (English→Turkish) pass was
  not run, so the verdicts are monolingual Turkish judgements
  (`docs/decisions.md:147`).
- **Beam 8:** an exploratory sweep beyond the prespecified greedy vs beam-4
  ablation; beam 4 stays the official setting, and the sweep selects no
  beam (`docs/decisions.md:133`).

## Ethics and data use

*(Post-deadline addendum, PR #42: this section collects facts stated
elsewhere in this report, `README.md` and `docs/decisions.md`.)*

- **Gated test data.** FLORES+ v5.0 is CC BY-SA 4.0 but gated, and its
  gate terms forbid re-hosting the text where web crawlers can reach it.
  No FLORES+ text is committed, only ids, hashes, settings and scores;
  `tests/test_no_flores_text_committed.py` checks the tracked files. NTREX-128
  (CC BY-SA 4.0) is committed with attribution, and so are the M2M100 and
  OPUS-MT predictions on it.
- **Services that received FLORES+ text.** To judge them, the 60 FLORES+
  devtest sources and their candidate translations went to NVIDIA NIM on a
  free key (kimi and minimax), to Claude Code subagents (the blinded judge,
  round 1 only) and, after the deadline, to TypeSafe AI (Jev). Round 3 is
  reference-aware (`docs/judging.md`), so the kimi, minimax and Jev runs,
  which all finished round 3, also sent the 60 FLORES+ Turkish references.
  The Jev data-use decision is dated 2026-12-11 in `docs/decisions.md`, but
  that entry was first committed on 14 December 2026, after the deadline,
  and no commit of the earlier date backs it. Gemini never received FLORES+
  text (2026-12-08 decision). Inside the team, FLORES+-derived model outputs
  (candidate translations and intermediate English) were shared on a
  private team Google Drive, which held no source file (`docs/decisions.md`,
  2026-12-13). The team did not verify whether these services retain inputs
  or train on them.
- **Human annotation.** One team member, a native Turkish speaker, labelled
  the blind pairs; the labels hold no personal data, and the free-text
  notes are withheld because some quote candidate text.
- **AI assistance, disclosed.** The MQM tags and the Turkish spot check are
  AI-assisted and provisional; 49 diagnostic items were drafted with a tool
  and are unchecked; the blinded Claude judge is the same model family as
  the coding assistant used to build the pipeline.
- **Licences and cost.** NLLB-200 (CC BY-NC 4.0) and COMETKiwi
  (CC BY-NC-SA 4.0) are non-commercial; this is coursework. The kimi and
  minimax runs used a free NVIDIA NIM key; Jev was paid (about USD 0.0104 at
  the list price, `results/exploratory_judges/jev/run_metadata.json`); no
  tier or cost is recorded for the blinded Claude judge, which ran as Claude
  Code subagents.
- *(Ethics bullets corrected in PR #43: PR #42 left out the round-3
  references and the team Drive, called every judge run except Jev free
  tier, and gave the Jev decision date without its commit caveat.)*

## Conclusion

*(Post-deadline addendum, PR #42: a summary of the results above.)*

1. **Pivot or direct:** it depends on the model. With the same weights, an
   English pivot helped NLLB-200 600M (+1.87 sentence-level chrF++) and hurt
   M2M100 418M (−1.04) on FLORES+ devtest. The OPUS-MT pivot scored highest
   overall, but as a pivot-only system it does not separate model from
   route.
2. **Robustness:** the direction of both pivot effects holds on BLEU and
   chrF++ and on NTREX-128; beam 4 scored above greedy for every system, with
   a significant chrF++ gain for three of five; below OPUS-MT the order of
   systems depends on the metric. The English-original test sets may favour
   the pivot, and the Chinese-original diagnostics that would test this are
   not scored.
3. **Cost:** the pivot roughly doubles decoding time per sentence in both
   families (descriptive, one GPU); the OPUS-MT pivot was also the fastest
   system.

The human and LLM-judge evidence is directional only. The next steps are
in `README.md`, "Future Work".

## Sources

- BLEU (`13a`) and chrF++ (`word_order=2`): `outputs/translations/metrics_m3_devtest_1012.csv`; beam sweep: `outputs/translations/metrics_m3_test_300_cross_beam_exploratory.csv` (Omar Alzyod, PR #11, merged 12 December 2026).
- Paired bootstrap: `outputs/translations/bootstrap_m3_devtest_1012.json` and `outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json` (PR #11). Holm-adjusted p-values: `docs/MEMBER3_TRANSLATION_RESULTS.md` §12 (computed in Omar Alzyod's handoff; no committed script computes them; recomputable from the raw `p_value` fields of the two JSON files).
- Runaway-output audit (text-free): `outputs/translations/m3_max_token_flag_analysis.json` (PR #11).
- METEOR, COMETKiwi and COMET-DA: `results/comet_meteor/flores_all_systems_comet_meteor.csv` (Abdullah Gamal's run, PR #18; supplementary: scored outside the run pipeline, not reproducible from this repository, not in the handoff manifest, no CIs). Its BLEU, chrF++ and n equal Omar's committed `metrics_m3_devtest_1012.csv` and `metrics_m3_test_300_ablation.csv` on all 15 rows (`results/comet_meteor/README.md`).
- NTREX-128: `results/ntrex128/metrics/ntrex_zh2tr_beam4.csv`, `ntrex_nllb_beam_sweep.csv` and `ntrex_tr2zh_beam4.csv` with their `*_bootstrap.json` files; COMET: `results/ntrex128/comet_metrics/ntrex128_all_systems_comet.csv` (the same rows: `results/comet_meteor/ntrex128_all_systems_comet.csv`; no METEOR on NTREX-128); run settings and hashes: `results/ntrex128/MANIFEST.json` (PR #9).
- Human evaluation: labels `evals/human_blind_labels.jsonl`, lock `results/human_blind_labels.sha256`, counts, fluency means and the sign test in `results/human_blind_reconstruction.json` (devtest_60 summary and blind-sheet totals); method in `evals/README.md` and `docs/decisions.md` (2026-12-13); sheet checks (700 of 700 never-edited cells equal to the sheet as sent, hop-2 verdict equal to the overall verdict in 100 of 100 rows): the check table in `evals/README.md`.
- LLM judge: live run status (run ids, prompt versions, rows written, stop reasons; counts only) in `results/judge_run_status_2026-12-13.md`; method and deviations in `docs/decisions.md` (2026-12-13, night entry). Complete-run κ report: `results/kappa_report.json` (`scripts/06_compute_kappa.py`), `results/review_queue.csv`, the text-free run export `results/judgments_safe/run_20261213T192551Z.json` and `figures/judging/`; per-round history: `results/kappa_rounds_partial.json` (`scripts/06b_round_kappa.py`); decision: `docs/decisions.md` (2026-12-14 entry).
- Exploratory and post-deadline judges: minimax `results/exploratory_judges/minimax/`; Jev `results/exploratory_judges/jev/` (κ report, `run_metadata.json` from `scripts/make_jev_run_metadata.py`, per-call token log `usage.jsonl`); safe exports `results/judgments_safe/run_20261213T214517Z.json` (minimax) and `results/judgments_safe/run_20261214T074301Z.json` (Jev); all judge κ recomputed by `scripts/recompute_kappa.py` into `results/exploratory_judges/kappa_recompute.json`.
- NTREX-128 re-scoring (post-deadline): predictions `results/ntrex128/predictions/`, `scripts/recompute_ntrex_metrics.py`, output `results/ntrex128/recompute_m2m100_opus.json`; hashes of all post-deadline result files: `results/addendum_manifest.json`.
- Speed: `latency_summary` in `outputs/translations/<system>/test_300/beam4/run-manifest.json`; rerun: `outputs/translations/m3_nllb_direct_repro_comparison.json`.
- Figures: `figures/member3/`, generated by `python -m ch2tr.translation.make_m3_figures` from the files above (see `figures/README.md`).

## References

Published sources for the metrics, models, test sets and statistics used above. Ids in brackets are the Hugging Face checkpoints used (model table in `README.md`).

Metrics
- Papineni et al. (2002). Bleu: a Method for Automatic Evaluation of Machine Translation. Proceedings of the 40th Annual Meeting of the ACL, pp. 311–318. ACL Anthology P02-1040.
- Post (2018). A Call for Clarity in Reporting BLEU Scores. Proceedings of the Third Conference on Machine Translation, pp. 186–191. ACL Anthology W18-6319 (sacreBLEU).
- Popović (2015). chrF: character n-gram F-score for automatic MT evaluation. Proceedings of the Tenth Workshop on Statistical Machine Translation, pp. 392–395. ACL Anthology W15-3049.
- Popović (2017). chrF++: words helping character n-grams. Proceedings of the Second Conference on Machine Translation, pp. 612–618. ACL Anthology W17-4770.
- Banerjee and Lavie (2005). METEOR: An Automatic Metric for MT Evaluation with Improved Correlation with Human Judgments. Proceedings of the ACL Workshop on Intrinsic and Extrinsic Evaluation Measures for MT and/or Summarization, pp. 65–72. ACL Anthology W05-0909.
- Rei et al. (2022a). COMET-22: Unbabel-IST 2022 Submission for the Metrics Shared Task. Proceedings of the Seventh Conference on Machine Translation, pp. 578–585. ACL Anthology 2022.wmt-1.52 (`Unbabel/wmt22-comet-da`).
- Rei et al. (2022b). CometKiwi: IST-Unbabel 2022 Submission for the Quality Estimation Shared Task. Proceedings of the Seventh Conference on Machine Translation, pp. 634–645. ACL Anthology 2022.wmt-1.60 (`Unbabel/wmt22-cometkiwi-da`).

Models
- NLLB Team et al. (2022). No Language Left Behind: Scaling Human-Centered Machine Translation. arXiv:2207.04672 (`facebook/nllb-200-distilled-600M`).
- Fan et al. (2021). Beyond English-Centric Multilingual Machine Translation. Journal of Machine Learning Research 22(107), pp. 1–48 (`facebook/m2m100_418M`).
- Tiedemann and Thottingal (2020). OPUS-MT – Building open translation services for the World. Proceedings of the 22nd Annual Conference of the European Association for Machine Translation, pp. 479–480. ACL Anthology 2020.eamt-1.61 (the `Helsinki-NLP/opus-mt-*` models).

Test sets
- Goyal et al. (2022). The Flores-101 Evaluation Benchmark for Low-Resource and Multilingual Machine Translation. Transactions of the ACL 10, pp. 522–538. DOI 10.1162/tacl_a_00474 (the FLORES benchmark; the release used here is `openlanguagedata/flores_plus` v5.0).
- Federmann, Kocmi and Xin (2022). NTREX-128 – News Test References for MT Evaluation of 128 Languages. Proceedings of the First Workshop on Scaling Up Multilingual Evaluation, pp. 21–24. ACL Anthology 2022.sumeval-1.4.
- Barrault et al. (2019). Findings of the 2019 Conference on Machine Translation (WMT19). Proceedings of the Fourth Conference on Machine Translation (Volume 2: Shared Task Papers, Day 1), pp. 1–61. ACL Anthology W19-5301. (Source of the English originals of NTREX-128.)

Statistics and judging
- Koehn (2004). Statistical Significance Tests for Machine Translation Evaluation. Proceedings of EMNLP 2004, pp. 388–395. ACL Anthology W04-3250 (paired bootstrap).
- Holm (1979). A Simple Sequentially Rejective Multiple Test Procedure. Scandinavian Journal of Statistics 6(2), pp. 65–70 (Holm correction).
- Cohen (1960). A Coefficient of Agreement for Nominal Scales. Educational and Psychological Measurement 20(1), pp. 37–46. DOI 10.1177/001316446002000104.
- Fleiss (1971). Measuring nominal scale agreement among many raters. Psychological Bulletin 76(5), pp. 378–382. DOI 10.1037/h0031619.
- Landis and Koch (1977). The Measurement of Observer Agreement for Categorical Data. Biometrics 33(1), pp. 159–174. DOI 10.2307/2529310 (the agreement bands used as vocabulary in `README.md`).
- McHugh (2012). Interrater reliability: the kappa statistic. Biochemia Medica 22(3), pp. 276–282. DOI 10.11613/BM.2012.031.
- Verga et al. (2024). Replacing Judges with Juries: Evaluating LLM Generations with a Panel of Diverse Models. arXiv:2404.18796 (PoLL, the judge-council design).
