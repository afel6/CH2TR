# CH2TR Scripts

All scripts in this folder are thin CLI wrappers around `src/ch2tr/` — **except** `verify_submission.py`, which is standalone and uses the Python standard library only.

| Script | Purpose |
|---|---|
| `verify_submission.py` | Standalone stdlib-only verifier: frozen protocol, counts, split disjointness, leakage certificate, SHA-256 of handoff files. It does not recompute scores (that needs sacreBLEU; re-run `04_eval_metrics.py`). `--stage scaffold` (default) accepts a `PENDING` leakage audit; `--stage final` needs `ZERO_OVERLAP_VERIFIED` and `results/handoff_manifest.json` |
| `human_blind_labels.py` | Human blind labels: `build-key` (Mohamed; draws the 100 slots from the council's paired file and writes the private key plus the annotation CSV), `check` (Raşit; validates the filled CSV, writes nothing), `export` (Mohamed; writes `evals/human_blind_labels.jsonl` and `results/human_blind_labels.sha256`). Logic in `src/ch2tr/evaluation/human_blind.py` |
| `check_env.py` | Print Python version, CUDA/GPU status, package versions, and gated HF access status |
| `01_prepare_flores.py` | Load gated FLORES+ (`cmn_Hans` / `tur_Latn`), verify 997/1,012 counts, build `test_300.jsonl` (seed 20261214, domain × length tercile), run the NFC SHA-256 + n-gram leakage audit (dev ∩ devtest, diagnostics ∩ dev ∪ devtest), inspect NTREX-128 & OPUS |
| `02_run_nllb.py` | Run NLLB-200-distilled-600M (or `--model m2m100_418M`) direct & pivot + greedy/beam sweep + intermediate English logging |
| `03_run_opus_pivot.py` | Run OPUS-MT two-hop pivot (`zh→en→tr`) and reverse (`tr→zh`) + intermediate English logging |
| `04_eval_metrics.py` | Compute sacreBLEU (`13a` / `--tokenize zh`), chrF++, METEOR, COMET-da, COMETKiwi, paired bootstrap 95% CIs (`n=3000`; reported for chrF++ only in this submission, the COMET CIs of `--with-comet` were not run); devtest items only by default, `--score-diagnostics` adds a separate `diagnostic` stratum row |
| `05_run_judges.py` | Run stateless Rounds 1–3 across the judge council: NIM + Claude on every item, Gemini on trusted team diagnostics only (10-item 1-judge dry run, `--mock`, `--direction zh-tr\|tr-zh`, `--resume`, `--candidate-manifests`); writes a run manifest (`docs/judging.md`) |
| `06_compute_kappa.py` | For one complete run: map positional A/B labels back to system identities and compute Cohen's κ (undefined when p_e = 1), Fleiss' κ, CIs, per-vote/per-item rates, Round 3 conflict and preference change, confusion matrices and human-vs-LLM κ on devtest items; diagnostics reported separately as `diagnostics_stratum`; also writes the ID-only review queue, the allowlisted safe export and figures (mock runs stay in the run dir) |
| `build_judge_pairs.py` | Build the judge input `outputs/judgments/paired_test_300.jsonl` from the approved direct/pivot run manifests and the authorized `data/raw/test_300.jsonl`; checks the recorded `judge_pair`, run status, decoding, prediction hashes, exact id coverage and the committed source/reference hashes; writes a text-free `.pairs.json` sidecar (`docs/judging.md` §8a). |
| `check_judge_readiness.py` | Offline READY / BLOCKED / MISSING / INVALID list of every live-run prerequisite with owners; no network or judge call, keys reported present/absent only (`docs/JUDGE_RUNBOOK.md`). |
| `07_make_plots.py` | Plot `results/metrics_summary.csv` and `results/kappa_report.json` into `figures/` with source-file citations in captions; neither input is generated in this submission. The committed figures in `figures/member3/` come from `python -m ch2tr.translation.make_m3_figures` |
