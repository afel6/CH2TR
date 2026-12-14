# Tests

Every test runs offline: no network, no API key, no GPU and no FLORES+ text (synthetic data or committed text-free
files only). A few tests skip when an optional package such as `nltk` or a judge SDK is not installed.

```bash
python -m pip install -r requirements/dev.txt
python -m pip install --no-deps -e .
python -m pytest
```

| File | Covers |
|---|---|
| `test_data.py` | Diagnostics files, stratified sampling, SHA-256 leakage audit |
| `test_data_integrity.py` | Leakage pairs, NFC hashing, staged leakage certificate, sampling seed and terciles, one seed per diagnostic record |
| `test_env.py` | Environment and gated-access checks (fake Hub API) |
| `test_evaluation.py` | sacreBLEU (`13a` and `zh` tokenizers), chrF++, paired bootstrap, metrics CSV header |
| `test_translation.py` | Direct and pivot translation pipelines |
| `test_gemini_flores_guard.py` | FLORES+ text never reaches the Gemini judge |
| `test_judging.py` | Judge council, 10-item dry run, A/B swap remapping, kappa |
| `test_judge_runner.py` | Judge runner input checks, bounded retries, council rows |
| `test_judge_clients.py` | Live judge request payloads, built without sending |
| `test_judge_parsing_prompts.py` | Reply parsing, failure codes, redaction, v2 prompts |
| `test_judge_security_resume.py` | Provenance, provider authorization, key protection, run manifests, resume |
| `test_judge_statistics.py` | Kappa, rates, strata, safe export, calibration gate, offline end-to-end flow |
| `test_judge_pairs.py` | Judge-input builder |
| `test_judge_readiness.py` | Live-run readiness checker |
| `test_human_blind_draw.py`, `test_human_blind_guard.py`, `test_human_blind_labels.py`, `test_human_blind_reconstruct.py` | Human blind label tool: slot draw, path guard, key, annotation sheet, CSV rules, export, reconstruction by exact text match |
| `test_judge_batch.py` | Batched judge prompts (`v1-batch`, `v1-batch-terse`): replies keyed by id, validated per item, re-asked in smaller chunks, resume |
| `test_round_kappa.py` | `06b_round_kappa.py`: per-round kappa from complete or fully covered partial round files, human-label lock, ids-free and text-free output |
| `test_inter_judge_kappa.py` | `06c_inter_judge_kappa.py`: exploratory kappa of two judge runs against the human labels and each other |
| `test_blind_judge_kit.py` | `06d_blind_judge_kit.py`: renders the NIM judge's terse batch prompts to files and collects replies into a judge run |
| `test_run_nim_judge_and_kappa.py` | `run_nim_judge_and_kappa.py`: input hash checks and early exits; the judge and kappa steps are replaced by stand-ins |
| `test_no_flores_text_committed.py` | Tracked outputs, results, figures, contributions and presentation files hold no FLORES+ text |
| `test_verify_submission.py` | `scripts/verify_submission.py` |
| `test_typesafe_judge.py` | Post-deadline (PR #41): TypeSafe Jev client request and reply contract, built without sending (stubbed HTTP) |
| `test_recompute_kappa.py` | Post-deadline (PR #42): `recompute_kappa.py`, `make_jev_run_metadata.py --check`, the addendum manifest and `recompute_ntrex_metrics.py` (rescore and tamper refusal) |

`conftest.py`, `human_blind_data.py` and `judge_stubs.py` hold shared fixtures and stand-ins.
