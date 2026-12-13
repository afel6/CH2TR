# CH2TR Submission Guide

This document lists the submission materials and gives the fresh-clone verification steps for graders and reviewers.

## Submission Materials

| Material | Path | Status |
|---|---|---|
| Final evaluation report | `results/final/report.md` | Final for this submission: FLORES+ devtest results, significance, decoding ablation, NTREX-128 second test set, speed, the blind human evaluation, and the status of the judge and error-analysis work |
| Automatic metrics (BLEU, chrF++, paired bootstrap) | `outputs/translations/metrics_m3_*.csv`, `outputs/translations/bootstrap_m3_*.json` | Final; hashed in `results/handoff_manifest.json` (PR #11, merged 12 December 2026) |
| METEOR, COMETKiwi and COMET-DA (FLORES+) | `results/comet_meteor/flores_all_systems_comet_meteor.csv`; values in `README.md` and `results/final/report.md` | Abdullah Gamal's run (PR #18); scored outside the run pipeline, not hash-locked, no CIs (`results/comet_meteor/README.md`) |
| NTREX-128 second test set | `results/ntrex128/` | Exploratory: five systems Chinese→Turkish, NLLB beam sweep, NLLB Turkish→Chinese, COMETKiwi and COMET-DA; scores and hashes only, no NTREX text (PR #9) |
| Run manifests and handoff hashes | `outputs/translations/<system>/<split>/<beam>/run-manifest.json`, `results/handoff_manifest.json` | Final; `verify_submission.py --stage final` checks all 41 hashes (38 files under `outputs/translations/` and the 3 human-label files) |
| Figures | `figures/member3/`, `figures/README.md` | 14 figures (PNG + SVG), each with its data file |
| Human evaluation | `evals/human_blind_labels.jsonl`, `results/human_blind_labels.sha256`, `results/human_blind_reconstruction.json`, `evals/README.md`, `scripts/human_blind_labels.py` | Final: 100 blind labels exported and hash-locked (13 Dec 2026), A/B mapping rebuilt by exact text match (`reconstruct`); headline on the 60 FLORES+ devtest pairs: NLLB pivot preferred 28, direct 18, tie 14 (sign test p = 0.18, not significant) |
| LLM judge council | `src/ch2tr/judging/`, `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`, `scripts/run_nim_judge_and_kappa.py`, `docs/judging.md` | Round-1 κ, a post-deadline addendum (at the 23:00 deadline `main` was `f0ab93c`, with κ not computed): NVIDIA NIM `moonshotai/kimi-k3.1-pro`, temperature 0, single judge (Claude and Gemini not run), emergency batched prompt `v1-batch-terse` (5 items per call; verdict and target-language flags only, no rationale), the 100 human-labelled items only; round 1 finished at 23:23 TST. Round 1 was checked complete (all 100 items, each exactly once, one model and one prompt version) and κ was computed from a snapshot of that file, because the runner renames round files only after all three rounds finish. Within round 1, 70 items were judged in 5-item calls, 22 in 2-item calls and 8 singly: the runner re-asks smaller batches when a reply is invalid or misses items. Rounds 2 and 3 of the same run were still running when κ was computed (round 2 at 30 of 100 rows at 23:30 TST) and are not used here. FLORES+ devtest, human label vs the judge's round-1 verdict: Cohen's κ = 0.367 (95% CI 0.171 to 0.563, n = 60, McHugh band warning (<0.60, McHugh 2012 rule of thumb), observed agreement po = 0.600) (`results/kappa_rounds_partial.json`); not the pre-registered headline statistic, which needs all three rounds; Fleiss' κ not applicable (one judge); diagnostics computed, not reported. Turkish-only human labels: a sanity check, not bilingual calibration. Runs: `results/judge_run_status_2026-12-13.md` |
| MQM error analysis table | `analysis/mqm_error_table.md` | Provisional (PR #14): one primary MQM tag per beam-4 diagnostic output (250 forward, 30 reverse) with hop attribution; team diagnostics only, never pooled with FLORES+; independent bilingual check pending |
| Six contrast cases | `analysis/six_contrast_cases.md` | Provisional: four cases from team diagnostics; the two judge cases are not filled in |
| Turkish spot check and reference-review queue | `analysis/turkish_spot_check.md`, `analysis/diagnostic_reference_review.md` | AI-assisted 24-item spot check; 24-item queue for the pending independent bilingual review |
| Frozen experiment protocol | `experiments/PROTOCOL.md` | Frozen (v1.1); later changes are dated entries in `docs/decisions.md` |
| Dataset & leakage handoff | `data/leakage_audit.json`, `data/splits/`, `docs/dataset.md` | Done (PR #5, 10 Dec 2026): leakage audit `ZERO_OVERLAP_VERIFIED` (v1.1); split ID manifests committed |
| Diagnostic suites (50 primary + 10 reverse) | `data/diagnostics/zh_tr_diagnostics.jsonl`, `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | Seed + tool-drafted (unchecked); results not reported in this submission (references await a native-speaker check) |
| Presentation deck, outline & speaker script | `presentation/CH2TR_Presentation.pptx`, `presentation/SLIDE_OUTLINE.md`, `presentation/SPEAKER_SCRIPT.md` | Final deck for 14 December 2026 (Raşit Isaoglu, PRs #15 and #16): five slides for the two-minute talk, with speaker notes |
| Member contribution records | `contributions/*.md` | One record per member (6) |

## Fresh-Clone Verification

Run these commands from a fresh clone with **Python 3.11 or 3.12** (`numpy==1.26.4`, required by `unbabel-comet==2.2.7`, has no wheels for Python 3.13 or later). Scores are only ever computed on Python 3.12, because CPython 3.12 changed float `sum()` via Neumaier summation; CI runs the tests on 3.11 and 3.12. `scripts/verify_submission.py` uses the standard library only.

Linux / macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/verify_submission.py --stage final   # leakage certificate + 41 handoff hashes
.venv/bin/python -m pytest                                    # offline tests; GPU/API-only tests skip cleanly
.venv/bin/python scripts/check_env.py                         # environment / GPU / gated Hugging Face access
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

## Lighter-Clone Note

Raw FLORES+ text, model weights, and full per-sentence JSONL prediction dumps are intentionally excluded from Git (see `.gitignore` and `NOTICE`). To reproduce translation and evaluation runs from scratch on a GPU, follow `docs/reproducibility.md` after accepting the gated terms for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da` on the Hugging Face Hub with your own account.
