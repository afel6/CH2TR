# Outputs Directory

Committed files hold no FLORES+ source, reference or system output. Prediction and judgment JSONL files are
gitignored (`.gitignore`, FLORES+ terms).

| Path under `outputs/translations/` | What it holds |
|---|---|
| `<system>/<split>/<beam>/run-manifest.json` | One per run: model revisions, decoding, environment, latency summary and SHA-256 of the input, predictions and intermediate English |
| `<system>/runs_index.json` | Index of that system's runs |
| `<system>/run-manifest.json` | Copy of that system's latest run manifest, kept for older paths |
| `metrics_m3_*.csv` | BLEU and chrF++ per system, beam and stratum; the first line records the Python and sacreBLEU versions |
| `bootstrap_m3_*.json` | Paired bootstrap results on chrF++ for the same runs |
| `m3_max_token_flag_analysis.json`, `m3_nllb_direct_repro_comparison.json` | Max-token flag audit; NLLB direct latency reproduction |
| `model_revisions.json` | Pinned Hugging Face revisions of the models |
| `*_inventory.json`, `rtx3060_benchmark_report.json` | File inventories of the handoff; RTX 3060 benchmark |

`results/handoff_manifest.json` lists the SHA-256 of 43 files: 38 of these, the 3 human-label files
(`evals/human_blind_labels.jsonl`, `results/human_blind_labels.sha256`, `results/human_blind_reconstruction.json`) and the 2 judge result files (`results/kappa_report.json`, `results/judgments_safe/run_20261213T192551Z.json`);
`python scripts/verify_submission.py --stage final` checks them. `scripts/02_run_nllb.py` and `scripts/03_run_opus_pivot.py` write here by default: for a new run pass
`--output-dir .cache/<name> --no-legacy-aliases` so the hashed files stay unchanged.
