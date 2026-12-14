# Contribution Record: Omar Alzyod

- **Role:** Member 3, Translation Pipelines Engineer
- **Student ID:** 2409015412
- **GitHub Login:** `Devinci101`
- **Feature Branch:** `feat/omar-translation-pipelines`
- **Merged Milestone 1 PR:** `#2` (merged into `main` at `ac489e4`, commits `df20167`, `c32060e`, `dfb37d6`, `467fa62`)
- **Merged Milestone 2 PR:** `#11` (merged into `main` at `1a6357d` on 2026-12-12, commits `881469b`, `48e97e8`, `e346326`, `20cf3ae`, `6155118`, `756c459`, `028cd5c`, `34dfafc`, `9362023`, `72fe279`, `c4f027b`)
- **Official & Exploratory Runs Commit Base:** `0fe599abc4b3f5d7cb2267125ad9559e85d7bf07` (`main` after PRs #1–#5)

## Owned Paths

- `src/ch2tr/translation/` (adapters, base runner, diagnostics tools, `make_m3_figures.py`)
- `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`
- `configs/decoding/`
- `outputs/translations/` (manifests, run indexes, inventories, Member 3 preliminary metric tables)
- `figures/member3/` (14 isolated Member 3 aggregate figures, PNG + SVG)
- `docs/MEMBER3_TRANSLATION_RESULTS.md`, presentation handoff and Q&A note (commit `6155118`; removed from the final tree on 14 December 2026)
- `tests/test_translation.py`
- `contributions/Omar_Alzyod_2409015412_Devinci101.md`

## Verified Workstation & GPU Environment

- **OS:** Windows 10 (`Windows-10-10.0.19045-SP0`)
- **CPU / RAM:** AMD Ryzen 5 3600 (6C/12T), 32 GB DDR4 RAM
- **Python:** `3.12.10` (repo-local `.venv` on `D:`; satisfies official scoring Python 3.12 requirement)
- **GPU:** NVIDIA GeForce RTX 3060 (12,287.38 MiB / 12.0 GB dedicated VRAM, Ampere `sm_86`, Driver `595.79`, driver max CUDA `13.2`)
- **PyTorch:** `2.14.1+cu130` (CUDA `13.0`; built archs: `sm_75`, `sm_80`, `sm_86`, `sm_90`, `sm_100`, `sm_120`)
- **Core pins:** `transformers==4.57.6`, `sacrebleu==2.6.0`, `huggingface-hub==0.36.2`, `sentencepiece==0.2.3`, `protobuf==4.25.9`, `numpy==1.26.4`, `matplotlib==3.11.2`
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

## Milestone 1: Core Translation Engineering & Diagnostics (Merged via PR #2)

1. **Experiment artifact isolation (`src/ch2tr/translation/base.py`):** Isolated runs under `outputs/translations/<system>/<dataset_id>/beam<k>/` with automatic `_<input_sha256[:8]>` / `_rN` disambiguation, per-system `runs_index.json`, and backward-compatible legacy aliases.
2. **CUDA latency & VRAM telemetry (`src/ch2tr/translation/base.py`):** Added CUDA synchronization around timed batches, per-hop pivot timing (`hop1_total_sec`, `hop2_total_sec`), separate `init_time_sec` and `warmup_sec`, explicit distinction between `batch_size=1` individual latency and `batch_size > 1` amortized throughput, and peak allocated/reserved VRAM tracking.
3. **Adapter hardening & validation (`nllb.py`, `opus.py`, `base.py`):** Enforced `torch.inference_mode()`, `do_sample=False`, 40-char HF revision pinning (`--pin-verified-revisions`), `cmn_Hans` vs. `zho_Hans` guard, `>>cmn_Hans<<` vocabulary check, Traditional-only Chinese tripwire on `tr2zh`, non-silent truncation counters, CUDA OOM VRAM diagnostics, repo-relative manifest paths, and `verify_translation_run(..., allow_mock=False)`.
4. **Reproducibility tools & tests (`diagnostics_tools.py`, `tests/test_translation.py`):** Extended `tests/test_translation.py` from 7 to 33 offline translation unit/regression tests (26 added), 8-pipeline GPU smoke verification, 40-configuration RTX 3060 benchmark (`rtx3060_benchmark_report.json`), and 13 genuine diagnostic runs (`diagnostics_primary_50` beam=1 & beam=4, `diagnostics_reverse_10` beam=4; 530 final predictions, 320 intermediate English outputs). Independently cross-verified by Raouf on an RTX 5070 Ti in PR #9 (`8/8` pivot runs with bit-for-bit identical `intermediate_en_sha256`, `results/ntrex128/REPORT.md` section 5).
5. **Reverse naming note:** Preserved `opus_pivot_tr2zh` emitted by `scripts/03_run_opus_pivot.py` and `tests/test_translation.py` without unilaterally changing `opus_pivot_reverse` in shared `configs/models.yaml`.

## Milestone 2: Official FLORES+ Benchmark, Decoding Ablations & Final Deliverables (Merged via PR #11, 12 Dec 2026)

### Dataset Verification (Local)
- Received Almutesim's (`Sam-Ali23`) private FLORES+ handoff and verified 100% frozen ID and NFC-normalized source/reference hash alignment locally against PR #5 split manifests (`ZERO_OVERLAP_VERIFIED`, v1.1):
  - `data/raw/devtest_1012.jsonl`: `1,012` items, SHA-256 `166174da2f2d2ad77422bcc6ec8def555e2475e1624c11b285aefe0c467ae41a`
  - `data/raw/test_300.jsonl`: `300` items (`250` stratified FLORES+ `devtest` + `50` diagnostics), SHA-256 `527c4aba68e22ecea0697c269030549a78514486e121be7cdb66270033674517`

### Cumulative Verified Experimental Workload (34 Runs incl. Supplementary Reproduction, 0 Verification Errors)

| Stratum | Classification | Runs | Final Predictions* | Separately Stored `intermediate_en`* |
|---|---|---:|---:|---:|
| `original_diagnostics` (`diag_50` b1/b4 + `rev_10` b4) | Permitted diagnostic | 13 | 530 | 320 |
| `official_devtest` (`devtest_1012` b4) | Official benchmark | 5 | 5,060 | 3,036 |
| `official_ablation` (`test_300` b1 & b4) | Official ablation | 10 | 3,000 | 1,800 |
| `exploratory_beam8` (`test_300` b8) | Exploratory supplementary | 5 | 1,500 | 900 |
| **Primary + Exploratory Subtotal** | | **33** | **10,090** | **6,056** |
| `repro_nllb_direct` (`devtest_1012` b4) | Supplementary reproduction | 1 | 1,012 | 0 |
| **Cumulative Total (incl. Reproduction)** | | **34** | **11,102** | **6,056** |

*\*Repeated system/decoding evaluations across evaluation strata (not 11,102 unique sentences).*

### Official FLORES+ `devtest_1012` Quality & RTX 3060 Performance (`n = 1,012`, Beam = 4, FP32, BS = 8)

Scored locally via the merged `scripts/04_eval_metrics.py` (`sacrebleu==2.6.0`, `tokenize=13a`, `word_order=2`, paired bootstrap `n_resamples=3,000`, `seed=42`) into isolated Member 3 files (`outputs/translations/metrics_m3_devtest_1012.csv`, `bootstrap_m3_devtest_1012.json`):

| System | BLEU (13a) | chrF++ (wo=2) | Amortized (s/sent) | Throughput (sent/s) | Peak Alloc / Resv (MiB) | Max-Token Flags |
|---|---:|---:|---:|---:|---:|---:|
| `opus_pivot` | **14.0365** | **43.2608** | **0.133463** | **7.4927** | 1,463.77 / 1,544.00 | 0 |
| `nllb_pivot` | 11.6856 | 40.7777 | 0.411890 | 2.4278 | 4,358.41 / 4,776.00 | 0 |
| `m2m100_direct` | 10.9523 | 40.0419 | 0.237725 | 4.2065 | 2,554.57 / 2,696.00 | 0 |
| `nllb_direct` | 10.3551 | 38.8264 | 1.096350* | 0.9121* | 4,212.50 / 24,620.00* | 8 |
| `m2m100_pivot` | 10.2246 | 38.9688 | 0.425893 | 2.3480 | 2,489.94 / 2,696.00 | 0 |

*\*Initial `nllb_direct` devtest latency/reserved VRAM confounded by GPU allocator fragmentation / WDDM shared-memory spill prior to restart with `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.*

### `test_300` Decoding Ablation (`n = 250` FLORES+ Scored; 50 Unchecked Diagnostics Excluded)

| System | Beam 1 (BLEU / chrF++) | Beam 4 (BLEU / chrF++) | Beam 8 Expl. (BLEU / chrF++) | Beam 1 / 4 / 8 Lat (s/sent, n=300) |
|---|---|---|---|---|
| `nllb_direct` | 8.5451 / 36.5873 | 10.4756 / 38.4423 | 9.3504 / 37.6809 | 0.197 / 0.199 / 0.582 |
| `nllb_pivot` | 11.0716 / 38.3575 | 11.5107 / 40.3613 | 11.6680 / 40.6384 | 0.330 / 0.461 / 0.454 |
| `m2m100_direct` | 10.9472 / 39.2689 | 11.4175 / 40.0018 | 11.4084 / 39.9713 | 0.151 / 0.223 / 0.305 |
| `m2m100_pivot` | 10.3152 / 38.4906 | 10.9522 / 39.3441 | 11.2063 / 39.2884 | 0.239 / 0.419 / 0.581 |
| `opus_pivot` | 13.8911 / 42.3575 | 14.0120 / 42.9267 | 14.1975 / 43.0254 | 0.082 / 0.132 / 0.201 |

### Key Statistical, Forensic & Documentation Additions
- **Paired bootstrap highlights (`devtest_1012`, `n=1,012`, sentence chrF++):** `nllb_pivot - nllb_direct = +1.8669` `[+1.3180, +2.4195]`, `p < 0.001` (`0/3,000`); `m2m100_direct - m2m100_pivot = +1.0418` `[+0.5945, +1.4786]`, `p < 0.001`; `opus_pivot` beats all 4 other systems by `+2.5650` to `+4.4318` (all `p < 0.001`, surviving Holm-10 & Bonferroni-10); `m2m100_pivot - nllb_direct = +0.0087` (`p = 0.990`, no significant difference).
- **Joint cross-beam paired bootstrap (`test_300`, `n=250` FLORES+, Step 10: `bootstrap_m3_test_300_cross_beam_exploratory.json`, 105 pairs):** `beam=4 − beam=1` gains survive Holm-5 and Holm-15 for `nllb_pivot` (`+1.6424`, `p < 0.001`), `m2m100_pivot` (`+1.0044`, `p = 0.0013`), and `nllb_direct` (`+1.3380`, `p = 0.0040`). In contrast, **all five `beam=8 − beam=4` CIs cross zero** (`p = 0.4667` to `0.9980`, `Holm-5 = 1.0000`), so the beam-8 sweep stays exploratory and selects nothing (beam 4 was fixed before any run, `experiments/PROTOCOL.md` section 4). The analysis keeps unweighted sentence-level chrF++ apart from micro-averaged corpus chrF++.
- **Max-token counter forensic audit (Step 11: `m3_max_token_flag_analysis.json`):** Audited `nllb.py:_count_max_new_token_hits` and verified across all 20 official/exploratory forward runs that historical manifest flags (`8, 8, 16, 24`) correspond 1-to-1 with `8 × affected batches` from only `1, 1, 2 (1 final + 1 en), and 3` retokenized outputs `>= 508` tokens (max retokenized length `511`, all low lexical diversity). Historical manifests were preserved unmodified.
- **Supplementary NLLB Direct latency reproduction (Step 12: `m3_nllb_direct_repro_comparison.json`):** Completed genuine GPU reproduction (`is_mock=false`) in an isolated directory under `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, yielding **1,012/1,012 identical hypotheses (exact match after whitespace strip)** (`b6ae5dcd...`), `183.125691` s vs. `1,109.505814` s (**`6.0587×` speedup**, `5.5263` vs. `0.9121` sent/s), `4,210.92` MiB peak allocated, and `4,636.00` MiB vs. `24,620.00` MiB PyTorch reported peak reserved memory (allocator reservation, not dedicated physical VRAM) while preserving the frozen official artifact untouched (`0bc52922...`). Does not isolate allocator flag alone from the fresh process restart.
- **Reproducible figures & documentation:** Added `src/ch2tr/translation/make_m3_figures.py` generating 14 academic figures (`figures/member3/01..14.{png,svg}`), `outputs/translations/member3_complete_inventory.json`, `docs/MEMBER3_TRANSLATION_RESULTS.md`, and a presentation handoff and Q&A note (commit `6155118`; removed from the final tree on 14 December 2026).
- **Standalone local orchestration scripts (outside Git, `CH2TR_OFFICIAL_RUNS/`):** Scripts `01`–`13` all executed locally (including Step 10 cross-beam bootstrap, Step 11 max-token audit, Step 12 supplementary NLLB Direct reproduction, and Step 13 Package B exploratory beam-8 archive).
- **Private & safe handoff archives (outside Git, `CH2TR_HANDOFF/Omar/`): ALL DELIVERIES CONFIRMED RECEIVED & VERIFIED BY RAOUF:**
  - Official Forward ZIP (`CH2TR_Omar_M3_Official_Forward_Handoff_2026-12-11.zip`, `1,133,138` bytes, 49 files, SHA-256 `25afc1ea441379392c954dfc9376b79d4b9304a9edaa5edb32c319cc276dbc4b`): **received & verified by Raouf**; all 15 official BLEU & chrF++ scores independently reproduced identically by Abdullah (who also generated COMET and METEOR results, committed via PR #18 at `results/comet_meteor/flores_all_systems_comet_meteor.csv`, scored outside the run pipeline, not hash-locked, no CIs).
  - Diagnostics ZIP (`CH2TR_Omar_M3_Diagnostics_Handoff_2026-12-10.zip`, `95,373` bytes, 47 files, SHA-256 `ab3e82f015b0cc3976ba153c9f7933f5442fb137f0489d7a13325564e6000ac5`): **received & verified by Raouf** (unblocks the 40 diagnostic human-eval rows).
  - Safe Aggregate FINAL ZIP (`CH2TR_Omar_M3_Safe_Aggregate_Results_FINAL_2026-12-11.zip`, `3,384,743` bytes, 45 files, SHA-256 `1343d1d122e4c1356511c89564202d5de65e29c8b79c428c6cb27152ce4255de`): **received & verified by Raouf**.
  - Private Exploratory Beam-8 Package B (`CH2TR_Omar_M3_Exploratory_Beam8_Handoff_2026-12-11.zip`, `239,879` bytes, SHA-256 `e21ee0721acb799834d637b952b8cd052c3abdfe904685e111b806fac571a1b9`): **received & verified by Raouf**.
  - NLLB Direct Reproduction Evidence (`m3_nllb_direct_repro_comparison.json`, SHA-256 `bf7546c6...`): **received & verified by Raouf**.

## Clear Attribution Matrix

| Work Item | Attribution Category | Details |
|---|---|---|
| `src/ch2tr/translation/{base,nllb,opus,diagnostics_tools,make_m3_figures}.py`, `scripts/02_run_nllb.py`, `03_run_opus_pivot.py`, `tests/test_translation.py` | **Implemented personally** | Omar Alzyod (`Devinci101`) |
| 40-config RTX 3060 benchmark, 13 diagnostic runs, 15 official FLORES+ runs, 5 exploratory beam-8 runs, preliminary M3 scoring, private archive builds | **Executed personally** | Omar Alzyod on local RTX 3060 |
| `scripts/04_eval_metrics.py`, `src/ch2tr/evaluation/metrics.py` | **Reused from teammate implementation** | `04_eval_metrics.py`: Raouf's scaffold with multi-beam support and validation by Abdullah (`abdu3061`, PR #1 & #3); `metrics.py`: Raouf (`afel6`) |
| Frozen FLORES+ splits (`data/splits/*`), `data/leakage_audit.json`, private FLORES+ handoff | **Completed by other member / Verified jointly** | Prepared by Almutesim (`Sam-Ali23`, PR #5); hashes verified locally by Omar |
| NTREX-128 benchmark (`n=1,997`, RTX 5070 Ti), `human_blind_labels.py`, diagnostic cross-GPU reproduction | **Completed by other member** | Raouf (`afel6`): NTREX-128 and the diagnostics reproduction check (PR #9), human-label export (PR #8); cited explicitly for cross-dataset context only. The facts graph (`facts_graph.json`, PR #7) is not merged and not part of this submission |
| LLM judge council engineering (`pairs.py`, `build_judge_pairs.py`, calibration/provenance gates) | **Completed by other member** | Mohamed (`mokamaleldin`, PR #10) & Raouf (`afel6`, PR #6) |
| MQM linguistic analysis, diagnostic reference review, final team slide assembly | **Assigned to other member** | Raşit (`Rxd3`): deck, provisional MQM review (`analysis/mqm_error_table.md`) and 24-item reference-review queue merged in PR #14 (13 Dec 2026); diagnostic-suite scores are not reported (team decision, 12 Dec 2026) |

## Remaining Limitations & Downstream Dependencies

- **Initial NLLB Direct devtest latency confound:** Documented transparently (reported `24,620` MiB allocator reservation); completed supplementary reproduction (`m3_nllb_direct_repro_comparison.json`) confirmed `1,012/1,012` identical hypotheses and `6.06×` speedup (`5.53` sent/s, `4,636` MiB reported reserved) without overwriting frozen official results.
- **Confirmed private handoffs & independent metric verification:** All five Member 3 handoffs (Official Forward ZIP, Diagnostics ZIP, FINAL Safe Aggregate ZIP, Exploratory Beam-8 ZIP, and NLLB Direct reproduction evidence) are confirmed received and verified by Raouf. Abdullah independently reproduced all 15 official BLEU and chrF++ scores identically and generated COMET and METEOR results now committed via PR #18 at `results/comet_meteor/flores_all_systems_comet_meteor.csv` (scored outside the run pipeline, not hash-locked, no CIs).
- **Gated dataset authorization chain:** Omar personally executed the FLORES+ benchmark on his RTX 3060 using Almutesim's verified dataset handoff; formal gated-access authorization remains subject to Almutesim's confirmation.
- **Diagnostic native-speaker check:** Not done before submission; diagnostic-suite results are not reported (team decision, 12 Dec 2026).
- **Downstream team stages:** Live LLM judge run (Raouf; one NVIDIA NIM judge, run once the human-label lock was committed; all three rounds finished 14 Dec 2026: human-vs-judge κ 0.2749 on 60 FLORES+ devtest pairs in `results/kappa_report.json`, runs in `results/judge_run_status_2026-12-13.md`), slide finalisation (Raşit) and blind human evaluation (Raşit Isaoglu, blind annotator since 12 Dec 2026; labels exported and locked 13 Dec 2026) are downstream team responsibilities. Full reverse FLORES+ `devtest` remains outside current scope.
