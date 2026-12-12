# Results

| Path | What it holds |
|---|---|
| `final/report.md` | Final report: headline results, decoding ablation, limitations and the source of every number |
| `handoff_manifest.json` | SHA-256 of the 38 hashed result files under `outputs/translations/`; `scripts/verify_submission.py --stage final` checks them |
| `ntrex128/` | NTREX-128 second test set (exploratory): metrics, COMET scores, bootstrap files, run manifest and report (`ntrex128/README.md`) |

The FLORES+ metric CSVs and bootstrap JSONs stay in `outputs/translations/` (`outputs/README.md`), because their
paths are hashed in `handoff_manifest.json`. `kappa_report*.json` and `human_blind_labels.sha256` are written here by
the judge and label tools; neither exists in this submission.
