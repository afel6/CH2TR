# Contribution Record — Omar Alzyod

- **Role:** Translation Pipelines Engineer
- **Student ID:** 2409015412
- **GitHub Login:** `Devinci101`
- **Feature Branch:** `feat/omar-translation-pipelines`

## Owned Paths

- `src/ch2tr/translation/`
- `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`
- `configs/decoding/`
- `outputs/translations/`
- `tests/test_translation.py`
- `contributions/OMAR_ALZYOD_2409015412_Devinci101.md`

## Verified Workstation & GPU Environment

- **OS:** Windows 10 (`Windows-10-10.0.19045-SP0`)
- **Python:** `3.12.10` (`.venv` on `D:`; satisfies `>=3.11,<3.13`)
- **GPU:** NVIDIA GeForce RTX 3060 (12,287.38 MiB / 12.0 GB dedicated VRAM, Ampere `sm_86`, Driver `595.79`, driver max CUDA `13.2`)
- **PyTorch:** `2.14.1+cu130` (CUDA `13.0`; built archs: `sm_75`, `sm_80`, `sm_86`, `sm_90`, `sm_100`, `sm_120` — exact same pin as `requirements/gpu.txt`)
- **Core translation pins:** `transformers==4.57.6`, `huggingface-hub==0.36.2`, `sentencepiece==0.2.3`, `protobuf==4.25.9`, `numpy==1.26.4`
- **Model cache:** Gitignored `.hf_cache/` on `D:` (all 6 models verified offline after download).

## Verified Hugging Face Model Revisions

| Model ID | Verified Commit SHA (Model & Tokenizer) | FP32 Load VRAM (MiB) | Key Vocab Check |
|---|---|---|---|
| `facebook/nllb-200-distilled-600M` | `f8d333a098d19b4fd9a8b18f94170487ad3f821d` | 2,354.34 | `zho_Hans=256200`, `eng_Latn=256047`, `tur_Latn=256184`; `cmn_Hans=3 (<unk>)` |
| `facebook/m2m100_418M` | `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636` | 1,853.97 | `zh=128102`, `en=128022`, `tr=128093` |
| `Helsinki-NLP/opus-mt-zh-en` | `cf109095479db38d6df799875e34039d4938aaa6` | 297.58 | Loaded cleanly |
| `Helsinki-NLP/opus-mt-tc-big-en-tr` | `e539fc16a8a1a0ea5950eb339b595bfcce990e90` | 903.86 | Loaded cleanly |
| `Helsinki-NLP/opus-mt-tc-big-tr-en` | `2261c8fc7b1af59caee87f8ff0ecf3fbccfe8391` | 903.86 | Loaded cleanly |
| `Helsinki-NLP/opus-mt-en-zh` | `408d9bc410a388e1d9aef112a2daba955b945255` | 297.58 | `>>cmn_Hans<< = 5` (valid, `unk_id=1`) |

## Implementation Changes & Bugs Fixed (Uncommitted on `feat/omar-translation-pipelines`)

1. **Fixed experiment artifact overwriting (`src/ch2tr/translation/base.py`):**
   - Isolated runs under `outputs/translations/<system>/<dataset_id>/beam<k>/` (`predictions.jsonl`, `intermediate_en.jsonl`, `run-manifest.json`), with automatic `_<input_sha256[:8]>` / `_rN` disambiguation on repeat runs, per-system `runs_index.json`, and backward-compatible legacy alias files.
2. **Corrected latency & GPU telemetry reporting (`src/ch2tr/translation/base.py`):**
   - Added CUDA synchronization around timed batches and per-hop pivot timing (`hop1_total_sec`, `hop2_total_sec`), separated `init_time_sec` and `warmup_sec` from inference, distinguished true single-sentence latency (`batch_size=1`) from batch-amortized throughput (`batch_size > 1`), and recorded peak allocated/reserved VRAM.
