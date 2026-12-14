# NTREX-128 second test set (zh↔tr, n = 1,997)

Results from the full NTREX-128 benchmark, plus a hash-level reproduction check of the 13 diagnostics runs (50- and 10-sentence sets)
(no diagnostics scores are reported).
Run 2026-12-10 on an RTX 5070 Ti Laptop GPU (sm_120). Code: repo scripts `02_run_nllb.py`, `03_run_opus_pivot.py`, `04_eval_metrics.py`.
`MOH` in `REPORT.md`, `MANIFEST.json`, `oom_diagnosis.md` and the `moh_*` keys of `diagnostics_repro_vs_omar.json` is the host name of the borrowed laptop; it does not refer to a team member.
Settings: FP32, batch 8, 1 warm-up batch, max_new_tokens 512, pinned HF revisions (the commits in
`outputs/translations/model_revisions.json`; each run's `revision` and `hop2_revision` in `MANIFEST.json`). Beam 4 was fixed before any run
([PROTOCOL §4](../../experiments/PROTOCOL.md)).
Metrics re-scored with `04_eval_metrics.py` from main @ 0fe599a: byte-identical to the original scoring.

**Exploratory:** the NLLB beam sweep (beams 1, 4 and 8) and the tr→zh runs (NLLB direct and pivot only) are
exploratory; they do not select a beam or change the protocol. For tr→zh, read BLEU (`--tokenize zh`) first: chrF++
word n-grams barely match on Chinese, which is written without spaces (see `REPORT.md` section 3).

## Data licence, provenance and `stratum=devtest` label

NTREX-128 (Microsoft): Federmann et al. 2022, "NTREX-128 - News Test References for MT Evaluation of 128 Languages",
Proceedings of the First Workshop on Scaling Up Multilingual Evaluation (SUMEval 2022). Source repository:
`MicrosoftTranslator/NTREX` (`NTREX-128/` directory, commit `468c6b6`; full hash and file SHA-256 in
[`data/ntrex_raw/README.md`](../../data/ntrex_raw/README.md)); verified filenames are recorded in
[`data/splits/ntrex_filenames.json`](../../data/splits/ntrex_filenames.json) (`newstest2019-ref.zho-CN.txt` and
`newstest2019-ref.tur.txt`, n = 1,997), and the input JSONL SHA-256 is recorded in `MANIFEST.json`. Licence:
CC BY-SA 4.0 (see [NOTICE](../../NOTICE) item 6 and [licenses/CC-BY-SA-4.0.txt](../../licenses/CC-BY-SA-4.0.txt)).
The raw Chinese and Turkish files are committed unmodified in [`data/ntrex_raw/`](../../data/ntrex_raw/README.md), and the run input built from them in `data/ntrex128_zh_tr.jsonl`; all three SHA-256 match `data_sha256` in `MANIFEST.json`. At the deadline no per-sentence predictions were committed here, only SHA-256 hashes, run settings and aggregate scores. After the deadline (14 December 2026, PR #42) the zh→tr beam-4 predictions of M2M100 direct, M2M100 pivot and the OPUS-MT pivot were added in [`predictions/`](predictions/README.md), under CC BY-SA 4.0 like NTREX-128; the NLLB predictions are still not committed.

**Note on `stratum=devtest` in the frozen CSVs:** every CSV under `metrics/` and `comet_metrics/` records
`stratum=devtest` because `scripts/04_eval_metrics.py` writes `devtest` as its default non-diagnostic stratum label.
NTREX-128 has no `devtest` split; all 1,997 rows are the full NTREX-128 test set. The frozen CSVs are left unchanged
to preserve their `MANIFEST.json` SHA-256 hashes.

## Files

| Path | Content |
|---|---|
| `REPORT.md` | All result tables (BLEU, chrF++, COMETKiwi, COMET-DA, timing, VRAM, bootstrap CIs) |
| `MANIFEST.json` | Every run: settings, model revisions, timestamps, SHA-256 of inputs, predictions, intermediate English and result files. `<local_runs>/` marks paths on the run machine |
| `metrics/` | `04_eval_metrics.py` CSVs and paired-bootstrap JSON on sentence-level chrF++ (3,000 resamples, seed 42). `ntrex_nllb_beam_sweep*` and `ntrex_tr2zh_beam4*` are exploratory |
| `comet_metrics/` | Supplementary COMETKiwi and COMET-DA for the 11 NTREX runs: `ntrex128_all_systems_comet.csv` (all runs) and `per_run/` (one CSV per run). No CIs; not validated for zh-tr (see `REPORT.md` section 4). METEOR was not run. `results/comet_meteor/ntrex128_all_systems_comet.csv` holds the same rows |
| `diagnostics_repro_vs_omar.json` | Hash comparison with `outputs/translations/diagnostics_handoff_inventory.json` |
| `predictions/` | Post-deadline: zh→tr beam-4 predictions of `m2m100_direct`, `m2m100_pivot` and `opus_pivot` (1,997 rows each; pivot rows include the intermediate English); SHA-256 equal to `predictions_sha256` in `MANIFEST.json` ([`predictions/README.md`](predictions/README.md)) |
| `recompute_m2m100_opus.json` | Post-deadline: output of `scripts/recompute_ntrex_metrics.py --write`, the re-scored BLEU, chrF++, sacreBLEU signatures and paired bootstrap of those three systems, all equal to the committed `metrics/` files |
| `oom_diagnosis.md` | Why NLLB runs needed `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (allocator only; no output change) |

## Reproducing the `MANIFEST.json` hashes

`results_sha256` hashes the files as written on the run machine, under that machine's paths: `results/ntrex128/<name>`
is `metrics/<name>` here, `results/REPORT.md` is `REPORT.md` and `results/diagnostics_repro_vs_omar.json` is
`diagnostics_repro_vs_omar.json`. Git stores every file here with LF line endings (`.gitattributes`), so restore the
original endings before hashing:

- metric CSVs: the first line (the `# python_version=...` comment) ends with LF and every later line with CRLF, because
  `write_metrics_csv` (`src/ch2tr/evaluation/metrics.py:203-207`) writes the comment itself and then lets Python's csv
  module write the rows, which it ends with CRLF;
- `diagnostics_repro_vs_omar.json`: CRLF on every line;
- bootstrap JSONs and `REPORT.md`: hash the file as stored (LF).

The `results/REPORT.md` entry hashes the current `REPORT.md` (recomputed on 14 Dec 2026, after its last edit in `036faca`), and
the entries for the removed diagnostics CSVs were dropped. `results/model_verification_MOH.json` is listed but not
committed. `MANIFEST.json` lists two NLLB direct tr→zh NTREX runs at beam 4 (`beam4` at 15:31 UTC and `beam4_137051a8`
at 16:41 UTC). Both have the same `hypotheses_text_sha256`, so the second run reproduced the first exactly;
`REPORT.md` takes its timing from the later run (0.112 s per sentence; the earlier run took 0.115 s).

## Notes

Not included: the NLLB predictions, the predictions of the beam sweep and of the tr→zh runs, and raw per-job logs (the M2M100 and OPUS-MT zh→tr beam-4 predictions are in `predictions/` since PR #42). The NTREX text is in `data/`: raw files in `data/ntrex_raw/`, the run input in `data/ntrex128_zh_tr.jsonl` (rebuilt by `scripts/build_ntrex_jsonl.py`).
`04_eval_metrics.py` labels the scored rows "devtest" (its fixed name for non-diagnostic ids); here they are NTREX-128.
NTREX-128 is English-original, which structurally favours the pivot (`docs/decisions.md`).
