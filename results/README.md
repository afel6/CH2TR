# Results

| Path | What it holds |
|---|---|
| `final/report.md` | Final report: headline results, decoding ablation, human evaluation, limitations and the source of every number |
| `handoff_manifest.json` | SHA-256 of the 41 hashed result files: 38 under `outputs/translations/` and the 3 human-label files; `scripts/verify_submission.py --stage final` checks them |
| `human_blind_labels.sha256` | Lock of `evals/human_blind_labels.jsonl`: the SHA-256 of the labels file, checked by the judge runner and `scripts/06_compute_kappa.py` |
| `human_blind_reconstruction.json` | Text-free record of how the blind labels were unblinded by exact text match (`evals/README.md`): method, input hashes, match and orientation counts, verdict, fluency and sign-test summaries; no text, no item ids |
| `ntrex128/` | NTREX-128 second test set (exploratory): metrics, COMET scores, bootstrap files, run manifest and report (`ntrex128/README.md`) |

The FLORES+ metric CSVs and bootstrap JSONs stay in `outputs/translations/` (`outputs/README.md`), because their
paths are hashed in `handoff_manifest.json`. `kappa_report*.json` is written here by the judge tools; it does not
exist in this submission, because the live judge run is pending.
