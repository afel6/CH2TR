# CH2TR Submission Guide

This document lists all submission materials and provides the fresh-clone verification steps for graders and reviewers.

## Submission Materials

| Material | Path | Status |
|---|---|---|
| Presentation outline & speaker script | `presentation/SLIDE_OUTLINE.md`, `presentation/SPEAKER_SCRIPT.md` | Scaffolded |
| Final evaluation report | `results/final/report.md` | Automatic-metric results written from verified scores (12 Dec 2026); human-evaluation, judge and error-analysis sections pending (`[TODO]` slots) |
| Automatic metrics summary CSV | `results/metrics_summary.csv` | Not generated yet. The scores are in (12 Dec 2026): BLEU/chrF++ in `outputs/translations/metrics_m3_devtest_1012.csv` (PR #11, merged 12 Dec 2026); METEOR/COMETKiwi/COMET-DA from Abdullah's run (results file not yet committed) |
| Judge agreement & Kappa report | `results/kappa_report.json` | Judge runner merged (PR #6, 12 Dec 2026); pending locked human labels (PR #8) and the live judge run |
| MQM error analysis table | `analysis/mqm_error_table.md` | Skeleton ready |
| Six contrast cases | `analysis/six_contrast_cases.md` | Skeleton ready |
| Frozen experiment protocol | `experiments/PROTOCOL.md` | Frozen (v1) |
| Dataset & leakage handoff | `data/leakage_audit.json`, `data/splits/`, `docs/dataset.md` | Done (PR #5, 10 Dec 2026): leakage audit `ZERO_OVERLAP_VERIFIED` (v1.1); split ID manifests committed |
| Diagnostic suites (50 primary + 10 reverse) | `data/diagnostics/zh_tr_diagnostics.jsonl`, `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | Seed + agent-drafted (unchecked) |
| Member contribution records | `contributions/*.md` | Initialized |

## Status (12 December 2026)

Done:

- [x] FLORES+ devtest scores in: BLEU and chrF++ (Omar, PR #11); METEOR, COMETKiwi and COMET-DA (Abdullah), verified against Omar's BLEU/chrF++ on 12 December.
- [x] PR #6 merged: three-round judge runner with council outputs.
- [x] Final report and README results written from the verified scores; the team `[TODO]` slots remain.
- [x] PR #11 merged on 12 December (merge commit `1a6357d`, Omar's commits kept, after his 2 hash fixes); `results/handoff_manifest.json` regenerated and the scaffold test rewritten in the same commit (`4107bb3`); the final-stage check passes 38/38.

Pending:

- [ ] PR #8 verdict (Mohamed) → merge → export the locked labels to JSONL. PR #8 now conflicts with `main` (12 December). Its rebase must keep `test_verify_final_stage_passes_with_committed_handoff_manifest` in `tests/test_data_integrity.py` and must not restore the old `test_verify_final_stage_fails_on_scaffold` assertion `returncode == 2`, which fails now that the handoff manifest is committed.
- [ ] PR #10: retarget to `main` or cut. It merges cleanly onto the current `main`, but has 3 conflicts once PR #8 is in, 4 failing tests and no CI run yet.
- [ ] Human-evaluation (Raşit), judge-verdict (Mohamed) and diagnostic-score (Abdullah) sections of `results/final/report.md`.
- [ ] Add the deck file to the repository (Raşit finalises; check the `[S]` source keys).
- [ ] MQM table and contrast cases (Raşit), or remove those claims.
- [ ] Run the submission-correctness check on the graded version before submitting.
- [ ] Submit on Sunday 13 December at about 20:00 Istanbul time for buffer (deadline 23:00 Istanbul; the link closes Monday 14 December 09:00). Presentation: Monday 14 December.

## Fresh-Clone Verification (TURAS Standard)

Run these commands from a fresh clone of the repository using **Python 3.12** (pinned because CPython 3.12 changed float `sum()` via Neumaier summation; CI also runs the tests on 3.11, but scores are only ever computed on 3.12):

```powershell
# 1. Create a clean Python 3.12 virtual environment and install lean dev dependencies + package
py -3.12 -m venv .venv
# Linux/macOS: python3.12 -m venv .venv, then .venv/bin/python wherever .venv\Scripts\python appears
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python -m pip install --no-deps -e .

# 2. Standard-library verification (for the graded version add --stage final: it needs the real leakage audit
#    from scripts/01_prepare_flores.py and results/handoff_manifest.json)
.venv\Scripts\python scripts\verify_submission.py

# 3. Run offline unit tests (tests needing optional GPU/API packages skip cleanly)
.venv\Scripts\python -m pytest -q

# 4. Inspect environment / GPU / gated Hugging Face access
.venv\Scripts\python scripts\check_env.py
```

## Lighter-Clone Note

Raw FLORES+ text, model weights, and full per-sentence JSONL prediction dumps are intentionally excluded from Git (see `.gitignore` and `NOTICE`). To reproduce translation and evaluation runs from scratch on a T4 GPU (Colab/Kaggle), follow `docs/reproducibility.md` after accepting the gated terms for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da` on Hugging Face Hub, each on your own account. In the team, Almutesim (`Sam-Ali23`) does this for FLORES+ and Abdullah (`abdu3061`) for COMETKiwi; never an agent, never Raouf (`BLOCKED.md` item 4).