3. **Hardened adapters & validation (`src/ch2tr/translation/nllb.py`, `src/ch2tr/translation/opus.py`, `src/ch2tr/translation/base.py`):**
   - Used `torch.inference_mode()` and explicit `do_sample=False`; recorded real 40-char HF commit SHAs for both models and tokenizers; added explicit language-code guards (including catching `cmn_Hans` vs. `zho_Hans` on NLLB), non-silent input/output truncation tracking, CUDA OOM VRAM diagnostics, `--dtype fp32|fp16`, `.close()` VRAM release, duplicate/missing ID validation, `is_mock` / `run_status` separation, and `verify_translation_run(...)`.
4. **Wired decoding presets, revision pinning, and portable verification tools (`scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`, `src/ch2tr/translation/diagnostics_tools.py`):**
   - Loaded `configs/decoding/presets.json` via `--preset greedy|beam` while preserving full CLI compatibility.
   - Added `--revision` / `--hop1-revision` / `--hop2-revision` and `--pin-verified-revisions` (enforcing loaded commit-hash match against the 6 verified 40-char HF SHAs) plus repo-relative path normalization in manifests (`_portable_path`).
   - Preserved model verification, smoke testing, benchmarking, run verification, and handoff inventory generation inside `src/ch2tr/translation/diagnostics_tools.py` (`python -m ch2tr.translation.diagnostics_tools ...`), with saved text-free reports at `outputs/translations/model_revisions.json`, `outputs/translations/rtx3060_benchmark_report.json`, and `outputs/translations/diagnostics_handoff_inventory.json`.
   - **Naming note:** `configs/models.yaml` keys the reverse OPUS-MT entry as `opus_pivot_reverse`, while `scripts/03_run_opus_pivot.py` and `tests/test_translation.py` emit system name `opus_pivot_tr2zh` (consistent with `nllb_direct_tr2zh` / `nllb_pivot_tr2zh`). Preserved `opus_pivot_tr2zh` for compatibility without unilaterally modifying shared `configs/models.yaml`.

## RTX 3060 Benchmark Summary (50 Permitted Primary Diagnostics, Warm-Up = 1 Batch, 0 OOM, 0 Truncations)

| System | Precision | Batch Size | Beams | Total (s) | Throughput (sent/s) | Amortized (s/sent) | Individual P50 / P95 (s, BS=1) | Peak Alloc / Resv (MiB) |
|---|---|---:|---:|---:|---:|---:|---|---:|
| `nllb_direct` | fp32 | 1 | 4 | 22.08 | 2.26 | 0.4416 | 0.390 / 0.862 | 2,416 / 2,438 |
| `nllb_direct` | fp32 | 4 | 4 | 10.56 | 4.73 | 0.2112 | — | 2,583 / 2,684 |
| `nllb_direct` | fp32 | 8 | 4 | 7.71 | 6.48 | 0.1543 | — | 2,801 / 2,990 |
| `nllb_direct` | fp32 | 16 | 4 | 6.76 | 7.40 | 0.1351 | — | 3,227 / 3,502 |
| `nllb_direct` | fp32 | 8 | 1 | 5.24 | 9.54 | 0.1048 | — | 2,465 / 3,566 |
| `nllb_direct` | fp16 | 8 | 4 | 4.88 | 10.24 | 0.0977 | — | 1,454 / 1,548 |
| `nllb_pivot` | fp32 | 1 | 4 | 45.03 | 1.11 | 0.9006 | 0.800 / 1.862 | 2,422 / 2,440 |
| `nllb_pivot` | fp32 | 8 | 4 | 15.62 | 3.20 | 0.3124 | — | 2,845 / 2,990 |
| `nllb_pivot` | fp32 | 8 | 1 | 8.96 | 5.58 | 0.1792 | — | 2,462 / 3,566 |
| `nllb_pivot` | fp16 | 8 | 4 | 9.62 | 5.20 | 0.1924 | — | 1,478 / 1,582 |
| `m2m100_direct` | fp32 | 1 | 4 | 20.78 | 2.41 | 0.4156 | 0.364 / 0.928 | 1,909 / 1,934 |
| `m2m100_direct` | fp32 | 8 | 4 | 6.79 | 7.36 | 0.1359 | — | 2,240 / 2,398 |
| `m2m100_direct` | fp16 | 8 | 4 | 4.25 | 11.77 | 0.0850 | — | 1,149 / 1,256 |
| `m2m100_pivot` | fp32 | 1 | 4 | 40.00 | 1.25 | 0.7999 | 0.703 / 1.658 | 1,910 / 1,934 |
| `m2m100_pivot` | fp32 | 8 | 4 | 13.30 | 3.76 | 0.2661 | — | 2,245 / 2,398 |
| `m2m100_pivot` | fp16 | 8 | 4 | 8.66 | 5.78 | 0.1731 | — | 1,150 / 1,272 |
| `opus_pivot` | fp32 | 1 | 4 | 15.89 | 3.15 | 0.3178 | 0.282 / 0.614 | 1,230 / 1,250 |
| `opus_pivot` | fp32 | 8 | 4 | 4.70 | 10.63 | 0.0941 | — | 1,374 / 1,436 |
| `opus_pivot` | fp32 | 8 | 1 | 3.13 | 15.95 | 0.0627 | — | 1,252 / 1,676 |
| `opus_pivot` | fp16 | 8 | 4 | 3.60 | 13.89 | 0.0720 | — | 707 / 764 |

