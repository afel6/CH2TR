# CH2TR Scripts

All scripts in this folder are thin CLI wrappers around `src/ch2tr/` — **except** `verify_submission.py`, which is standalone and uses the Python standard library only.

| Script | Purpose |
|---|---|
| `verify_submission.py` | Standalone stdlib-only verifier (frozen protocol, split disjointness, SHA-256 checks, score recomputation) |
| `check_env.py` | Print Python version, CUDA/GPU status, package versions, and gated HF access status |
| `01_prepare_flores.py` | Load gated FLORES+ (`cmn_Hans` / `tur_Latn`), verify 997/1,012 counts, build `test_300.jsonl`, run SHA-256 leakage audit, inspect NTREX-128 & OPUS |
| `02_run_nllb.py` | Run NLLB-200-distilled-600M (or `--model m2m100_418M`) direct & pivot + greedy/beam sweep + intermediate English logging |
| `03_run_opus_pivot.py` | Run OPUS-MT two-hop pivot (`zh→en→tr`) and reverse (`tr→zh`) + intermediate English logging |
| `04_eval_metrics.py` | Compute sacreBLEU (`13a` / `--tokenize zh`), chrF++, METEOR, COMET-da, COMETKiwi, paired bootstrap 95% CIs (`n=3000`); devtest items only by default, `--score-diagnostics` adds a separate `diagnostic` stratum row |
| `05_run_judges.py` | Run stateless Rounds 1–3 across the 3-judge council (including 10-item 1-judge dry-run mode) |
| `06_compute_kappa.py` | Map positional A/B labels back to system identities and compute Cohen's κ, Fleiss' κ, confusion matrices, and human-vs-LLM κ (with 95% CI) on devtest items; diagnostics reported separately as `diagnostics_stratum` |
| `07_make_plots.py` | Generate figures in `figures/` from results CSV/JSON with source-file citations in captions |
