# CH2TR presentation outline

Five slides for a two-minute talk. Every number comes from a committed file in this repository.

| # | Slide | What it shows | Source |
| --- | --- | --- | --- |
| 1 | Chinese → Turkish: straight, or through English? | Who needs the pair; direct and pivot routes; the NLLB-200 600M baseline setup | `experiments/PROTOCOL.md`, run manifests |
| 2 | Pivot helped NLLB, hurt M2M100 | BLEU (the floor) for five systems; pivot − direct chrF++ with 95% paired-bootstrap CIs on FLORES+ and NTREX-128, plus NLLB Turkish→Chinese on NTREX-128 (−0.21 [−0.50, +0.06], not significant) | `outputs/translations/metrics_m3_devtest_1012.csv`, `outputs/translations/bootstrap_m3_devtest_1012.json`, `results/ntrex128/metrics/ntrex_zh2tr_beam4_bootstrap.json`, `results/ntrex128/metrics/ntrex_tr2zh_beam4_bootstrap.json` |
| 3 | Beyond BLEU: a blind human check | 28 pivot / 18 direct / 14 tie on 60 pairs, fluency 3.17 vs 2.85, p = 0.18; the LLM judge (one NIM judge, batched under rate limits, all three rounds, a post-deadline addendum): the pre-registered council (Fleiss') κ cannot be computed with one judge; κ against the human labels on the judge's final label 0.2749, shown as 0.275 (n = 60, warning band: weak agreement); "Turkish-only labels: a sanity check, not bilingual calibration" | `evals/human_blind_labels.jsonl`, `results/kappa_report.json`, `results/kappa_rounds_partial.json`, `results/judge_run_status_2026-12-13.md`, `results/final/report.md`, `docs/judging.md` |
| 4 | Problems we hit, and what we did | Two codes for Chinese, BLEU 0.00 vs 100.0 on Chinese, the lost unblinding key, no Chinese speaker | `results/final/report.md`, README |
| 5 | English is a detour, not a rule | Takeaways, the diag_31 hop-1 error, limits | `analysis/mqm_error_table.md` |

Slide 3 gives the human-vs-judge κ on the judge's final label from `results/kappa_report.json` (all three rounds, a post-deadline addendum); slide 5 lists "one judge, weak κ" among the limits; the run counts are in `results/judge_run_status_2026-12-13.md`.
