# METEOR and COMET scores (Abdullah Gamal, PR #18)

Abdullah Gamal (`abdu3061`) submitted both files in PR #18 (commit `6df1fa6`, merged with his authorship kept). They are filed here from the repository root.

| File | Content |
|---|---|
| `flores_all_systems_comet_meteor.csv` | FLORES+, five systems, 15 rows: `devtest_1012` at beam 4 (n = 1,012), and the 250 FLORES+ items of `test_300` at beams 1 and 4 (n = 250). Columns: BLEU, chrF++, exact-match METEOR (`meteor`), COMETKiwi (`cometkiwi_da`) and COMET-DA (`comet_da_ood`); Python 3.12.3, sacreBLEU 2.6.0. |
| `ntrex128_all_systems_comet.csv` | NTREX-128 (1,997 sentences), the 11 runs: COMETKiwi and COMET-DA beside BLEU and chrF++. METEOR was not run for NTREX-128: the column is empty here and in every source file. |

## Status of these scores

These scores are **supplementary**: the project's conclusions rest on BLEU and chrF++ computed by `scripts/04_eval_metrics.py`. They cannot be reproduced from this repository, for the reasons below.

- **Outside the run pipeline.** METEOR, COMETKiwi and COMET-DA were scored outside the repository's run pipeline: no run manifest or command log for them is committed. The values come from Abdullah's own run; the repository's `scripts/04_eval_metrics.py` can compute METEOR and COMET (`--with-meteor`, `--with-comet`), but nothing committed records that it produced these files.
- **Not hash-locked.** Neither file is listed in `results/handoff_manifest.json`, so `scripts/verify_submission.py` does not check them.
- **No confidence intervals.** Per-segment scores are not committed, so differences on METEOR, COMETKiwi and COMET-DA are point estimates.

## Checks against committed files

- **FLORES+.** BLEU, chrF++ and n equal Omar Alzyod's committed `outputs/translations/metrics_m3_devtest_1012.csv` (5 rows) and `outputs/translations/metrics_m3_test_300_ablation.csv` (10 rows) on all 15 rows. The `devtest_1012` METEOR, COMETKiwi and COMET-DA values are the ones in the results tables of `README.md` and `results/final/report.md`.
- **NTREX-128 file rebuilt.** As submitted in PR #18 it held no scores: below its comment line, only the `sacrebleu_version` column of each of the 11 runs remained. It was rebuilt from the 11 committed per-run files `results/ntrex128/comet_metrics/per_run/*_comet.csv` (Abdullah's NTREX-128 COMET runs, `results/ntrex128/REPORT.md` section 4; commit `fb6918e`). Below the comment line it equals `results/ntrex128/comet_metrics/ntrex128_all_systems_comet.csv` row for row, and all 11 rows have COMETKiwi and COMET-DA. The `stratum` value `devtest` on these rows is the fixed label `04_eval_metrics.py` gives non-diagnostic ids (`results/ntrex128/README.md`); here it marks the NTREX-128 scored rows, not a FLORES+ split.
