# CH2TR Submission Guide

This document lists the submission materials, states what the final submission is, and gives the fresh-clone verification steps for graders and reviewers.

## Submission State

The deadline is Monday 14 December 2026, 09:00 Istanbul time (UTC+3). The final submission is `main` at its last merge before that time: `df7f1c6`, tag `submission-2026-12-14`. Merges after the deadline are not part of it: the Jev judge late addendum (PR #41) and the post-grade corrections, recompute scripts and report sections (PR #42), listed under [Post-Deadline Addendum](#post-deadline-addendum). The tag `submission-2026-12-13` points to `215b672` (merge of PR #13, 13 December 2026, 09:59 Istanbul time), an earlier snapshot of `main`; it is kept unchanged and is not the final submission. Commit dates and run ids (UTC, for example `run_20261213T192551Z`) are as recorded. Some commit messages from 13 and 14 December, among them the merge commits of PRs #26 to #28, treat 13 December 23:00 as the deadline; that assumption was wrong, and the history is not rewritten (`docs/decisions.md`, 2026-12-14 tag entry).

## Submission Materials

| Material | Path | Status |
|---|---|---|
| Final evaluation report | `results/final/report.md` | Final for this submission: FLORES+ devtest results, significance, decoding ablation, NTREX-128 second test set, speed, the blind human evaluation, and the status of the judge and error-analysis work |
| Project overview | `README.md` | Team, research questions, headline results, reproduction steps, repository structure, data and licence, limitations |
| Automatic metrics (BLEU, chrF++, paired bootstrap) | `outputs/translations/metrics_m3_*.csv`, `outputs/translations/bootstrap_m3_*.json` | Final; hashed in `results/handoff_manifest.json` (PR #11, merged 12 December 2026) |
| METEOR, COMETKiwi and COMET-DA (FLORES+) | `results/comet_meteor/flores_all_systems_comet_meteor.csv`; values in `README.md` and `results/final/report.md` | Supplementary: Abdullah Gamal's run (PR #18); scored outside the run pipeline, not reproducible from this repository, not hash-locked, no CIs (`results/comet_meteor/README.md`) |
| NTREX-128 second test set | `results/ntrex128/` | Exploratory: five systems Chinese→Turkish, NLLB beam sweep, NLLB Turkish→Chinese, COMETKiwi and COMET-DA; scores and hashes (PR #9); the raw Chinese and Turkish files are in `data/ntrex_raw/` (PR #36), and the run input `data/ntrex128_zh_tr.jsonl` with its builder `scripts/build_ntrex_jsonl.py` (PR #38) |
| Run manifests and handoff hashes | `outputs/translations/<system>/<split>/<beam>/run-manifest.json`, `results/handoff_manifest.json` | Final; `verify_submission.py --stage final` checks all 43 hashes (38 files under `outputs/translations/`, the 3 human-label files and the 2 judge files `results/kappa_report.json` and `results/judgments_safe/run_20261213T192551Z.json`) |
| Pinned model revisions | `outputs/translations/model_revisions.json` | Hugging Face revision of every translation model and tokenizer; also recorded in each run manifest |
| Figures | `figures/member3/`, `figures/judging/`, `figures/README.md` | 14 `member3/` figures (PNG + SVG) and 10 `judging/` figures (PNG), each with its data file |
| Human evaluation | `evals/human_blind_labels.jsonl`, `results/human_blind_labels.sha256`, `results/human_blind_reconstruction.json`, `evals/README.md`, `scripts/human_blind_labels.py` | Final: 100 blind labels exported and hash-locked (13 Dec 2026), A/B mapping rebuilt by exact text match (`reconstruct`); headline on the 60 FLORES+ devtest pairs: NLLB pivot preferred 28, direct 18, tie 14 (sign test p = 0.18, not significant) |
| LLM judge council | `src/ch2tr/judging/`, `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`, `scripts/06b_round_kappa.py`, `scripts/run_nim_judge_and_kappa.py`, `docs/judging.md`, `results/kappa_rounds_partial.json`, `results/judge_run_status_2026-12-13.md` | Three-round single-judge run, replacing the round-1 κ first reported in PR #26: NVIDIA NIM `moonshotai/kimi-k3.1-pro` on the free tier, temperature 0, single judge (Claude and Gemini not run), batched prompt `v1-batch-terse` (5 items per call; verdict and target-language flags only, no rationale), the 100 human-labelled items only; all three rounds finished at 00:13:44 TST on 14 December (run `run_20261213T192551Z`, one resume, 300 of 300 records). The pre-registered council κ, the council Fleiss' κ of `experiments/PROTOCOL.md` §6, cannot be computed with one judge. FLORES+ devtest, human label vs the judge's final label: Cohen's κ = 0.2749 (95% CI 0.1033 to 0.4465, n = 60, McHugh band warning (<0.60, McHugh 2012 rule of thumb), observed agreement po = 0.4667); swap κ 0.3633: swapping A and B changed 21 of 60 verdicts, 14 of them DIRECT↔PIVOT position flips (`results/kappa_report.json`; per round: `results/kappa_rounds_partial.json`). Weak agreement and position-sensitive, so no system comparison rests on the judge; diagnostics computed, not reported. Turkish-only human labels from one annotator: a sanity check, not bilingual calibration. Runs: `results/judge_run_status_2026-12-13.md` |
| Exploratory judges | `results/kappa_inter_judge_exploratory.json`, `results/third_judge_exploratory.md`, `results/exploratory_judges/` (`minimax/`; `jev/` after the deadline) | Exploratory, judges chosen post hoc: a blinded Claude judge on round 1 (human vs Claude κ 0.425, 95% CI 0.2405 to 0.6095) and NVIDIA NIM `minimaxai/minimax-m3.1-flash` on three rounds (final-label κ 0.2199); after the deadline, TypeSafe AI Jev (PR #41; final-label κ 0.2031). None changes the reported κ or any system comparison |
| MQM error analysis table | `analysis/mqm_error_table.md` | Provisional (PR #14): one primary MQM tag per beam-4 diagnostic output (250 forward, 30 reverse) with hop attribution; team diagnostics only, never pooled with FLORES+; no independent bilingual check |
| Six contrast cases | `analysis/six_contrast_cases.md` | Provisional: four cases from team diagnostics; the two judge cases are not filled in |
| Turkish spot check and reference-review queue | `analysis/turkish_spot_check.md`, `analysis/diagnostic_reference_review.md` | AI-assisted 24-item spot check; 24-item queue for an independent bilingual review, which was not done |
| Frozen experiment protocol | `experiments/PROTOCOL.md` | Frozen (v1.1); later changes are dated entries in `docs/decisions.md` |
| Dataset & leakage handoff | `data/leakage_audit.json`, `data/splits/`, `docs/dataset.md` | Done (PR #5, 10 Dec 2026): leakage audit `ZERO_OVERLAP_VERIFIED` (v1.1); split ID manifests committed |
| Diagnostic suites (50 primary + 10 reverse) | `data/diagnostics/zh_tr_diagnostics.jsonl`, `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | Seed + tool-drafted (unchecked); results not reported in this submission (references have no native-speaker check) |
| Presentation deck & outline | `presentation/CH2TR_Presentation.pptx`, `presentation/SLIDE_OUTLINE.md` | Final deck for 14 December 2026 (Raşit Isaoglu, PRs #14, #15, #16 and #19; judge-status wording revised by Raouf in PRs #22, #24, #26, #27 and #30): five slides for the two-minute talk, with speaker notes; the outline gives the source of every number and a method appendix |
| Member contribution records | `contributions/<Name>_<id>_<login>.md` | One record per member (6); index and commit counts in `contributions/README.md` |

## Fresh-Clone Verification

Run these commands from a fresh clone with **Python 3.11 or 3.12** (`numpy==1.26.4`, required by `unbabel-comet==2.2.7`, has no wheels for Python 3.13 or later). Scores are only ever computed on Python 3.12, because CPython 3.12 changed float `sum()` via Neumaier summation; CI runs the tests on 3.11 and 3.12. `scripts/verify_submission.py` uses the standard library only. No GPU, API key or gated access is needed.

Linux / macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/verify_submission.py --stage final   # leakage certificate + 43 handoff hashes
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

Expected output on `main`: the verifier ends with `CH2TR verify_submission OK (verified 43 handoff file(s); verified 10 post-deadline addendum file(s))` and exits 0 (at the tag it ends with `(verified 43 handoff file(s))`). `pytest` with this lean install (`requirements/dev.txt`, as CI runs it on Ubuntu and Windows) reports `919 passed, 6 skipped` on Python 3.12 and `907 passed, 18 skipped` on Python 3.11; with the full environment (`requirements.txt`) it reports `925 passed` on Python 3.12. At tag `submission-2026-12-14` the full environment reported `825 passed`.

## Post-Deadline Addendum

Merged on 14 December 2026 after the 09:00 deadline; not part of tag `submission-2026-12-14`, and no headline number changed. Dated record: `docs/decisions.md` (entries marked "after the deadline"). `results/addendum_manifest.json` hash-locks the 10 result files below, and `scripts/verify_submission.py` checks them.

| Material | Path | What it adds |
|---|---|---|
| Jev judge (PR #41) | `src/ch2tr/judging/jev.py`, `results/exploratory_judges/jev/` | One live exploratory run of TypeSafe AI Jev (frozen prompt `v1`, one item per call): final-label κ 0.2031 (95% CI 0.0268 to 0.3795, n = 60) |
| Judge κ recompute (PR #42) | `scripts/recompute_kappa.py`, `results/judgments_safe/` (minimax and Jev exports added), `results/exploratory_judges/kappa_recompute.json` | Rebuilds the kimi, minimax and Jev κ reports from the committed text-free exports and the locked labels; all match; REVIEW-excluded sensitivity κ 0.4749, 0.299, 0.3105 |
| Jev run metadata generator (PR #42) | `scripts/make_jev_run_metadata.py`, `results/exploratory_judges/jev/usage.jsonl` | Rebuilds `jev/run_metadata.json` byte for byte (`--check`) |
| NTREX-128 predictions and re-scoring (PR #42) | `results/ntrex128/predictions/`, `scripts/recompute_ntrex_metrics.py`, `results/ntrex128/recompute_m2m100_opus.json` | M2M100 direct and pivot and OPUS-MT pivot beam-4 predictions (CC BY-SA 4.0); re-scored on CPU to the committed BLEU, chrF++ and bootstrap values |
| Fresh-clone run check (PR #42) | `python -m ch2tr.translation.diagnostics_tools verify-runs --skip-missing-predictions` | Checks the run manifests without the git-ignored FLORES+ predictions |
| Report sections and corrections (PR #42) | `results/final/report.md`, `README.md`, `docs/decisions.md` | Introduction, Related work, Discussion, Conclusion, Ethics; corrected kimi swap count (21 of 60 changed, 14 flips), OPUS-MT baseline wording, linguistics and test counts |
| Review follow-ups (PR #43) | `results/final/report.md`, `README.md`, `NOTICE`, `src/ch2tr/translation/base.py`, `docs/decisions.md` | Wording fixes from an adversarial review of PR #42 (scope of the κ recompute, OPUS-MT related work, data-use disclosure, post-deadline markers); `--skip-missing-predictions` no longer hides other run errors; recompute scripts exit 2 on a missing input; byte-exact Jev `--check` |

## Lighter-Clone Note

Raw FLORES+ text, model weights, and the per-sentence FLORES+ prediction dumps are intentionally excluded from Git (see `.gitignore` and `NOTICE`); so are the NLLB NTREX-128 predictions. After the deadline (PR #42) the M2M100 and OPUS-MT NTREX-128 beam-4 predictions were committed in `results/ntrex128/predictions/`. To reproduce translation and evaluation runs from scratch on a GPU, follow `docs/reproducibility.md` after accepting the gated terms for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da` on the Hugging Face Hub with your own account.
