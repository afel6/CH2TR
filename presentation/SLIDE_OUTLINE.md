# CH2TR presentation outline

The talk is two minutes. The six **main** slides carry it (about 1:50); the other six are shown briefly or skipped and stay ready for questions. Speaker notes in `CH2TR_Presentation.pptx` mark each slide MAIN or FLIP. Every number comes from a committed file in this repository.

| # | Slide | Role | What it shows | Source |
| --- | --- | --- | --- | --- |
| 1 | Chinese → Turkish: straight, or through English? | MAIN | The question and the two routes | — |
| 2 | Who needs Chinese → Turkish? | FLIP | Users of the pair; kinship, politeness and hearsay that English erases | `data/diagnostics/` |
| 3 | One checkpoint, two routes | FLIP | NLLB-200 distilled 600M, language tags with forced BOS, beam 4, frozen test set, saved English | `experiments/PROTOCOL.md`, run manifests |
| 4 | Pivot helped NLLB, hurt M2M100 | MAIN | BLEU (floor) and chrF++ for the five systems | `outputs/translations/metrics_m3_devtest_1012.csv` |
| 5 | The gaps are real: 95% confidence intervals | MAIN | Paired bootstrap CIs on FLORES+, NTREX-128 and reverse tr→zh | `outputs/translations/bootstrap_m3_devtest_1012.json`, `results/ntrex128/metrics/*_bootstrap.json` |
| 6 | BLEU is only the floor | FLIP | 13a BLEU 0.00 vs zh BLEU 100.0 on Chinese; Turkish suffixes; what we added | `tests/test_evaluation.py`, README |
| 7 | Blind human check: pivot leads, p = 0.18 | MAIN | 28 pivot / 18 direct / 14 tie on 60 pairs; fluency 3.17 vs 2.85; caveats | `evals/human_blind_labels.jsonl`, `results/final/report.md` |
| 8 | LLM judge: three rounds, then calibration | FLIP | Blind, swapped and reference rounds; Cohen's κ; status at submission | `docs/judging.md` |
| 9 | The saved English shows which hop broke | FLIP | diag_31 (hop 1) and diag_05 (hop 2); focal feature kept per system | `analysis/mqm_error_table.md`, `analysis/six_contrast_cases.md` |
| 10 | Problems we hit, and what we did | MAIN | Code names, BLEU on Chinese, gated data, runaway beams, lost key, no Chinese speaker | `results/final/report.md`, README |
| 11 | Beyond the baseline | FLIP | Decoding cost, reverse direction, NTREX-128, beam ablation, hard language | `results/ntrex128/`, `outputs/translations/metrics_m3_test_300_ablation.csv` |
| 12 | English is a detour, not a rule | MAIN | Takeaways, limits, next steps | — |

If the live judge run lands before the talk, replace the status box on slide 8 with the κ and agreement numbers from `results/kappa_report.json`, and drop "judge κ pending" on slide 12.
