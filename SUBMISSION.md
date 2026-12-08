# CH2TR Submission Guide

This document lists all submission materials and provides the fresh-clone verification steps for graders and reviewers.

## Submission Materials

| Material | Path | Status |
|---|---|---|
| Presentation outline & speaker script | `presentation/SLIDE_OUTLINE.md`, `presentation/SPEAKER_SCRIPT.md` | Scaffolded |
| Final evaluation report | `results/final/report.md` | Pending full GPU/judge runs |
| Automatic metrics summary CSV | `results/metrics_summary.csv` | Pending full runs |
| Judge agreement & Kappa report | `results/kappa_report.json` | Pending full runs |
| MQM error analysis table | `analysis/mqm_error_table.md` | Skeleton ready |
| Six contrast cases | `analysis/six_contrast_cases.md` | Skeleton ready |
| Frozen experiment protocol | `experiments/PROTOCOL.md` | Frozen (v1) |
| Dataset & leakage handoff | `data/leakage_audit.json`, `data/splits/`, `docs/dataset.md` | Scaffolded |
| Diagnostic suites (50 primary + 10 reverse) | `data/diagnostics/zh_tr_diagnostics.jsonl`, `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | Seed + agent-drafted (unchecked) |
| Member contribution records | `contributions/*.md` | Initialized |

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
