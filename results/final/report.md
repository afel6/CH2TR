# CH2TR Final Report

> Status (12 December 2026): the automatic-metric results below are final. BLEU and chrF++ are verified against Omar's committed result files; METEOR, COMETKiwi and COMET-DA are Abdullah's final values, whose results file is not yet in the repository. Sections marked `[TODO: …]` are waiting on the named team member.

## Direct vs English-pivot machine translation, Simplified Chinese → Turkish

We compared direct Chinese→Turkish translation against English-pivot
translation (Chinese→English→Turkish) for three model families — NLLB-600M,
M2M100, and OPUS-MT (pivot only) — on FLORES+ devtest (1,012 sentences),
with beam width 4 as the official setting. Systems were scored with
sacreBLEU, chrF++, METEOR, COMETKiwi (reference-free) and COMET-DA
(reference-based).

| System | BLEU | chrF++ | METEOR | COMETKiwi | COMET-DA |
|---|---|---|---|---|---|
| OPUS pivot | 14.04 | 43.26 | 0.3086 | 0.7800 | 0.8212 |
| NLLB pivot | 11.69 | 40.78 | 0.2756 | 0.7736 | 0.8149 |
| M2M100 direct | 10.95 | 40.04 | 0.2633 | 0.7765 | 0.8028 |
| NLLB direct | 10.36 | 38.83 | 0.2509 | 0.7633 | 0.7972 |
| M2M100 pivot | 10.22 | 38.97 | 0.2523 | 0.7499 | 0.7855 |

**Main finding.** The OPUS English-pivot system leads on all five metrics,
and its chrF++ lead over every other system is significant under a
3,000-resample paired bootstrap on sentence-level chrF++ (p < 0.001 in all
four comparisons; BLEU was not bootstrapped). Pivoting through English
helped NLLB clearly (BLEU 10.36 → 11.69) but hurt M2M100 slightly
(10.95 → 10.22; both changes significant on chrF++, p < 0.001), so "pivot is
better" is model-dependent, not a universal rule. Below OPUS, the ranking
depends on the metric: COMETKiwi ranks M2M100 direct second (by 0.003,
with no confidence interval), while BLEU, chrF++, METEOR and COMET-DA rank
NLLB pivot second — a reminder that a single metric would have told an
incomplete story.

**Beam width.** On the 250 FLORES+ items of `test_300` (a sample of
devtest, so this sweep is exploratory), beam 4 beat greedy (beam 1) for
every system on every metric (point estimates: BLEU and chrF++ from Omar's
files, METEOR, COMETKiwi and COMET-DA from Abdullah's results; the chrF++
bootstrap gain is significant at p < 0.05, uncorrected, for three of the
five systems), and OPUS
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
run (`experiments/PROTOCOL.md` §4), and nothing in this sweep changes that
choice.

**Human evaluation.** [TODO: Raşit — 100 blind A/B pairs (60 devtest +
40 diagnostic, NLLB direct vs NLLB pivot, beam 4, shuffled, system identity
hidden) judged by Raşit Isaoglu, the team's linguistics lead and a native
Turkish speaker. Label all 100 pairs (the export tool requires them), but
report only the 60 devtest pairs: insert their preference counts,
fluency means, and Cohen's kappa vs the judge once labels lock.
The 40 diagnostic pairs are not reported (see Error analysis). State
plainly that the annotator is a team member, not an independent external
annotator.]

**LLM-as-a-Judge.** [TODO: Mohamed — judge verdicts + kappa_report.json.
Fallback wording if the live run does not land tonight: "The judge council
was smoke-tested end-to-end on synthetic data (22/22 checks) but no live
verdicts on FLORES+ items are reported in this submission."]

**Error analysis.** [TODO: Raşit — MQM table + contrast cases, from
FLORES+ devtest items only.] Diagnostic-suite results (50 primary + 10
reverse items) are not reported in this submission: the suites'
references still await the outside native-speaker check that protocol
v1.1 (`experiments/PROTOCOL.md` §7) requires before they are scored.

**Reproducibility.** Omar's translation and BLEU/chrF++ runs are recorded
with run manifests and SHA-256 hashes (PR #11, merged 12 December 2026); Abdullah's
METEOR/COMETKiwi/COMET-DA results file is not yet in the repository.
Prediction files are kept private per FLORES+ terms and are not
committed. The final-stage submission check passes with the handoff
manifest (38/38 files, `results/handoff_manifest.json`).

**Limitations.** One language pair, one test set, small models
(≤600M parameters for the multilingual systems); absolute scores are low,
as expected for Chinese→Turkish with models of this size. METEOR,
COMETKiwi and COMET-DA have no confidence intervals yet, so differences on
those three metrics are point estimates, and both COMET models are treated
as likely out-of-distribution for Chinese→Turkish. FLORES+ is translated
primarily from English, so the Chinese source and the Turkish reference
share an English original, which may favour the pivot systems. Reverse
(Turkish→Chinese), latency and diagnostic-suite results are not reported
here. Human evaluation rests on a single annotator who is also a team
member.

## Sources

- BLEU (`13a`) and chrF++ (`word_order=2`): `outputs/translations/metrics_m3_devtest_1012.csv`; beam sweep: `outputs/translations/metrics_m3_test_300_cross_beam_exploratory.csv` (Omar Alzyod, PR #11, merged 12 December 2026).
- Paired bootstrap: `outputs/translations/bootstrap_m3_devtest_1012.json` and `outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json` (PR #11).
- Runaway-output audit (text-free): `outputs/translations/m3_max_token_flag_analysis.json` (PR #11).
- METEOR, COMETKiwi and COMET-DA: Abdullah Gamal's run. Its BLEU, chrF++ and n were checked against Omar's files on 2026-12-12 and match on all 15 runs; the results file is not yet in the repository.