- **Recommended common official configuration:** `--dtype fp32 --batch-size 8 --warmup-batches 1 --device cuda` (consistent FP32 across all models/machines, ≤2.85 GB peak allocated VRAM out of 12.0 GB, 2.9–3.4× speedup over BS=1).

## Completed & Verified Permitted Diagnostic Runs (`outputs/translations/`, FP32, BS=8)

All 13 isolated runs passed `verify_translation_run(..., allow_mock=False)` with **0 empty outputs, 0 source-copy flags, 0 truncations, 0 Traditional-only Chinese errors**:

| System | Dataset | Beams | Count | Predictions SHA-256 (prefix) | Intermediate EN SHA-256 (prefix) | Manifest Path |
|---|---|---:|---:|---|---|---|
| `nllb_direct` | `diagnostics_primary_50` | 4 | 50 | `797960ae14e9` | — | `outputs/translations/nllb_direct/diagnostics_primary_50/beam4/run-manifest.json` |
| `nllb_direct` | `diagnostics_primary_50` | 1 | 50 | `0ce57189c7a5` | — | `outputs/translations/nllb_direct/diagnostics_primary_50/beam1/run-manifest.json` |
| `nllb_pivot` | `diagnostics_primary_50` | 4 | 50 | `0ddffca9f60c` | `6d7a57bdd27d` | `outputs/translations/nllb_pivot/diagnostics_primary_50/beam4/run-manifest.json` |
| `nllb_pivot` | `diagnostics_primary_50` | 1 | 50 | `67d0a4002982` | `b82eb79a11f2` | `outputs/translations/nllb_pivot/diagnostics_primary_50/beam1/run-manifest.json` |
| `m2m100_direct` | `diagnostics_primary_50` | 4 | 50 | `56c2b72db700` | — | `outputs/translations/m2m100_direct/diagnostics_primary_50/beam4/run-manifest.json` |
| `m2m100_direct` | `diagnostics_primary_50` | 1 | 50 | `a197a23359ca` | — | `outputs/translations/m2m100_direct/diagnostics_primary_50/beam1/run-manifest.json` |
| `m2m100_pivot` | `diagnostics_primary_50` | 4 | 50 | `22d7eee27ee7` | `308cbaa59a30` | `outputs/translations/m2m100_pivot/diagnostics_primary_50/beam4/run-manifest.json` |
| `m2m100_pivot` | `diagnostics_primary_50` | 1 | 50 | `3ac77013a47d` | `6fc280798676` | `outputs/translations/m2m100_pivot/diagnostics_primary_50/beam1/run-manifest.json` |
| `opus_pivot` | `diagnostics_primary_50` | 4 | 50 | `198a27a9ae45` | `64a39514c2bd` | `outputs/translations/opus_pivot/diagnostics_primary_50/beam4/run-manifest.json` |
| `opus_pivot` | `diagnostics_primary_50` | 1 | 50 | `3ca770713150` | `75d776ebe3c0` | `outputs/translations/opus_pivot/diagnostics_primary_50/beam1/run-manifest.json` |
| `nllb_direct_tr2zh` | `diagnostics_reverse_10` | 4 | 10 | `7697f10f32f1` | — | `outputs/translations/nllb_direct_tr2zh/diagnostics_reverse_10/beam4/run-manifest.json` |
| `nllb_pivot_tr2zh` | `diagnostics_reverse_10` | 4 | 10 | `2ac44002b2ad` | `3cee9ca37bb2` | `outputs/translations/nllb_pivot_tr2zh/diagnostics_reverse_10/beam4/run-manifest.json` |
| `opus_pivot_tr2zh` | `diagnostics_reverse_10` | 4 | 10 | `0b791e8f3996` | `2c83309b0acd` | `outputs/translations/opus_pivot_tr2zh/diagnostics_reverse_10/beam4/run-manifest.json` |

