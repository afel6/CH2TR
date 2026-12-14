# Contribution Record: Abdullah Gamal

- **Role:** Metrics Engineer
- **Student ID:** 2309015819
- **GitHub Login:** `abdu3061` (some commits show the author name `Abdullah Gamal`)

## Owned Paths

- `src/ch2tr/evaluation/`
- `scripts/04_eval_metrics.py`, `scripts/07_make_plots.py`
- `configs/evaluation/`
- `results/metrics_summary.csv` (not produced), `figures/`, `docs/evaluation.md`

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| sacreBLEU (13a / `--tokenize zh`), chrF++ (`word_order=2`), METEOR, COMET-DA & COMETKiwi evaluation | Done: metrics pipeline verified offline (PR #1); (system, num_beams) support in `scripts/04_eval_metrics.py` (PR #1); per-row `num_beams` validation and multi-beam unit tests (PR #3) | PR #1 (`b22b4fe`, `84324da`, `59a1aa4`), PR #3 (`339be00`) |
| Final FLORES+ METEOR, COMETKiwi and COMET-DA scores (COMETKiwi is gated and runs under his own Hugging Face login, `BLOCKED.md` item 4b) | Done: the values in `results/final/report.md` are his; his run's BLEU, chrF++ and n match Omar's files on all 15 runs | `results/final/report.md` (Sources); his results file is committed as `results/comet_meteor/flores_all_systems_comet_meteor.csv` (PR #18, commit `6df1fa6`, merged `c7c9a8c`) |
| Paired bootstrap 95% CIs (`--paired-bs-n 3000`) & p-values | Done: bootstrap path verified offline, with clean bootstrap keys for single-beam systems (PR #1); the reported FLORES+ CIs are chrF++ only, from Omar's run (PR #11) | PR #1 (`59a1aa4`) |
| COMETKiwi and COMET-DA on the NTREX-128 exploratory second test set (11 runs) | Done: scored by Abdullah; committed by Raouf on his behalf | PR #9 (`fb6918e`); `results/ntrex128/comet_metrics/`, `results/ntrex128/REPORT.md` section 4 |
| Final metric tables (`results/metrics_summary.csv`) & plots (`figures/`) | Not done in this submission: `results/metrics_summary.csv` is not generated and `scripts/07_make_plots.py` has no committed output; the figures in `figures/member3/` are Omar's | n/a |
| Evaluation documentation (`docs/evaluation.md`) | Written by Raouf, not by Abdullah | `git log -- docs/evaluation.md` |

Credit note: the metric code in `src/ch2tr/evaluation/metrics.py` and the first version of `scripts/04_eval_metrics.py` are Raouf's (`8df99f3`, later fixes by `afel6`). Abdullah's code is the multi-beam support, the bootstrap-key fix and the `num_beams` validation listed above. He also merged PRs #1, #3 and #4.
