# CH2TR: Direct vs. English-Pivot Chinese-to-Turkish Machine Translation

CH2TR compares **direct translation** (Simplified Chinese `zh → tr`) with **English-pivot translation** (`zh → en → tr`) using pretrained models. This submission answers three questions: does an English pivot help or hurt Chinese→Turkish quality, and does the answer depend on the model family? Do the findings hold across metrics, decoding settings and a second test set? What does the pivot cost in decoding time? English is never the source or the final target.

- **Final report:** [results/final/report.md](results/final/report.md) (published sources for the metrics, models, test sets and statistics: [References](results/final/report.md#references))
- **Submission and fresh-clone verification:** [SUBMISSION.md](SUBMISSION.md)
- **Presentation (Monday 14 December 2026):** [presentation/CH2TR_Presentation.pptx](presentation/CH2TR_Presentation.pptx) (deck) | [presentation/SLIDE_OUTLINE.md](presentation/SLIDE_OUTLINE.md) | [presentation/SPEAKER_SCRIPT.md](presentation/SPEAKER_SCRIPT.md)
- **Frozen experiment protocol:** [experiments/PROTOCOL.md](experiments/PROTOCOL.md)

## Motivation: Why Direct vs. English Pivot Matters

1. **The Typological Hook:** Simplified Chinese and Turkish sit across a deep typological divide (isolating SVO vs. agglutinative SOV), yet they share pragmatic and grammatical distinctions that **English does not encode**: fine-grained kinship (`dayı` / `amca` vs. `舅舅` / `叔叔`), formal vs. informal second-person register (`您` ↔ `siz` vs. English `you`), hearsay/inferential evidentiality (`听说` ↔ Turkish `-miş` vs. English simple past), and honorific classifiers (`一位`).
2. **The Pivot-Loss Hypothesis:** Routing Chinese through an English pivot (`zh → en → tr`) risks erasing these distinctions in hop 1, before Turkish ever sees the sentence. Every pivot run saves its intermediate English, with a SHA-256 hash in its run manifest, so hop 1 can be inspected; this submission does not score hop 1.
3. **Why Surface Metrics Can Lie:** Standard `13a` BLEU over-penalizes Turkish agglutinative morphology and fails outright on unspaced Chinese characters (measured with sacreBLEU `2.6.0`: identical Chinese scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**). We pair `chrF++` (`word_order=2`) and reference-free `COMETKiwi` with a PoLL-inspired judge council (NIM + Claude on every FLORES+ item, Gemini on team diagnostics only; stateless Rounds 1–3, A/B swap remapping) and a blinded human evaluation protocol (`evals/README.md`) whose 60 FLORES+ devtest pairs are the headline set. The human evaluation is done and its labels are hash-locked; the council is implemented and tested offline, and one of its judges (NIM) ran live after the deadline (the LLM judge item below).
4. **Headline Results (FLORES+ devtest, 1,012 sentences, beam 4):**
   - *Direct vs. Pivot on FLORES+ devtest (1,012):* pivoting helps NLLB and hurts M2M100 (the two matched direct/pivot pairs); the best system overall is the OPUS-MT English pivot, a pivot-only reference with no direct counterpart, which leads on all five metrics (BLEU **14.04**, chrF++ **43.26**; METEOR, COMETKiwi and COMET-DA come from Abdullah Gamal's committed file, scored outside the run pipeline, without CIs). See [Results](#results-flores-devtest-1012-sentences-beam-4).
   - *Second test set (exploratory):* on NTREX-128 (1,997 sentences) both pivot effects keep their direction, and NLLB is also scored Turkish→Chinese. See the [final report](results/final/report.md#second-test-set-ntrex-128-exploratory).
   - *Diagnostic suites (50 primary + 10 reverse):* no automatic scores are reported, because the suites' references still await a native-speaker check; a provisional MQM review of their outputs is in `analysis/`.
   - *Blind human evaluation (NLLB direct vs. pivot, 60 FLORES+ devtest pairs, one annotator):* pivot preferred 28, direct preferred 18, tie 14; exact sign test on the 46 decisive pairs p = 0.18, not significant, so directional only. Mean Turkish fluency (1–5): pivot 3.17, direct 2.85 (descriptive; no significance test, because per-item fluency is not exported). See the [final report](results/final/report.md#human-evaluation-llm-judges-and-error-analysis).
   - *LLM judge (single judge, all three rounds, post-deadline addendum):* the NVIDIA NIM judge `moonshotai/kimi-k3.1-pro` (temperature 0) judged the 100 human-labelled items in all three rounds with the emergency batched prompt `v1-batch-terse` (5 items per call), because the free-tier key answered about one call at a time. The run finished at 00:13:44 TST on 14 December, after the 23:00 deadline; at the deadline `main` was `f0ab93c`, with no κ, so this is the second post-deadline addendum (the first gave a round-1 κ). The pre-registered council κ, the council Fleiss' κ of `experiments/PROTOCOL.md` §6, cannot be computed with one judge. On the FLORES+ devtest pairs, human label vs the judge's final label (rounds 1 and 2 must agree after A/B remapping, otherwise REVIEW): Cohen's κ = 0.2749 (95% CI 0.1033 to 0.4465, n = 60, McHugh band warning (<0.60, McHugh 2012 rule of thumb), observed agreement po = 0.4667) (`results/kappa_report.json`). The judge also changed its verdict on 14 of the 60 pairs when A and B were swapped (swap κ 0.3633). It agrees only weakly with the one annotator and is position-sensitive, so no result in this README rests on it; with Turkish-only labels the κ is a sanity check, not bilingual calibration. Runs: [`results/judge_run_status_2026-12-13.md`](results/judge_run_status_2026-12-13.md); see [Honest Limitations](#honest-limitations).
   - *Exploratory blinded third judge (post-deadline, round 1 only, n = 60):* on the FLORES+ devtest pairs, human vs a blinded Claude judge (`claude-opus-5-5` as isolated Claude Code subagents, the same model family as the coding assistant used to build this pipeline) κ = 0.425 (95% CI 0.2405 to 0.6095), human vs the NIM judge's round 1 0.3668, NIM vs Claude 0.3896, all in the warning band (`results/kappa_inter_judge_exploratory.json`); round 1 showed every pair as A = DIRECT, B = PIVOT, so a position bias both judges share is not separated from agreement. One Turkish-only annotator, temperature not controllable, blinding by instruction and audited afterwards; it changes no council κ (still undefined) and no system comparison. Method, limits and the other judges tried: [`results/third_judge_exploratory.md`](results/third_judge_exploratory.md).
   - *Second exploratory judge (post-deadline, all three rounds, n = 60):* NVIDIA NIM `minimaxai/minimax-m3.1-flash` (a different model family from the coding assistant, picked after the deadline from the free models tried) is much less position-biased than kimi (swap κ 0.6501, 5 of 60 flips, against 0.3633 and 14) but agrees with the human no better (final label κ 0.2199 against 0.2749, warning band; [`results/exploratory_judges/`](results/exploratory_judges/README.md)). The kimi κ stays the reported one; no Fleiss' κ across the three judges is computed.
   - *MQM error analysis (provisional, diagnostics only):* one primary MQM tag for each of 280 beam-4 diagnostic outputs (250 forward, 30 reverse) with hop attribution, four of six contrast cases and an AI-assisted 24-item Turkish spot check (`analysis/`); never pooled with FLORES+; independent bilingual check pending.

## What Is New

- **Task:** a controlled direct-vs-English-pivot comparison for Simplified Chinese→Turkish. The pivot effect is measured inside two model families that use the same weights for both routes (NLLB-200, M2M100), on FLORES+ devtest and on NTREX-128, plus NLLB Turkish→Chinese on NTREX-128.
- **Data we created:** 60 diagnostic items (50 Chinese-original in 10 categories, 10 reverse; 49 of them tool-drafted and unchecked; not scored), 100 blind A/B human preference labels (one team annotator, hash-locked) and 280 provisional, AI-assisted MQM tags with hop attribution (`analysis/`).
- **Not new:** the translation systems (pretrained, none fine-tuned), the benchmarks and the metrics.

## Results (FLORES+ devtest, 1,012 sentences, beam 4)

| System | BLEU | chrF++ | METEOR | COMETKiwi | COMET-DA |
|---|---|---|---|---|---|
| OPUS pivot (zh→en→tr) | **14.04** | **43.26** | **0.3086** | **0.7800** | **0.8212** |
| NLLB pivot | 11.69 | 40.78 | 0.2756 | 0.7736 | 0.8149 |
| M2M100 direct | 10.95 | 40.04 | 0.2633 | 0.7765 | 0.8028 |
| NLLB direct | 10.36 | 38.83 | 0.2509 | 0.7633 | 0.7972 |
| M2M100 pivot | 10.22 | 38.97 | 0.2523 | 0.7499 | 0.7855 |

METEOR, COMETKiwi and COMET-DA come from Abdullah Gamal's run (PR #18): [`results/comet_meteor/flores_all_systems_comet_meteor.csv`](results/comet_meteor/flores_all_systems_comet_meteor.csv). They were scored outside the repository's run pipeline (no run manifest or scoring script for them is committed), the file is not hash-locked in `results/handoff_manifest.json`, and these three columns have no confidence intervals ([results/comet_meteor/README.md](results/comet_meteor/README.md)).

OPUS pivot leads on all five metrics; its chrF++ lead over every other system is significant (paired bootstrap on sentence-level chrF++, 3,000 resamples, p < 0.001 in all four comparisons; BLEU was not bootstrapped). Pivoting helped NLLB and hurt M2M100: in sentence-level chrF++ mean difference, NLLB pivot − direct is +1.87 [95% CI +1.32, +2.42] and M2M100 direct − pivot is +1.04 [+0.59, +1.48] (`outputs/translations/bootstrap_m3_devtest_1012.json`). These p-values are uncorrected; the conclusions hold under Holm correction (final report). Protocol ablation (greedy vs. beam 4, on the 250 FLORES+ items of `test_300`): beam 4 beat greedy for every system on BLEU and chrF++ (and, in Abdullah's file, on METEOR, COMETKiwi and COMET-DA; point estimates), and the chrF++ bootstrap gain is significant at p < 0.05 (uncorrected) for 3 of 5 systems. Beam 8 gave no significant chrF++ gain over beam 4 (exploratory sweep on the 250 FLORES+ items of `test_300`: five same-system comparisons in a 105-pair bootstrap, smallest p = 0.467). METEOR, COMETKiwi and COMET-DA have no confidence intervals: their per-segment scores are not committed, so differences on them are point estimates. Prediction files are not committed (FLORES+ terms). The BLEU/chrF++ CSVs, bootstrap JSONs and the FLORES+ entries of the run manifests with hashes (`outputs/translations/*/runs_index.json`, which also hold the diagnostic runs) are on `main` since PR #11 was merged on 12 December 2026, hashed in `results/handoff_manifest.json`; METEOR, COMETKiwi and COMET-DA are in Abdullah Gamal's `results/comet_meteor/flores_all_systems_comet_meteor.csv` (PR #18), which the handoff manifest does not list; the BLEU, chrF++ and n in that file equal Omar's committed CSVs on all 15 rows. Full write-up, with the NTREX-128 second test set and decoding speed: [results/final/report.md](results/final/report.md).

## Beyond the Baseline

Baselines: the five pretrained systems (none fine-tuned) translating FLORES+ devtest at beam 4, scored with BLEU and chrF++ (`experiments/PROTOCOL.md`); they are the first two rows below. Every later row goes beyond the baselines. Status: **main result** = a finding in the final report; **exploratory** = reported and labelled exploratory; **protocol and tooling only** = built and tested, no result reported.

| Item | What it is | Evidence | Status |
|---|---|---|---|
| Direct vs. pivot in two model families | NLLB-600M and M2M100-418M each run direct and through English with the same weights, so the pivot effect is measured inside one model | [`metrics_m3_devtest_1012.csv`](outputs/translations/metrics_m3_devtest_1012.csv), [figure 03](figures/member3/03_direct_vs_pivot_nllb_m2m100.png) | Baseline (main result) |
| OPUS-MT pivot | Two bilingual OPUS-MT hops (`zh → en`, `en → tr`); no bilingual direct OPUS-MT `zh → tr` model exists | [`metrics_m3_devtest_1012.csv`](outputs/translations/metrics_m3_devtest_1012.csv) | Baseline (main result) |
| Decoding ablation | Greedy vs. beam 4 on the 250 FLORES+ items of `test_300` (protocol); beam 8 added as a sweep | [`metrics_m3_test_300_ablation.csv`](outputs/translations/metrics_m3_test_300_ablation.csv), [`metrics_m3_test_300_cross_beam_exploratory.csv`](outputs/translations/metrics_m3_test_300_cross_beam_exploratory.csv), [figure 13](figures/member3/13_beam8_vs_beam4_and_estimands.png) | Prespecified protocol ablation (greedy vs. beam 4, `experiments/PROTOCOL.md` §4); exploratory (beam 8) |
| Paired bootstrap | Sentence-level chrF++ mean differences with 95% CIs (3,000 resamples) and Holm correction | [`bootstrap_m3_devtest_1012.json`](outputs/translations/bootstrap_m3_devtest_1012.json), [figure 12](figures/member3/12_paired_bootstrap_ci.png), [`MEMBER3_TRANSLATION_RESULTS.md`](docs/MEMBER3_TRANSLATION_RESULTS.md) §12 | Main result (chrF++ only) |
| BLEU tokenisation | `13a` for Turkish targets, `zh` for Chinese targets; a test shows `13a` scoring identical Chinese at 0.00 | [`configs/evaluation/metrics.json`](configs/evaluation/metrics.json), [`tests/test_evaluation.py`](tests/test_evaluation.py) | Protocol and tooling (used for the NTREX-128 Turkish→Chinese scores) |
| METEOR, COMETKiwi, COMET-DA | Exact-match METEOR, reference-free COMETKiwi and reference-based COMET-DA beside BLEU and chrF++ | [Results table](#results-flores-devtest-1012-sentences-beam-4), [`flores_all_systems_comet_meteor.csv`](results/comet_meteor/flores_all_systems_comet_meteor.csv) | Reported (Abdullah's run, committed CSV; outside the run pipeline, no CIs) |
| Second test set: NTREX-128 | Five systems Chinese→Turkish at beam 4, an NLLB beam sweep, NLLB Turkish→Chinese, COMETKiwi and COMET-DA; 1,997 sentences | [`results/ntrex128/`](results/ntrex128/), [figure 11](figures/member3/11_flores_vs_ntrex128_comparison.png) | Exploratory |
| Speed | Batch-amortised seconds per sentence on one RTX 3060 | `test_300` beam-4 run manifests, [figure 06](figures/member3/06_decoding_latency.png), [figure 09](figures/member3/09_quality_vs_latency_tradeoff.png) | Exploratory (descriptive) |
| Leakage audit | NFC SHA-256 and character 5-gram check of dev, devtest and diagnostics against each other | [`data/leakage_audit.json`](data/leakage_audit.json) (`ZERO_OVERLAP_VERIFIED`) | Protocol and tooling (check passed) |
| Runaway-output audit | Text-free check of outputs that reach the token limit, confirmed by re-tokenising | [`m3_max_token_flag_analysis.json`](outputs/translations/m3_max_token_flag_analysis.json), [figure 10](figures/member3/10_max_token_flags.png) | Main result (quality check) |
| Identical rerun | A rerun of NLLB direct on devtest gave the same 1,012 hypotheses; a second GPU gave the same intermediate English for 8 pivot runs | [`m3_nllb_direct_repro_comparison.json`](outputs/translations/m3_nllb_direct_repro_comparison.json), [figure 14](figures/member3/14_nllb_direct_repro_comparison.png), [`results/ntrex128/REPORT.md`](results/ntrex128/REPORT.md) §5 | Protocol and tooling (check passed) |
| Reproducibility | Stdlib-only verifier, SHA-256 manifest of 43 result files, pinned model revisions, CI on Ubuntu and Windows with Python 3.11 and 3.12 | [`scripts/verify_submission.py`](scripts/verify_submission.py), [`results/handoff_manifest.json`](results/handoff_manifest.json), [`model_revisions.json`](outputs/translations/model_revisions.json), [`.github/workflows/`](.github/workflows/) | Protocol and tooling |
| Blind human evaluation | NLLB direct vs. pivot on 100 blind A/B pairs (60 FLORES+ devtest pairs are the headline), labelled by one annotator, exported and hash-locked; the A/B mapping was rebuilt by exact text match against the hashed predictions | [`evals/human_blind_labels.jsonl`](evals/human_blind_labels.jsonl), [`human_blind_labels.sha256`](results/human_blind_labels.sha256), [`human_blind_reconstruction.json`](results/human_blind_reconstruction.json), [`evals/README.md`](evals/README.md) | Main result, directional only (devtest: pivot 28, direct 18, tie 14; sign test p = 0.18) |
| Judge council | PoLL-style council: three stateless rounds, A/B swap remapping, kappa statistics; Gemini never sees FLORES+ | [`src/ch2tr/judging/`](src/ch2tr/judging/), [`scripts/05_run_judges.py`](scripts/05_run_judges.py), [`docs/judging.md`](docs/judging.md) | Protocol and tooling (tested offline with mock judges). Only NIM ran live, after the deadline: human-vs-LLM κ 0.2749, warning band (`results/kappa_report.json`; Turkish-only labels, so a sanity check); the council Fleiss' κ cannot be computed with one judge |
| Diagnostic suites | 50 Chinese-original items in 10 categories, plus 10 reverse items | [`data/diagnostics/`](data/diagnostics/) | Protocol and tooling only (built, not scored: references await a native check) |
| MQM error analysis | One primary MQM tag per beam-4 diagnostic output (250 forward, 30 reverse), hop-1/hop-2 attribution for pivot outputs | [`analysis/mqm_error_table.md`](analysis/mqm_error_table.md), [`docs/error_analysis.md`](docs/error_analysis.md) | Exploratory (provisional; team diagnostics only; bilingual check pending) |

## Data Access and Preprocessing

FLORES+ text is not in this repository. FLORES+ v5.0 is CC BY-SA 4.0 but gated, and its gate terms forbid re-hosting it where web crawlers can reach it. What is committed instead: the split id files with a SHA-256 hash of every source and reference (`data/splits/*.ids.jsonl`), the split manifest (`data/splits/split_manifest.json`), the leakage certificate (`data/leakage_audit.json`) and the team's own diagnostics (`data/diagnostics/`).

[`scripts/01_prepare_flores.py`](scripts/01_prepare_flores.py) does the preprocessing:

1. It loads `cmn_Hans`, `tur_Latn` and `eng_Latn` for `dev` and `devtest`, and stops unless the three languages have the same length, the counts are 997 and 1,012, and the ids align row by row.
2. It strips surrounding whitespace from every sentence. There is no other cleaning: the text is not lower-cased or rewritten.
3. It draws `test_300`: 250 devtest items stratified by FLORES+ domain × source-length tercile (`random.Random(20261214)`), plus the 50 primary diagnostics.
4. It runs the leakage audit on NFC-normalised text (exact SHA-256 and character 5-gram similarity; dev ∩ devtest, diagnostics ∩ dev ∪ devtest) and stops on any overlap. Method: [docs/dataset.md](docs/dataset.md).
5. It writes `data/raw/{dev_997,devtest_1012,test_300}.jsonl` (gitignored), the id and hash files and the split manifest.

The raw text (as downloaded) and the cleaned text (`data/raw/*.jsonl`) differ only by the stripped surrounding whitespace (`load_flores_split` in `src/ch2tr/data/flores.py`). Neither is committed, because the FLORES+ gate terms forbid re-hosting the text; `data/splits/*.ids.jsonl` holds the SHA-256 of every cleaned source and reference.

To rebuild with your own access, accept the terms on the [FLORES+ dataset page](https://huggingface.co/datasets/openlanguagedata/flores_plus), run `hf auth login`, then run the script with the audit and split files sent to the gitignored `.cache/`, so the committed copies stay as they are:

```bash
.venv/bin/python scripts/01_prepare_flores.py --leakage-audit .cache/leakage_audit.json --splits-dir .cache/splits   # Windows: .venv\Scripts\python
```

Then compare `.cache/splits/*.ids.jsonl` with `data/splits/`: matching hashes show that the rebuilt text is the text that was scored.

> **Critical `cmn_Hans` Trap:** In `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, **gated**), Simplified Chinese is **`cmn_Hans`**, **NOT** `zho_Hans`. Calling `load_dataset('openlanguagedata/flores_plus', 'zho_Hans')` **fails**. Keep the two code systems separate: FLORES+ dataset loads use `cmn_Hans` / `tur_Latn`, and NLLB model codes use `zho_Hans` / `tur_Latn`. (sacreBLEU's `flores200` tokenizer takes no language code and is not used: BLEU uses `13a` for Turkish targets and `zh` for Chinese targets.)

| Split / Suite | Source | Size | Role | Cleaning & Leakage Policy |
|---|---|---:|---|---|
| FLORES+ `dev` | `openlanguagedata/flores_plus` (`cmn_Hans`, `tur_Latn`, `eng_Latn`) | 997 | Not used by any translation or scoring run (nothing is tuned); its id hashes serve the leakage audit and the judge runner's FLORES+ guard | Never train on FLORES+; raw text excluded from Git |
| FLORES+ `devtest` | `openlanguagedata/flores_plus` (`cmn_Hans`, `tur_Latn`, `eng_Latn`) | 1,012 | Frozen held-out test | Verified ID alignment; NFC SHA-256 + character 5-gram leakage audit done: `ZERO_OVERLAP_VERIFIED` (`data/leakage_audit.json`, audit v1.1) |
| `test_300.jsonl` | 250 stratified `devtest` + 50 primary diagnostics | 300 | Judge council & decoding sweep | Proportional across FLORES+ domain × devtest length terciles (`random.Random(20261214)`) |
| Primary diagnostics | `data/diagnostics/zh_tr_diagnostics.jsonl` | 50 | 10 categories × 5 | 10 fixed seeds + 40 tool-drafted marked `unchecked` pending spot check |
| Reverse diagnostics | `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | 10 | `tr → zh` stress test | Gender × 4, kinship reverse × 3, politeness reverse × 3 (unchecked) |

See [docs/dataset.md](docs/dataset.md) for NTREX-128 verified filenames (`data/splits/ntrex_filenames.json`) and the unpopulated OPUS zh–tr placeholder (`data/splits/opus_zh_tr.json`, no corpus listed; no OPUS corpus is used). The NTREX-128 runs are described in [results/ntrex128/README.md](results/ntrex128/README.md).

## Automatic Metrics & Why We Use Them

| Metric | Setting | Why We Use It & Caveats |
|---|---|---|
| **sacreBLEU** (`2.6.0`) | `13a` (`tr` target); **`--tokenize zh` mandatory** (`zh` target) | Standard lexical baseline. **Measured trap (sacreBLEU 2.6.0):** identical Chinese scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**. Scoring runs use Python 3.12 only (`04_eval_metrics.py` refuses others; CPython 3.12 changed float `sum()` via Neumaier summation); CI also runs 3.11 for unit tests. |
| **chrF++** | `word_order=2` | Gives partial credit for Turkish agglutinative suffixes where word-level BLEU over-penalizes valid inflections. |
| **COMETKiwi** | `Unbabel/wmt22-cometkiwi-da` (CC-BY-NC-SA, **gated**) | **Primary neural metric** (reference-free quality estimation). **Caveat (unverified):** its card does not list training pairs, so `zh → tr` is treated as likely out-of-distribution. |
| **COMET-da** | `Unbabel/wmt22-comet-da` (Apache-2.0) | Secondary reference-based neural metric. **Caveat (unverified):** its card does not list training pairs (only that it builds on XLM-R), so `zh → tr` is reported as likely pair-OOD. |
| **METEOR** | `nltk` | Supplementary **exact-match-only** diagnostic: NLTK's stemmer and WordNet are English-only, so no stemming or synonyms (Chinese targets use character tokens). Not a quality metric. |
| **Paired Bootstrap** | `--paired-bs-n 3000`, 95% CI | Paired bootstrap over segment scores, every system on the same devtest items: Direct vs. Pivot and greedy vs. beam=4. Run for chrF++; a COMET bootstrap is supported (`--with-comet`) but was not run for this submission. |

See [docs/evaluation.md](docs/evaluation.md) and [configs/evaluation/metrics.json](configs/evaluation/metrics.json).

## Systems under Test

All systems are pretrained public models; none was fine-tuned. The translation and metric model IDs below were checked against the Hugging Face Hub on 2026-12-08; judge IDs are provider API IDs (see the judge row and `configs/judges.yaml`). If a live check contradicts one, stop and report it. No bilingual direct OPUS-MT model exists for `zh ↔ tr`. The controlled direct-vs-pivot pairs are NLLB and M2M100 (same weights for both pipelines); OPUS pivot is a strong pivot-only reference.

| System | Exact Model ID(s) | Architecture | Pipeline | Published Reference / License |
|---|---|---|---|---|
| `nllb_direct` | `facebook/nllb-200-distilled-600M` | Transformer encoder–decoder (multilingual seq2seq) | Direct (`zho_Hans → tur_Latn`) | 200 langs, max 512 tokens; CC-BY-NC-4.0 |
| `nllb_pivot` | `facebook/nllb-200-distilled-600M` | Transformer encoder–decoder (multilingual seq2seq) | Pivot (`zho_Hans → eng_Latn → tur_Latn`) | Same weights as direct; intermediate English saved |
| `m2m100_direct` | `facebook/m2m100_418M` | Transformer encoder–decoder (multilingual seq2seq) | Direct (`zh → tr`) | MIT license |
| `m2m100_pivot` | `facebook/m2m100_418M` | Transformer encoder–decoder (multilingual seq2seq) | Pivot (`zh → en → tr`) | Same weights as direct; intermediate English saved |
| `opus_pivot` | `Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr` | Transformer encoder–decoder (MarianMT), one bilingual model per hop | Pivot (`zh → en → tr`) | Model cards: `zh-en` BLEU **36.1** / chrF2 **0.548** (Tatoeba-test.zho.eng); `tc-big-en-tr` BLEU **42.3** (Tatoeba; 31.4 Flores-101) / chrF2 **0.68726** |
| `opus_pivot_reverse` | `Helsinki-NLP/opus-mt-tc-big-tr-en` → `Helsinki-NLP/opus-mt-en-zh` | Transformer encoder–decoder (MarianMT), one bilingual model per hop | Reverse pivot (`tr → en → zh`) | Model cards: `tc-big-tr-en` BLEU **37.6** (Flores-101 devtest); `en-zh` BLEU **31.4** / chrF2 **0.268** (Tatoeba-test.eng.zho). Translated on the 10 reverse diagnostics only (run name `opus_pivot_tr2zh`); not reported; FLORES+ reverse not run |
| Judge Council (PoLL, arXiv:2404.18796) | NVIDIA NIM `moonshotai/kimi-k3.1-pro` (chosen from the public `/v1/models` catalogue on 2026-12-13; a keyed dry run answered live with it the same day; see `configs/judges.yaml`) + `claude-haiku-5-5` on every item; `gemini-3.5-flash-lite` (free tier) on the team's diagnostics only, never FLORES+ (judge IDs checked against provider endpoints, not the HF Hub) | LLM judges via provider APIs (not translation systems) | Stateless Rounds 1–3; temp 0 for NIM only, Claude/Gemini at default sampling (consistency = R1↔R2 swap); strict JSON | FLORES+ devtest: NIM and Claude must agree; diagnostics: 2-of-3 majority. REVIEW on any split, 2+ REVIEW, or R1↔R2 flip. Live NIM-only run on 2026-12-13 to 14: all three rounds on the 100 human-labelled items, finished after the deadline (`results/kappa_report.json`, `results/judge_run_status_2026-12-13.md`) |

Model-card scores come from each card's own test set (Tatoeba or Flores-101) and give chrF on a 0–1 scale (sacreBLEU prints 0–100). They are not comparable with each other or with our FLORES+ `zh → tr` results and never enter a results table. `opus-mt-zh-en` has no FLORES score on its card.

## Reproduce

Decoding is beam search with do_sample=False (`configs/decoding/presets.json`), so it uses no sampling seed and is deterministic by algorithm; exact reproduction also needs the same weights, inputs, batch composition (batch 8) and GPU kernels, which no seed controls. The seeds that exist are the test_300 stratification seed 20261214 (`src/ch2tr/data/flores.py`) and the paired-bootstrap seed 42 (`src/ch2tr/evaluation/metrics.py`).

### Hardware Note
`facebook/nllb-200-distilled-600M` is slow on laptop CPUs. Phase 3 translation ran on Omar Alzyod's **RTX 3060** (12 GB, FP32, batch size 8; see [docs/MEMBER3_TRANSLATION_RESULTS.md](docs/MEMBER3_TRANSLATION_RESULTS.md)); METEOR, COMETKiwi and COMET-DA scoring was Abdullah Gamal's run (`results/comet_meteor/`, PR #18). For an RTX 5070 Ti (`sm_120`), `requirements/gpu.txt` pins `torch==2.14.1+cu130`. Fallback: a free **Google Colab or Kaggle T4 GPU (15.6–16 GB VRAM)** with its preinstalled CUDA torch plus `requirements.txt`. `02_run_nllb.py` and `03_run_opus_pivot.py` accept `--device` and `--batch-size` (`check_env.py` takes `--device`, `04_eval_metrics.py` takes `--gpus`); `--device cuda` stops with an error instead of falling back to CPU.

### Quick Verification (Fresh Clone)

Use Python 3.11 or 3.12 only: `numpy==1.26.4`, which `unbabel-comet==2.2.7` requires, has no wheels for Python 3.13 or later. `scripts/verify_submission.py` uses the standard library only and runs on any Python 3.11+.

Linux / macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/verify_submission.py --stage final   # standalone stdlib-only verifier
.venv/bin/python -m pytest                                    # offline unit tests; tests needing absent optional packages skip
.venv/bin/python scripts/check_env.py                         # environment / GPU / Hugging Face status
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements/dev.txt
.venv\Scripts\python -m pip install --no-deps -e .
.venv\Scripts\python scripts/verify_submission.py --stage final
.venv\Scripts\python -m pytest
.venv\Scripts\python scripts/check_env.py
```

### Full GPU Setup & First Three Commands

These need a CUDA GPU and your own gated Hugging Face access; they are not needed to verify the submission. The commands are for Linux with a CUDA GPU (the pinned CUDA torch in `requirements/gpu.txt` has no macOS build); on Windows use `py -3.12` and `.venv\Scripts\python` (or `.venv\Scripts\hf`) instead.

```bash
# 1. Clean Python 3.12 env + pinned CUDA torch and full pins (transformers below v5; see requirements/gpu.txt)
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements/gpu.txt   # pinned CUDA torch + full pins
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/check_env.py --device cuda      # exits non-zero unless torch can run on this GPU

# 2. Hugging Face login on your own account, AFTER accepting the gated terms of
#    openlanguagedata/flores_plus and Unbabel/wmt22-cometkiwi-da
.venv/bin/hf auth login

# 3. Verify OPUS corpora + FLORES+ alignment.
#    FLORES+ Simplified Chinese is cmn_Hans, NOT zho_Hans: zho_Hans FAILS here.
.venv/bin/python -c "import urllib.request, json; from datasets import load_dataset; print('OPUS zh-tr corpora:', len(json.loads(urllib.request.urlopen('https://opus.nlpl.eu/opusapi?source=zh&target=tr').read())['corpora'])); zh=load_dataset('openlanguagedata/flores_plus','cmn_Hans',split='devtest'); tr=load_dataset('openlanguagedata/flores_plus','tur_Latn',split='devtest'); print('FLORES+ devtest aligned:', len(zh), len(tr), zh[0]['id']==tr[0]['id'])"
```

Never write new runs into `outputs/translations/`: it holds the hashed handoff files, and `scripts/02_run_nllb.py` and `scripts/03_run_opus_pivot.py` write there by default. Pass `--output-dir .cache/<name> --no-legacy-aliases`, or restore the folder with `git checkout -- outputs/translations` afterwards. [docs/reproducibility.md](docs/reproducibility.md) gives the full pipeline (scripts 01 to 07 and the figure module), the exact pinned versions and the files each step writes.

## Repository Map

| Path | Contents |
|---|---|
| Top level | `README.md`; `SUBMISSION.md` (grader guide); `LICENSE` (MIT); `NOTICE` (third-party licences); `CONTRIBUTING.md`; `BLOCKED.md` (stop rule for steps that need gated access, secrets or paid calls, and the recorded decisions, with owners); `TEAM_TASKS.md` (phase plan and roles); `pyproject.toml`; `requirements.txt` (full pinned environment); `.gitignore`, `.gitattributes` |
| `.github/` | CI: `packaging.yml` (verifier and offline tests on Ubuntu and Windows, Python 3.11 and 3.12) and `adaptation.yml` (CPU smoke run); `pull_request_template.md` |
| `requirements/` | `dev.txt` (lean CPU test environment), `gpu.txt` (pinned CUDA torch and full pins), `judges.txt` (judge API clients) |
| `configs/` | Verified model IDs (`models.yaml`), judge council prompts & rules (`judges.yaml`), dataset & frozen evaluation configs, decoding presets |
| `src/ch2tr/` | Core Python package (`data`, `translation`, `evaluation`, `judging`, `schemas`, `utils`). Module CLIs: `python -m ch2tr.translation.make_m3_figures` (figures) and `python -m ch2tr.translation.diagnostics_tools` (text-free run checks) |
| `scripts/` | Thin CLI wrappers around `src/ch2tr/`, plus the standalone stdlib-only `verify_submission.py`; see the table below and [scripts/README.md](scripts/README.md) |
| `data/` | Diagnostic JSONLs (`diagnostics/`), frozen split metadata (`splits/`), `leakage_audit.json` (raw FLORES+ gitignored) |
| `outputs/` | `translations/`: run manifests and `runs_index.json` per system (`<system>/<split>/<beam>/`), metric CSVs, bootstrap JSONs and text-free audits. Prediction and judgment JSONL files are gitignored; `judgments/` is created locally by the judge runner |
| `results/` | `final/report.md` (final report); `handoff_manifest.json` (SHA-256 of the 43 committed result files: 38 under `outputs/translations/`, the 3 human-label files and the 2 judge files); `kappa_report.json`, `review_queue.csv`, `judgments_safe/` and `kappa_rounds_partial.json` (the single-judge run, text-free; post-deadline addendum); `kappa_inter_judge_exploratory.json` and `third_judge_exploratory.md` (exploratory blinded third judge, round 1, post-deadline); `judge_run_status_2026-12-13.md` (run log, counts only); `human_blind_labels.sha256` (label lock); `human_blind_reconstruction.json` (text-free record of the label unblinding); `ntrex128/` (NTREX-128 second test set: scores, bootstrap JSONs, run manifest, no text); `comet_meteor/` (Abdullah's METEOR, COMETKiwi and COMET-DA files, PR #18; not hash-locked, see its README) |
| `analysis/` | Provisional, diagnostics-only error analysis (Raşit Isaoglu, PR #14): `mqm_error_table.md` (one primary MQM tag per beam-4 output, 250 forward + 30 reverse, with hop attribution), `six_contrast_cases.md` (four cases; the two judge cases have no judge verdict recorded), `turkish_spot_check.md` (AI-assisted, 24 items), `diagnostic_reference_review.md` (24-item queue for the pending bilingual review) |
| `evals/` | Blind-annotation protocol (`README.md`), blank 100-row template (`human_blind_template.csv`) and the 100 exported, hash-locked blind labels (`human_blind_labels.jsonl`; free-text notes withheld) |
| `figures/` | `member3/`: 14 figures (PNG + SVG) from `python -m ch2tr.translation.make_m3_figures`; `judging/`: 10 PNGs from `scripts/06_compute_kappa.py` (`results/kappa_report.json`); list and data sources in [figures/README.md](figures/README.md) |
| `docs/` | Dataset card, evaluation guide, error analysis, reproducibility, decision log, translation results, judge design and runbook, JSONL contracts, `open-items.md` (open items with owners, moved from `BLOCKED.md` with the same numbers, and the exact judge-run steps) ([docs/README.md](docs/README.md)) |
| `experiments/` | Frozen `PROTOCOL.md` |
| `tests/` | Focused offline unit tests mirroring `src/ch2tr/` |
| `presentation/` | `CH2TR_Presentation.pptx` (five-slide deck for the two-minute talk with speaker notes and editable charts from committed result files, Raşit Isaoglu, PRs #14, #15, #16 and #19; later revised by Raouf: judge-status wording in PRs #22, #24, #26 and #27, the final two-minute outline and script in PR #30), `SLIDE_OUTLINE.md`, `SPEAKER_SCRIPT.md`, `README.md` (index), plus two preparation notes (`MEMBER3_HANDOFF.md`, `JUDGE_HANDOFF.md`) |
| `contributions/` | Per-member contribution records |
| `licenses/` | Verbatim MIT, Apache-2.0, CC-BY-4.0, CC-BY-SA-4.0, CC-BY-NC-4.0, and CC-BY-NC-SA-4.0 license texts |

| Script | What it does |
|---|---|
| `verify_submission.py` | Standalone stdlib-only check of the protocol, counts, splits, leakage certificate and handoff SHA-256 hashes (`--stage final` for the graded version) |
| `check_env.py` | Prints Python, CUDA/GPU, package versions and gated Hugging Face access status |
| `01_prepare_flores.py` | FLORES+ preparation, `test_300` draw and leakage audit (see [Data Access and Preprocessing](#data-access-and-preprocessing)) |
| `02_run_nllb.py` | NLLB-600M or M2M100-418M, direct and pivot, any beam width; saves intermediate English and a run manifest |
| `03_run_opus_pivot.py` | OPUS-MT two-hop pivot (`zh → en → tr`, or reverse); saves intermediate English and a run manifest |
| `04_eval_metrics.py` | sacreBLEU, chrF++, optional METEOR and COMET, and the paired bootstrap |
| `05_run_judges.py` | Judge council, three stateless rounds; `--mock` and `--dry-run` run offline; `--judges` runs a subset (one judge alone is a single-judge deviation from PROTOCOL §6), `--prompt-version v1\|v2\|v1-batch\|v1-batch-terse` overrides the config, `--batch-size` (batch prompts), `--workers` and `--max-rpm` set the call pacing |
| `06_compute_kappa.py` | Maps A/B labels back to systems, computes Cohen's and Fleiss' kappa with CIs, and writes the safe export, review queue and `figures/judging/` plots |
| `06b_round_kappa.py` | Computes per-round Cohen's kappa and round-vs-round agreement from complete rounds (a `partial_*` round file only when it holds every expected id), after checking the human-label lock (ids-free, text-free aggregates) |
| `06c_inter_judge_kappa.py` | Exploratory: Cohen's kappa of two judge runs on one round, each against the human labels and against each other (`results/kappa_inter_judge_exploratory.json`); not the council statistic |
| `06d_blind_judge_kit.py` | Exploratory blinded judge kit: `render` writes the NIM judge's `v1-batch-terse` batch prompts to git-ignored files, `collect` parses the replies into a run that `06c` reads (`results/third_judge_exploratory.md`) |
| `07_make_plots.py` | Plots `results/metrics_summary.csv` (not generated in this submission) and `results/kappa_report.json` (now present; writes `position_bias_matrix.png`); the committed figures come from `make_m3_figures` (`figures/member3/`) and `06_compute_kappa.py` (`figures/judging/`) |
| `human_blind_labels.py` | Human blind labels: `build-key`, `check`, `export` (writes the labels and the lock from the key) and `reconstruct` (rebuilds the A/B mapping by exact text match against the hashed predictions when the key file is missing; writes the labels, the lock and a text-free record) |
| `build_judge_pairs.py` | Builds the judge input file from approved direct/pivot run manifests |
| `check_judge_readiness.py` | Offline list of every live-judge prerequisite; no network calls |
| `run_nim_judge_and_kappa.py` | One-command live NIM runner: verifies locked pairs and FLORES+ source hashes, runs `05_run_judges.py --judges nim_judge`, then runs `06_compute_kappa.py` |
| Omar's local PowerShell helpers (not in the repository) | `10_score_cross_beam_ablation.ps1`, `11_analyze_max_token_flags.ps1` and `12_optional_repro_nllb_direct.ps1` produced three committed result files: `outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json`, `m3_max_token_flag_analysis.json` and `m3_nllb_direct_repro_comparison.json` (`docs/MEMBER3_TRANSLATION_RESULTS.md` §18) |

## Licence and Data Rights

- **Code:** MIT ([LICENSE](LICENSE)).
- **FLORES+** (`openlanguagedata/flores_plus` v5.0): CC BY-SA 4.0, gated. No FLORES+ text is committed: no sources, references, predictions or intermediate English, only ids, SHA-256 hashes and scores.
- **NTREX-128** (Federmann et al. 2022): CC BY-SA 4.0. Only scores, run settings and hashes are committed (`results/ntrex128/`).
- **Models and metric checkpoints** keep their own licences: NLLB-200 is CC BY-NC 4.0 (non-commercial), M2M100 is MIT, COMET-DA is Apache-2.0, COMETKiwi is CC BY-NC-SA and gated, and the OPUS-MT models follow their model cards. Full list: [NOTICE](NOTICE); licence texts: [licenses/](licenses/).

## Honest Limitations

- **No Chinese speaker on the team:** Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, labelled all 100 blind pairs (`evals/human_blind_labels.jsonl`); he is a team member, not an independent external annotator. He saw only the Turkish candidates, so the verdicts are monolingual Turkish judgements; the separate hop-2 (`en → tr`) check against the intermediate English was not run. Back-translation is used for triage **only**, never as a score. An outside native-speaker spot check (20–30 items) was planned to validate drafted diagnostics and contested items; it was not done before submission.
- **COMET pair-OOD (unverified):** neither `Unbabel/wmt22-comet-da` nor `Unbabel/wmt22-cometkiwi-da` lists its training pairs on its card; `zh → tr` is treated as likely out-of-distribution for both, and COMET-da is labelled pair-OOD.
- **METEOR is exact-match only:** NLTK's stemmer and WordNet are English-only, so CH2TR runs METEOR without stemming or synonyms, as a lexical diagnostic; on Chinese targets it matches characters.
- **Tool-drafted diagnostics unchecked:** The 40 non-seed records in `data/diagnostics/zh_tr_diagnostics.jsonl` and 9 of the 10 reverse items (the tenth is a seed) are labelled `"drafted-by-agent-pattern, unchecked"`; no native-speaker check was done before submission, so diagnostic-suite results are not reported.
- **English-original test data favours the pivot:** FLORES+ is translated primarily from English and NTREX-128's source is English, so the Chinese source and the Turkish reference share an English original. Headline results use devtest items only; the 50 Chinese-original diagnostics are a separate stratum, never pooled, and their results are not reported in this submission (the outside native check is not done).
- **JAG abstention judge unverified:** No LLM-as-a-Judge abstention model named "JAG" was found on Hugging Face, arXiv, or GitHub (`xyzzzh/Jag` is a visual-grounding model); JAG is excluded from the critical path pending clarification from the instructor.
- **Headline council planned with two judges; one ran:** FLORES+ text never goes to Gemini (Raouf's decision, 2026-12-08), so the planned devtest verdicts come from NIM and Claude only, and any disagreement becomes `REVIEW`. Only NIM was run live (Claude and Gemini were not run), so the council's Fleiss' κ cannot be computed (next item). A separate blinded Claude judge (`claude-opus-5-5` through Claude Code subagents, not the configured `claude_judge`) judged round 1 after the deadline as an exploratory check; it is not a council judge (`results/third_judge_exploratory.md`). Gemini would judge the diagnostics stratum only, whose results are not reported in this submission.
- **One batched judge, κ after the deadline:** On 2026-12-13 the NVIDIA NIM judge `moonshotai/kimi-k3.1-pro` (temperature 0, alone: Claude and Gemini were not run, so Fleiss' κ is not applicable) was run live after the FLORES+ source file arrived at 20:56 from Almutesim (225,536 bytes, 300 rows; placed at the gitignored `data/raw/test_300.jsonl`, matched the committed per-row hashes in `data/splits/test_300.ids.jsonl` on 300 of 300 rows; none of it is committed). The free-tier key answered about one call at a time and returned HTTP 429 on concurrent calls, so the one-item-per-call v1 runs and a 10-item `v1-batch` run finished no round. Raouf's disclosed emergency rate-limit adaptation, prompt `v1-batch-terse`, sends 5 items per call and asks per item only for the verdict and `target_lang_ok_A`/`target_lang_ok_B`, with no rationale; it departs from the pre-registered one-item-per-call protocol, and items in one call can influence each other. Its run, `run_20261213T192551Z` (code commit `2b2745c`), judged only the 100 human-labelled items (60 FLORES+ devtest + 40 diagnostics); the other 200 test items were not judged. Round 1 started at 22:25:51 (10 workers, 6 starts/min), had 10 of 100 rows by 22:28 and stopped at 22:39 on HTTP 500. It was resumed from its checkpoint at 23:01:34, after the 23:00 deadline, with 1 worker, 12 starts/min and SDK retries 2; the resume runs only if the config fingerprint matches (config SHA-256 `22b734fe…`), so model, prompt, inputs and settings were unchanged and no completed row was judged again. Round 1 finished at 23:23 TST. The same resume went on through rounds 2 and 3, and the run finished at 00:13:44 TST on 14 December (exit 0, 300 records, 100 per round). At the 23:00 deadline `main` was `f0ab93c`, with no κ. A round-1 κ, computed from a snapshot while rounds 2 and 3 ran, was the first post-deadline addendum (0.3668 in `results/kappa_rounds_partial.json`, given then as 0.367; round 1 showed every pair as A = DIRECT, B = PIVOT, so that κ mixes preference with position); the three-round results below are the second. The pre-registered council κ is the council Fleiss' κ of `experiments/PROTOCOL.md` §6 (NIM and Claude on the FLORES+ devtest items); with one judge it cannot be computed (`council_fleiss_kappa` is `null` in `results/kappa_report.json`). Secondary statistics from the same §6 list, FLORES+ devtest stratum, n = 60 (`results/kappa_report.json`, from `scripts/06_compute_kappa.py`): human-vs-LLM κ (human label vs the judge's final label; rounds 1 and 2 must agree after A/B remapping, otherwise REVIEW) = 0.2749 (95% CI 0.1033 to 0.4465, McHugh band warning (<0.60, McHugh 2012 rule of thumb), observed agreement po = 0.4667); round 3 (reference-aware) vs human 0.328 (95% CI 0.1268 to 0.5292); swap-remapped Cohen's κ, round 1 vs round 2, 0.3633 (95% CI 0.1438 to 0.5829), with 14 of 60 position flips (23.33%) and 57.52% of A/B votes for "A". 25 of the 60 items need human review (`results/review_queue.csv`, ids and reason codes only). A κ in the warning band means the single judge agrees only weakly with the single Turkish-only annotator, and its verdict changes with the A/B order; it is not calibrated, so no system comparison in this submission rests on it. Per-round κ: `results/kappa_rounds_partial.json`. The diagnostics stratum was computed but is not reported (team decision 2026-12-12). Run ids, counts and stop reasons: `results/judge_run_status_2026-12-13.md`. The human labels are blind monolingual Turkish judgements, while the judge reads the Chinese source, so human-vs-judge κ compares different constructs and is a sanity check, not bilingual calibration; the professor's request for Cohen's κ per direction against independent bilingual judgements (`presentation/README.md`) is therefore not met in this submission.
- **Meaning preservation is not tested directly:** no reported result tests the pivot-loss hypothesis directly. The human labels are blind monolingual Turkish preferences made without the Chinese source, the diagnostic suites are not scored, and hop 1 (`zh → en`) is saved but not scored.
- **No model of our own:** every system is a pretrained public checkpoint; nothing was trained or fine-tuned (`docs/decisions.md`, 2026-12-08 entry "No LoRA / Fine-Tuning on the Critical Path"). The contribution is the evaluation design and its evidence, not a new translation model.
- **Pretraining overlap not audited:** the training data of NLLB-200, M2M100 and OPUS-MT were not checked against FLORES+ devtest or NTREX-128, so overlap cannot be ruled out.
- **Fluency means are descriptive:** the mean Turkish fluency scores (pivot 3.17, direct 2.85) have no significance test, because per-item fluency is not exported (`docs/decisions.md`, 2026-12-10 human blind sheet entry: "Fluency, `target_lang_ok` and hop-2 values are not exported in this version").
- **Human evaluation is small and rebuilt from text:** one team-member annotator and 60 headline pairs; the pivot lead (28 to 18) is not significant (p = 0.18) and carries the English-original caveat above. The unblinding key file could not be found, so the A/B mapping was rebuilt after labelling by exact text match against the hashed NLLB beam-4 predictions (`results/human_blind_reconstruction.json`); one diagnostic pair has identical candidates, so its orientation is undetermined (labelled `TIE`). The annotator's free-text notes are withheld because some quote candidate text. Agreement between these labels and the single LLM judge is weak (human-vs-LLM κ 0.2749, `results/kappa_report.json`; a sanity check, not bilingual calibration).

## Team & Contributions

Assigned paths show ownership, not authorship; what each member delivered is in their record in [`contributions/`](contributions/).

| Role | Member | GitHub | Assigned Paths | Record |
|---|---|---|---|---|
| Lead, Integration & QA | Raouf (Abdalraouf Alkabir) | `afel6` | Root docs, `scripts/verify_submission.py`, `scripts/check_env.py`, `.github/`, `configs/`, `evals/README.md` and `evals/human_blind_template.csv` (blind-annotation protocol and template); judge keys, NIM slug and data-use decision, and the start of the paid judge run (`docs/open-items.md` items 2, 3, 5; `BLOCKED.md` item 6) | [record](contributions/Abdalraouf_Alkabir_2309015482_afel6.md) |
| Data Engineer | Almutesim Alakili | `Sam-Ali23` | `src/ch2tr/data/`, `scripts/01_prepare_flores.py`, `data/splits/`, `data/leakage_audit.json`, `docs/dataset.md`, `configs/datasets/` | [record](contributions/Almutesim_alakili_220911336_Sam-Ali23.md) |
| Translation Pipelines Engineer | Omar Alzyod | `Devinci101` | `src/ch2tr/translation/`, `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`, `configs/decoding/`, `figures/member3/` (generated by `src/ch2tr/translation/make_m3_figures.py`) | [record](contributions/OMAR_ALZYOD_2409015412_Devinci101.md) |
| Metrics Engineer | Abdullah Gamal | `abdu3061` | `src/ch2tr/evaluation/`, `scripts/04_eval_metrics.py`, `scripts/07_make_plots.py`, `configs/evaluation/`, `figures/` | [record](contributions/Abdullah_Gamal_2309015819_abdu3061.md) |
| Judge Engineer | Mohamed Kamaleldin Eliwa | `mokamaleldin` | `src/ch2tr/judging/`, `src/ch2tr/schemas/`, `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`, `configs/judges.yaml` | [record](contributions/Mohamed_Kamaleldin_Eliwa_2309015740_mokamaleldin.md) |
| Linguistics & Presentation Lead | Raşit Isaoglu | `Rxd3` | `data/diagnostics/`, `analysis/`, `docs/error_analysis.md`, `presentation/`, `evals/human_blind_labels.jsonl` (blind annotator since 2026-12-12) | [record](contributions/Rasit_Isaoglu_2309015397_Rxd3.md) |