*(Note: diagnostic references remain unchecked pending Raşit's linguistic review and the external native-speaker spot check; these diagnostic outputs are a separate stratum and are never pooled with FLORES+ devtest.)*

## Deliverables & Status

| Deliverable | Status | Evidence / Notes |
|---|---|---|
| RTX 3060 Python 3.12 CUDA environment + 6 model verifications | **Successfully executed** | `check_env.py --device cuda` exit 0; all 6 HF models loaded & verified in `.hf_cache/` |
| Pipeline fixes (artifact isolation, latency/VRAM telemetry, revision pinning, validation, diagnostics tools) | **Implemented & Tested** | 33/33 passing in `tests/test_translation.py`; full suite `122 passed, 6 skipped` (`nltk`, `anthropic`, `google.genai` outside translation env); `verify_submission.py` exit 0 |
| 8-pipeline GPU smoke tests + 40-config RTX 3060 benchmark | **Successfully executed** | 8/8 smoke runs passed `allow_mock=False`; 40/40 benchmark runs completed with 0 OOM |
| Permitted diagnostic inference (50 primary beam4/beam1 + 10 reverse beam4) | **Successfully executed** | 13/13 isolated runs in `outputs/translations/` verified with `verify_translation_run(..., allow_mock=False)` |
| Official FLORES+ `devtest` (1,012), `test_300` greedy vs. beam=4 ablation, and official reverse runs | **Blocked** | Depends on Almutesim (`Sam-Ali23`) FLORES+ gated data prep & team handoff (`BLOCKED.md` items 4a, 10); must be executed locally outside Antigravity |
| Git commits & Pull Request | **Pending** | All changes intentionally left uncommitted on `feat/omar-translation-pipelines` awaiting Omar's review and explicit authorization |

## Remaining Limitations & Blockers

- **FLORES+ data dependency (`BLOCKED.md` items 4a & 10):** Official `devtest` (1,012) and `test_300` (300) splits are not yet available locally. Raw FLORES+ text is strictly never opened or processed through Antigravity.
- **Reverse FLORES+ scope confirmation:** Confirm with Raouf & team whether reverse (`tr → zh`) official experiments cover `diagnostics_reverse_10` only or also full `devtest` (1,012) before running full reverse devtest.
- **OPUS-MT `sacremoses` warning:** `MarianTokenizer` emits `UserWarning: Recommended: pip install sacremoses.` because `sacremoses` is not pinned in shared `requirements.txt`; inference works cleanly without it, and shared requirements were not modified unilaterally.
