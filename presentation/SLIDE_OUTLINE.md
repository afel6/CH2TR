# CH2TR presentation outline

Five slides, two minutes (120 s). Every number comes from a committed file in this repository; the spoken text is in [SPEAKER_SCRIPT.md](SPEAKER_SCRIPT.md).

Speakers are a suggestion: no committed file assigns slides. Raouf takes slides 1–2 and hands over at 0:50; Raşit takes slides 3–5, because slide 3 is spoken in the first person ("I judged 60 pairs") by the blind annotator.

| # | Time | Seconds | Speaker (suggested) | Slide | What it shows | Source |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 0:00–0:20 | 20 | Raouf | Chinese → Turkish: straight, or through English? | Who needs the pair; direct and pivot routes; one NLLB-200 600M checkpoint for both routes, beam 4, 1,012 FLORES+ devtest sentences | `experiments/PROTOCOL.md`, `results/final/report.md` |
| 2 | 0:20–0:50 | 30 | Raouf, then hands over | Pivot helped NLLB, hurt M2M100 | BLEU (the floor) for five systems: NLLB 10.36 → 11.69, M2M100 10.95 → 10.22, OPUS-MT pivot 14.04; pivot − direct chrF++ with 95% paired-bootstrap CIs: FLORES+ NLLB +1.87, M2M100 −1.04; NTREX-128 NLLB +1.50, M2M100 −1.11; NLLB Turkish→Chinese on NTREX-128 −0.21 [−0.50, +0.06], not significant | README results table, `outputs/translations/metrics_m3_devtest_1012.csv`, `outputs/translations/bootstrap_m3_devtest_1012.json`, `results/ntrex128/metrics/ntrex_zh2tr_beam4_bootstrap.json`, `results/ntrex128/metrics/ntrex_tr2zh_beam4_bootstrap.json` |
| 3 | 0:50–1:15 | 25 | Raşit | Beyond BLEU: a blind human check | 28 pivot / 18 direct / 14 tie on 60 pairs, fluency 3.17 vs 2.85, sign test p = 0.18; the LLM judge (one NIM judge, batched under rate limits, all three rounds, a post-deadline addendum): κ between the human labels and the judge's final label 0.2749 (95% CI 0.1033–0.4465, n = 60, warning band), shown as 0.275; the pre-registered council (Fleiss') κ cannot be computed with one judge; "Turkish-only labels: a sanity check, not bilingual calibration" | `evals/human_blind_labels.jsonl`, `results/human_blind_reconstruction.json`, `results/kappa_report.json`, `results/kappa_rounds_partial.json`, `results/final/report.md`, `docs/judging.md` |
| 4 | 1:15–1:35 | 20 | Raşit | Problems we hit, and what we did | Two codes for Chinese (`cmn_Hans` in the dataset, `zho_Hans` in the model), BLEU 0.00 vs 100.0 on Chinese, the lost unblinding key, no Chinese speaker | `results/final/report.md`, README |
| 5 | 1:35–2:00 | 25 | Raşit | English is a detour, not a rule | Pivot: NLLB +1.33 BLEU, M2M100 −0.73, both repeat on NTREX-128; OPUS-MT through English 14.04 BLEU at 0.13 s per sentence; the diag_31 hop-1 error; limits | README results table, `results/final/report.md`, `analysis/mqm_error_table.md` |
| | **Total** | **120** | | | | |

Slide 3 gives the human-vs-judge κ on the judge's final label from `results/kappa_report.json` (all three rounds, a post-deadline addendum); slide 5 lists "one judge, weak κ" among the limits; the run counts are in `results/judge_run_status_2026-12-13.md`. Three likely questions, with one-line answers, close [SPEAKER_SCRIPT.md](SPEAKER_SCRIPT.md).
