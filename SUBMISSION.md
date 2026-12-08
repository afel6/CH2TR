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

Run these commands from a fresh clone of the repository using **Python 3.11 or 3.12** (Python 3.12 is pinned because CPython 3.12 changed float `sum()` via Neumaier summation; never compare sacreBLEU scores across Python 3.11 and 3.12):

```bash
# 1. Standalone standard-library verification (no venv or pip required)
python scripts/verify_submission.py

# 2. Create a clean virtual environment and install lean dev dependencies + package
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
# .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements/dev.txt
python -m pip install --no-deps -e .

# 3. Run offline unit tests (tests needing optional GPU/API packages skip cleanly)
python -m pytest -q

# 4. Inspect environment / GPU / gated Hugging Face access
python scripts/check_env.py
```

## Lighter-Clone Note

Raw FLORES+ text, model weights, and full per-sentence JSONL prediction dumps are intentionally excluded from Git (see `.gitignore` and `NOTICE`). To reproduce translation and evaluation runs from scratch on a T4 GPU (Colab/Kaggle), follow `docs/reproducibility.md` after accepting the gated terms for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da` on Hugging Face Hub.
