# CH2TR — Member 3 Translation Pipelines Experimental Report

- **Author:** Omar Alzyod (Student ID `2409015412`, GitHub `Devinci101`)
- **Role:** Member 3 — Translation Pipelines Engineer
- **Course:** COE025 — Natural Language Processing, Istinye University
- **Repository:** `afel6/CH2TR` (feature branch `feat/omar-translation-pipelines`)
- **Report Date:** 2026-12-11
- **Data Governance:** Strictly text-free aggregate report. Contains zero gated FLORES+ source sentences, reference translations, hypotheses, or intermediate English strings.

---

## 1. Research Objective

The CH2TR project evaluates direct Simplified Chinese to Turkish (`zh -> tr`) neural machine translation against two-hop English-pivot translation (`zh -> en -> tr`) across three distinct pretrained encoder-decoder families (NLLB-200, M2M100, and OPUS-MT). The experimental objective for Member 3 is to engineer reproducible, revision-pinned GPU translation pipelines, generate validated official and ablation translations across all required systems and decoding configurations, record accurate GPU latency and memory telemetry, and deliver verified artifacts and preliminary automatic quality summaries to downstream teammates without altering the frozen experimental protocol.

---

## 2. Member 3 Role and Responsibilities

Member 3 owns translation pipeline engineering, GPU inference execution, artifact isolation, manifest and hash integrity, inference benchmarking, and translation handoff preparation (`src/ch2tr/translation/`, `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`, `configs/decoding/`, `outputs/translations/`, `tests/test_translation.py`, and `contributions/OMAR_ALZYOD_2409015412_Devinci101.md`).

Explicit non-responsibilities preserved throughout this report:

- **Dataset preparation & leakage auditing:** Almutesim Alakili (`Sam-Ali23`, PR #5).
- **Official metric tables, COMET/COMETKiwi, exact-match METEOR, and project-wide plots:** Abdullah (`abdu3061`, PR #1, PR #3). Preliminary sacreBLEU and chrF++ tables reported here were executed by Omar using Abdullah's merged `scripts/04_eval_metrics.py` into isolated Member 3 paths (`outputs/translations/metrics_m3_*.csv`) without overwriting `results/metrics_summary.csv`.
- **LLM-as-a-Judge council engineering and Kappa computation:** Mohamed Kamaleldin (`mokamaleldin`, PR #10) and Raouf (`afel6`, PR #6).
- **MQM linguistic error tagging, diagnostic reference review, and final slide deck:** Rasit (`Rxd3`) and external native-speaker review.
- **Project lead, QA, NTREX-128 benchmark, facts graph, blind human-label export, and API authorization:** Raouf (`afel6`, PR #6–#9).

---

## 3. Translation Architectures and Pipelines

All five primary forward pipelines (`zh -> tr`) and three reverse diagnostic pipelines (`tr -> zh`) use **pretrained weights exclusively**. No models were fine-tuned, trained, distilled, or quantized, and no external LLM API was used for translation.

| Canonical System ID | Pipeline | Direction | Architecture Family | Hop-1 Model | Hop-2 Model | Language Codes / Control Token |
|---|---|---|---|---|---|---|
| `nllb_direct` | Direct | `zh2tr` | Multilingual Seq2Seq (600M distilled) | `facebook/nllb-200-distilled-600M` | — | `zho_Hans -> tur_Latn` |
| `nllb_pivot` | English Pivot | `zh2tr` | Multilingual Seq2Seq (600M distilled) | `facebook/nllb-200-distilled-600M` | Same weights | `zho_Hans -> eng_Latn -> tur_Latn` |
| `m2m100_direct` | Direct | `zh2tr` | Many-to-Many Seq2Seq (418M) | `facebook/m2m100_418M` | — | `zh -> tr` |
| `m2m100_pivot` | English Pivot | `zh2tr` | Many-to-Many Seq2Seq (418M) | `facebook/m2m100_418M` | Same weights | `zh -> en -> tr` |
| `opus_pivot` | English Pivot | `zh2tr` | Bilingual MarianMT chain | `Helsinki-NLP/opus-mt-zh-en` | `Helsinki-NLP/opus-mt-tc-big-en-tr` | Dedicated bilingual models (no direct OPUS `zh-tr` exists) |
| `nllb_direct_tr2zh` | Direct (diag) | `tr2zh` | Multilingual Seq2Seq (600M distilled) | `facebook/nllb-200-distilled-600M` | — | `tur_Latn -> zho_Hans` |
| `nllb_pivot_tr2zh` | Pivot (diag) | `tr2zh` | Multilingual Seq2Seq (600M distilled) | `facebook/nllb-200-distilled-600M` | Same weights | `tur_Latn -> eng_Latn -> zho_Hans` |
| `opus_pivot_tr2zh` | Pivot (diag) | `tr2zh` | Bilingual MarianMT chain | `Helsinki-NLP/opus-mt-tc-big-tr-en` | `Helsinki-NLP/opus-mt-en-zh` | Target prefix `>>cmn_Hans<<` (token ID 5) |

**Language-code distinction:** FLORES+ identifies Simplified Chinese as `cmn_Hans`, whereas NLLB-200 requires `zho_Hans` (`cmn_Hans` resolves to `<unk>` = token ID 3 in NLLB). `NLLBTranslator._validate_lang_token` explicitly rejects `cmn_Hans` with exit code 2. M2M100 uses ISO 639-1 codes (`zh`, `en`, `tr`). Reverse OPUS-MT hop 2 (`opus-mt-en-zh`) is multi-target and prefixes every English sentence with `>>cmn_Hans<<`, verified in vocabulary (`token_id=5`, `unk_id=1`) at model load.

**Naming compatibility note:** `configs/models.yaml` keys the reverse OPUS-MT system as `opus_pivot_reverse`, whereas `scripts/03_run_opus_pivot.py` and `tests/test_translation.py` emit `opus_pivot_tr2zh` (consistent with `nllb_direct_tr2zh` and `nllb_pivot_tr2zh`). `opus_pivot_tr2zh` was preserved without unilaterally altering shared configuration files.

---

## 4. Exact Pretrained Model Revisions

Every official, ablation, exploratory, and diagnostic run enforced `--pin-verified-revisions`, verifying both model and tokenizer snapshots against exact 40-character Hugging Face commit SHAs loaded from the local `.hf_cache/`:

| Model Repository | Verified Model Commit SHA | Verified Tokenizer Commit SHA | FP32 Load VRAM (MiB) |
|---|---|---|---|
| `facebook/nllb-200-distilled-600M` | `f8d333a098d19b4fd9a8b18f94170487ad3f821d` | `f8d333a098d19b4fd9a8b18f94170487ad3f821d` | 2,354.34 |
| `facebook/m2m100_418M` | `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636` | `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636` | 1,853.97 |
| `Helsinki-NLP/opus-mt-zh-en` | `cf109095479db38d6df799875e34039d4938aaa6` | `cf109095479db38d6df799875e34039d4938aaa6` | 297.58 |
| `Helsinki-NLP/opus-mt-tc-big-en-tr` | `e539fc16a8a1a0ea5950eb339b595bfcce990e90` | `e539fc16a8a1a0ea5950eb339b595bfcce990e90` | 903.86 |
| `Helsinki-NLP/opus-mt-tc-big-tr-en` | `2261c8fc7b1af59caee87f8ff0ecf3fbccfe8391` | `2261c8fc7b1af59caee87f8ff0ecf3fbccfe8391` | 903.86 |
| `Helsinki-NLP/opus-mt-en-zh` | `408d9bc410a388e1d9aef112a2daba955b945255` | `408d9bc410a388e1d9aef112a2daba955b945255` | 297.58 |

---

## 5. Dataset Verification and Evaluation Splits

Almutesim's private FLORES+ handoff archive (`CH2TR_Omar_PRIVATE_Handoff.zip`) was received and verified locally outside Antigravity against the frozen split metadata committed in PR #5 (`data/splits/split_manifest.json`, `data/splits/*.ids.jsonl`, `data/leakage_audit.json`):

| Dataset Identifier | Local Path | Records | Composition & Scoring Scope | Verified File SHA-256 |
|---|---|---:|---|---|
| `devtest_1012` | `data/raw/devtest_1012.jsonl` (gitignored) | 1,012 | Official FLORES+ `devtest` (`cmn_Hans` / `tur_Latn` / `eng_Latn`); all 1,012 scored | `166174da2f2d2ad77422bcc6ec8def555e2475e1624c11b285aefe0c467ae41a` |
| `test_300` | `data/raw/test_300.jsonl` (gitignored) | 300 | 250 stratified FLORES+ `devtest` items + 50 team diagnostics (`diag_01..50`); **only the 250 FLORES+ items are scored** | `527c4aba68e22ecea0697c269030549a78514486e121be7cdb66270033674517` |
| `diagnostics_primary_50` | `data/diagnostics/zh_tr_diagnostics.jsonl` | 50 | Team-authored `zh -> tr` linguistic suite (10 phenomena); references unchecked | `4314629e56a71112f8469ace6401bdd18ba73f8ac78da08344aebe8fd46e620c` |
| `diagnostics_reverse_10` | `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | 10 | Team-authored `tr -> zh` reverse suite (3 phenomena); references unchecked | `5954bc309965787020416ace311fc59cc551ea57de0017fe44a65755f9b820a9` |

**Leakage audit scope:** `data/leakage_audit.json` (v1.1) certifies `ZERO_OVERLAP_VERIFIED` between FLORES+ `dev` (997), FLORES+ `devtest` (1,012), and the team-authored diagnostic suites. Crucially, the 250 FLORES+ items inside `test_300` are **intentionally stratified-sampled from `devtest_1012` (seed 42)**; `test_300` is an ablation/judging subset of `devtest_1012`, **not** an independent external holdout. All 1,012 `devtest_1012` and 300 `test_300` records matched frozen IDs and NFC-normalized source/reference hashes 100% locally.

---

## 6. Experimental Methodology

- **Workstation:** Windows 10, AMD Ryzen 5 3600 (6C/12T), 32 GB DDR4 RAM, NVIDIA GeForce RTX 3060 (12,287.38 MiB dedicated VRAM, Ampere `sm_86`, Driver `595.79`).
- **Software Environment:** Repository-local `.venv` with Python `3.12.10`, PyTorch `2.14.1+cu130` (CUDA `13.0`), Transformers `4.57.6`, `sacrebleu==2.6.0`, `huggingface-hub==0.36.2`, `sentencepiece==0.2.3`.
- **Frozen Inference Configuration:** `--dtype fp32 --batch-size 8 --warmup-batches 1 --device cuda --pin-verified-revisions`, `do_sample=False`, `max_new_tokens=512`, `max_input_length=512`, `model.eval()`, `torch.inference_mode()`.
- **Commit Provenance by Stage:**
  - Original 13 diagnostic runs (2026-12-09): executed on `feat/omar-translation-pipelines` @ `467fa624e56bf8602ddac278088f1ff5c3ebc911` (merged to `main` via PR #2 at `ac489e4`).
  - All 15 mandatory official runs (`devtest_1012` beam=4, `test_300` beam=1 & beam=4) and 5 exploratory beam-8 runs (2026-12-10 / 2026-12-11): executed on `feat/omar-translation-pipelines` @ `0fe599abc4b3f5d7cb2267125ad9559e85d7bf07` (synced with `origin/main` after PRs #1–#5).
- **Evaluation Protocol:** `scripts/04_eval_metrics.py` on Python `3.12.10` with `sacrebleu==2.6.0`: BLEU `tokenize="13a"` for Turkish targets (`zh` for Chinese), `chrF++` with `word_order=2`, and paired percentile bootstrap (`n_resamples=3,000`, `seed=42`) over sentence-level `chrF++`. `--score-diagnostics` was intentionally NOT enabled, excluding all 50 unchecked `diag_*` references from automatic scores.

---

## 7. Decoding Configurations

| Decoding Profile | `num_beams` | `do_sample` | `max_new_tokens` | Protocol Status | Evaluated Datasets |
|---|---:|---|---:|---|---|
| Greedy (`greedy`) | 1 | `false` | 512 | Official ablation | `diagnostics_primary_50`, `test_300` |
| Official Beam (`beam`) | 4 | `false` | 512 | Official headline | `diagnostics_primary_50`, `diagnostics_reverse_10`, `devtest_1012`, `test_300` |
| Exploratory Beam 8 (`beam8_exploratory`) | 8 | `false` | 512 | **Exploratory / supplementary** (excluded from headline) | `test_300` |

---

## 8. Translation Pipeline Implementation

Key engineering hardening implemented in PR #2 (`src/ch2tr/translation/base.py`, `nllb.py`, `opus.py`, `diagnostics_tools.py`, `scripts/02_run_nllb.py`, `03_run_opus_pivot.py`):

1. **Run artifact isolation:** Outputs write to `outputs/translations/<system>/<dataset_id>/beam<k>[_<run_id>]/` with automatic `_<input_sha256[:8]>` / `_rN` disambiguation on repeat invocations and per-system `runs_index.json`, eliminating silent manifest/intermediate overwrites while preserving backward-compatible legacy aliases.
2. **Telemetry accuracy:** Synchronizes CUDA (`torch.cuda.synchronize()`) before/after every timed batch, separates `init_time_sec` and `warmup_sec` from measured inference, records `hop1_total_sec` and `hop2_total_sec` independently for pivots, distinguishes `batch_size=1` individual latency from `batch_size > 1` amortized latency, and records both `peak_allocated_mb` and `peak_reserved_mb`.
3. **Fail-closed safety guards:** Rejects silent GPU-to-CPU fallback, rejects `cmn_Hans` on NLLB, verifies `>>cmn_Hans<<` in OPUS reverse tokenizer, rejects empty predictions or Traditional-only Chinese in `tr2zh` targets, strips source/reference text from prediction rows (FLORES+ compliance), normalizes manifest paths to repo-relative POSIX paths, and validates every run via `verify_translation_run(..., allow_mock=False)`.

---

## 9. Official Devtest Results (`devtest_1012`, n = 1,012, Beam = 4)

Source: `outputs/translations/metrics_m3_devtest_1012.csv` (Python `3.12.10`, `sacrebleu==2.6.0`, `tokenize=13a`, `word_order=2`). METEOR, COMET, COMETKiwi, LLM judge verdicts, and human evaluations are downstream responsibilities and are intentionally omitted here.

| Rank (BLEU) | System | Pipeline | Corpus sacreBLEU (13a) | Corpus chrF++ (wo=2) | Mean Amortized (s/sent) | Throughput (sent/s) | Peak Allocated VRAM (MiB) | Peak Reserved VRAM (MiB) |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `opus_pivot` | Pivot | **14.0365** | **43.2608** | **0.133463** | **7.4927** | **1,463.77** | **1,544.00** |
| 2 | `nllb_pivot` | Pivot | 11.6856 | 40.7777 | 0.411890 | 2.4278 | 4,358.41 | 4,776.00 |
| 3 | `m2m100_direct` | Direct | 10.9523 | 40.0419 | 0.237725 | 4.2065 | 2,554.57 | 2,696.00 |
| 4 | `nllb_direct` | Direct | 10.3551 | 38.8264 | 1.096350* | 0.9121* | 4,212.50 | 24,620.00* |
| 5 | `m2m100_pivot` | Pivot | 10.2246 | 38.9688 | 0.425893 | 2.3480 | 2,489.94 | 2,696.00 |

*\*`nllb_direct` devtest latency and reserved VRAM were confounded by GPU allocator fragmentation / WDDM shared-memory spill prior to restart with `expandable_segments:True` (Section 14).*

**Key Findings:**

- **Finding 1 (Strongest tested system):** `opus_pivot` led both automatic quality metrics (BLEU `14.0365`, chrF++ `43.2608`) and recorded the highest official throughput (`7.4927` sent/s) and lowest VRAM (`1,463.77` MiB allocated). Automatic reference-based metrics do not substitute for downstream COMET, LLM judge, or human adequacy/fluency evaluation.
- **Finding 2 (Model-dependent pivot effect):** English pivoting produced **opposite** effects across the two multilingual families:
  - **NLLB-200-600M:** Pivot outperformed Direct by **+1.3305 BLEU** and **+1.9513 corpus chrF++** (paired sentence chrF++ `+1.8669`, 95% CI `[+1.3180, +2.4195]`, `p < 0.001`).
  - **M2M100-418M:** Direct outperformed Pivot by **+0.7277 BLEU** and **+1.0731 corpus chrF++** (paired sentence chrF++ `+1.0418`, 95% CI `[+0.5945, +1.4786]`, `p < 0.001`).
  - Possible mechanisms — such as stronger English-bridged bitext density in NLLB versus stronger direct non-English mined pairs in M2M100, or hop-1 to hop-2 error compounding in M2M100 — remain plausible hypotheses rather than directly proven causes in these experiments.

![Official FLORES+ BLEU](../figures/member3/01_official_flores_bleu.png)

---

## 10. Official Decoding Ablation Results (`test_300`, Beam 1 vs. Beam 4)

Automatic quality scores below cover **only the 250 FLORES+ devtest items** inside `test_300` (50 unchecked `diag_*` items excluded). Inference latency and VRAM cover all **300** `test_300` inputs. Source: `outputs/translations/metrics_m3_test_300_ablation.csv`.

| System | Beam 1 BLEU | Beam 4 BLEU | Delta BLEU (b4−b1) | Beam 1 chrF++ | Beam 4 chrF++ | Delta chrF++ (b4−b1) | Beam 1 Lat (s/s) | Beam 4 Lat (s/s) | Delta Lat (b4−b1) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `nllb_direct` | 8.5451 | 10.4756 | +1.9305 | 36.5873 | 38.4423 | +1.8550 | 0.196690 | 0.199349 | +0.002659 |
| `nllb_pivot` | 11.0716 | 11.5107 | +0.4391 | 38.3575 | 40.3613 | +2.0038 | 0.330483 | 0.460886 | +0.130403 |
| `m2m100_direct` | 10.9472 | 11.4175 | +0.4703 | 39.2689 | 40.0018 | +0.7329 | 0.150739 | 0.222784 | +0.072045 |
| `m2m100_pivot` | 10.3152 | 10.9522 | +0.6370 | 38.4906 | 39.3441 | +0.8535 | 0.239292 | 0.418652 | +0.179360 |
| `opus_pivot` | 13.8911 | 14.0120 | +0.1209 | 42.3575 | 42.9267 | +0.5692 | 0.082157 | 0.131527 | +0.049370 |

**Finding 3 (Consistent beam-4 improvement):** All five systems improved in both corpus BLEU and corpus chrF++ when moving from greedy decoding (`beam=1`) to `beam=4`. On paired sentence chrF++ (`n=250`), improvements were statistically significant for `nllb_pivot` (`p < 0.001`), `m2m100_pivot` (`p = 0.0013`), and `nllb_direct` (`p = 0.0040`), borderline for `m2m100_direct` (`p = 0.0513`, CI `[-0.0064, +1.3047]`), and non-significant for `opus_pivot` (`p = 0.2200`).

**Finding 6 (OPUS-MT greedy deployment trade-off):** `opus_pivot` at greedy decoding (`beam=1`, `0.082157` s/sent, `12.1718` sent/s, `1,272.01` MiB allocated) achieved BLEU `13.8911` and chrF++ `42.3575`, outperforming **all four non-OPUS systems even at `beam=4`** on the same 250 FLORES+ items (all four paired sentence chrF++ differences statistically significant at `p <= 0.0007`, surviving Holm-Bonferroni across all 45 ablation pairs). This represents a strong empirical latency-quality operating point for this dataset, not a universal recommendation for all domains or metrics.

---

## 11. Exploratory Beam-8 Results (`test_300`, Supplementary)

**Classification:** Exploratory / supplementary only, isolated under `outputs/translations/<sys>/test_300/beam8_exploratory/`, excluded from the frozen official headline benchmark. Source: `outputs/translations/metrics_m3_test_300_beam8_exploratory.csv` (`n=250` FLORES+ items scored; latency/VRAM measured on all 300 inputs).

| System | Beam 8 BLEU | Delta BLEU (b8−b4) | Beam 8 chrF++ | Delta chrF++ (b8−b4) | Beam 8 Lat (s/s) | Lat Ratio (b8/b4) | Beam 8 Peak Alloc (MiB) | Max-Token Flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `nllb_direct` | 9.3504 | **−1.1252** | 37.6809 | **−0.7614** | 0.581565 | 2.92× | 6,065.62 | 24 |
| `nllb_pivot` | 11.6680 | +0.1573 | 40.6384 | +0.2771 | 0.454296 | 0.99× | 3,629.47 | 0 |
| `m2m100_direct` | 11.4084 | −0.0091 | 39.9713 | −0.0305 | 0.304546 | 1.37× | 3,162.27 | 0 |
| `m2m100_pivot` | 11.2063 | +0.2541 | 39.2884 | −0.0557 | 0.580882 | 1.39× | 3,349.25 | 0 |
| `opus_pivot` | 14.1975 | +0.1855 | 43.0254 | +0.0987 | 0.200701 | 1.53× | 1,717.73 | 0 |

**Finding 4 (Diminishing and mixed returns at beam 8):** Increasing beam width from 4 to 8 did not degrade all systems uniformly: `nllb_pivot` (+0.16 BLEU / +0.28 chrF++) and `opus_pivot` (+0.19 BLEU / +0.10 chrF++) gained slightly at 1.53× higher OPUS latency, `m2m100_direct` was essentially flat (−0.01 / −0.03), `m2m100_pivot` gained slight BLEU (+0.25) while losing slight chrF++ (−0.06), and `nllb_direct` degraded noticeably.

**Finding 5 (NLLB Direct beam-8 corpus degradation vs. sentence-level bootstrap):** Compared with `beam=4` on `test_300`, `nllb_direct` at `beam=8` dropped −1.1252 corpus BLEU and −0.7614 corpus chrF++, slowed 2.92× (`0.199` -> `0.582` s/sent), nearly doubled peak allocated VRAM (`3,056` -> `6,066` MiB), and increased historical manifest `output_max_token_hits` from `0` to `24` (corresponding in Step 11 retokenized analysis to **3** distinct long low-lexical-diversity outputs of 511 tokens across 3 batches of 8). Notably, on the paired **sentence-level** chrF++ bootstrap (`bootstrap_m3_test_300_cross_beam_exploratory.json`, Section 12.4), `nllb_direct` `beam=8 − beam=4` is `+0.1147` (95% CI `[−0.5626, +0.7393]`, `p = 0.7253`) — statistically inconclusive and opposite in sign to the corpus-level delta (`−0.7614`). These two observations cleanly coexist because they measure **different estimands**: corpus chrF++ micro-averages character and word n-gram precision/recall over the entire corpus (so 3 runaway ~511-token outputs add ~1,533 low-precision tokens that heavily penalize corpus precision), whereas the paired bootstrap macro-averages unweighted sentence-level chrF++ where each of the 250 sentences carries identical `1/250` (`0.4%`) weight. While the 3 long outputs are consistent with the corpus-level drop, aggregate counts alone do not prove definitive causality.

---

## 12. Statistical Comparisons (Paired Bootstrap)

**Implementation audit (`src/ch2tr/evaluation/metrics.py:paired_bootstrap_ci`):**

- **Metric resampled:** Mean paired difference of **sentence-level** `chrF++` (`word_order=2`), `mean(score_A - score_B)`. Because corpus chrF++ aggregates character/word n-gram statistics globally whereas paired bootstrap averages sentence-level chrF++ scores, the paired bootstrap `mean_diff` differs slightly from corpus chrF++ deltas (e.g., `nllb_pivot - nllb_direct`: `+1.8669` sentence mean vs. `+1.9513` corpus delta). Both are reported transparently.
- **Method:** Paired percentile bootstrap, `n_resamples = 3,000`, `seed = 42`, CI endpoints at indices `int(0.025 * 2999)` and `int(0.975 * 2999)`.
- **P-value & finite-bootstrap resolution:** Two-sided empirical tail `min(1.0, 2 * min(P(boot >= 0), P(boot <= 0)))`. With `n_resamples = 3,000`, the smallest nonzero empirical two-sided p-value is `2 / 3000 = 0.000667` (step size `1 / 3000 = 0.000333` per tail). A reported `p_value = 0.0` indicates `0 / 3,000` resamples crossed zero (`p < 0.000333`, reported conservatively as `p < 0.001`), **not** a mathematically exact zero probability.
- **Estimand discipline:** Paired bootstrap confidence intervals apply **strictly to unweighted mean sentence-level chrF++ differences** — never to corpus-level BLEU or corpus-level chrF++.
- **Multiple comparisons:** Frozen protocol evaluates prespecified pairwise contrasts; Holm-Bonferroni (`holm`) and Bonferroni (`bonf`) adjusted p-values are reported separately for clearly defined families without redefining the frozen protocol or mixing primary and exploratory families.

### 12.1 Official `devtest_1012` Pairwise Comparisons (`n = 1,012`, Beam = 4)

| Comparison (A − B) | Mean Diff (Sent chrF++) | 95% CI | Raw p-value | Holm (m=10) | Bonf (m=10) | Interpretation |
|---|---:|---|---:|---:|---:|---|
| `nllb_pivot - nllb_direct` *(prespecified)* | +1.8669 | [+1.3180, +2.4195] | <0.001 (0.0000) | <0.001 | <0.001 | Pivot significantly better |
| `m2m100_direct - m2m100_pivot` *(prespecified)* | +1.0418 | [+0.5945, +1.4786] | <0.001 (0.0000) | <0.001 | <0.001 | Direct significantly better |
| `opus_pivot - nllb_pivot` *(prespecified)* | +2.5650 | [+1.9461, +3.1854] | <0.001 (0.0000) | <0.001 | <0.001 | OPUS significantly better |
| `opus_pivot - m2m100_direct` *(prespecified)* | +3.3814 | [+2.7876, +3.9876] | <0.001 (0.0000) | <0.001 | <0.001 | OPUS significantly better |
| `opus_pivot - m2m100_pivot` *(prespecified)* | +4.4232 | [+3.8316, +5.0238] | <0.001 (0.0000) | <0.001 | <0.001 | OPUS significantly better |
| `opus_pivot - nllb_direct` *(prespecified)* | +4.4318 | [+3.7785, +5.0869] | <0.001 (0.0000) | <0.001 | <0.001 | OPUS significantly better |
| `nllb_pivot - m2m100_direct` | +0.8164 | [+0.2195, +1.4010] | 0.009333 | 0.018666 | 0.093330 | Survives Holm-10; not strict Bonf-10 |
| `nllb_pivot - m2m100_pivot` | +1.8582 | [+1.2635, +2.4175] | <0.001 (0.0000) | <0.001 | <0.001 | NLLB Pivot significantly better |
| `m2m100_direct - nllb_direct` | +1.0505 | [+0.5291, +1.5898] | <0.001 (0.0000) | <0.001 | <0.001 | M2M100 Direct significantly better |
| `m2m100_pivot - nllb_direct` | +0.0087 | [−0.5450, +0.5791] | 0.990000 | 0.990000 | 1.000000 | **No statistically significant difference** |

### 12.2 Official `test_300` Same-System Beam 4 vs. Beam 1 (`n = 250` FLORES+)

| Comparison (Beam 4 − Beam 1) | Mean Diff (Sent chrF++) | 95% CI | Raw p-value | Holm (m=5) | Holm (m=45) | Interpretation |
|---|---:|---|---:|---:|---:|---|
| `nllb_pivot` | +1.6424 | [+0.7614, +2.5402] | <0.001 (0.0000) | <0.001 | <0.001 | Significant gain |
| `nllb_direct` | +1.3380 | [+0.4940, +2.2227] | 0.004000 | 0.012000 | 0.080000 | Significant in 5-test family |
| `m2m100_pivot` | +1.0044 | [+0.4132, +1.5894] | 0.001333 | 0.005332 | 0.029326 | Significant gain |
| `m2m100_direct` | +0.6395 | [−0.0064, +1.3047] | 0.051333 | 0.102666 | 0.769995 | Borderline (CI includes 0) |
| `opus_pivot` | +0.4978 | [−0.2860, +1.2511] | 0.220000 | 0.220000 | 1.000000 | Not significant at n=250 |

### 12.3 OPUS-MT Greedy (`beam=1`) vs. All Non-OPUS Systems at `beam=4` (`n = 250` FLORES+)

| Comparison | Mean Diff (Sent chrF++) | 95% CI | Raw p-value | Holm (m=45) |
|---|---:|---|---:|---:|
| `opus_pivot[b=1] - nllb_direct[b=4]` | +4.0100 | [+2.6062, +5.4109] | <0.001 | <0.001 |
| `opus_pivot[b=1] - m2m100_pivot[b=4]` | +3.3491 | [+2.0291, +4.7239] | <0.001 | <0.001 |
| `opus_pivot[b=1] - m2m100_direct[b=4]` | +2.6471 | [+1.3400, +3.9299] | <0.001 | <0.001 |
| `opus_pivot[b=1] - nllb_pivot[b=4]` | +2.2610 | [+0.9733, +3.5408] | 0.000667 | 0.016008 |

### 12.4 Joint Cross-Beam Paired Bootstrap (`test_300`, `n = 250` FLORES+, Exploratory)

Source: `outputs/translations/metrics_m3_test_300_cross_beam_exploratory.csv` and `outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json` (15 configurations × 250 FLORES+ items = 105 pairwise entries; 50 unchecked `diag_*` items excluded; `n_resamples = 3,000`, `seed = 42`). Official `beam=4 − beam=1` results match Section 12.2 identically. Holm-Bonferroni adjustments are reported separately per 5-system family (`Holm-5`) and across all 15 same-system contrasts (`Holm-15`):

#### A. Beam 8 − Beam 4 (Exploratory Same-System Family, m = 5)

| System | Corpus chrF++ Delta (b8−b4) | Mean Sent chrF++ Diff (b8−b4) | 95% Percentile CI | Raw p-value | Holm-5 | Holm-15 | Statistical Result |
|---|---:|---:|---|---:|---:|---:|---|
| `nllb_direct` | −0.7614 | +0.1147 | [−0.5626, +0.7393] | 0.725333 | 1.000000 | 1.000000 | Not significant (CI crosses 0) |
| `nllb_pivot` | +0.2771 | +0.1664 | [−0.2857, +0.6315] | 0.466667 | 1.000000 | 1.000000 | Not significant (CI crosses 0) |
| `m2m100_direct` | −0.0305 | +0.0054 | [−0.3313, +0.3396] | 0.998000 | 1.000000 | 1.000000 | Not significant (CI crosses 0) |
| `m2m100_pivot` | −0.0557 | +0.0735 | [−0.3060, +0.4656] | 0.690000 | 1.000000 | 1.000000 | Not significant (CI crosses 0) |
| `opus_pivot` | +0.0987 | +0.1100 | [−0.3137, +0.6266] | 0.654667 | 1.000000 | 1.000000 | Not significant (CI crosses 0) |

#### B. Beam 8 − Beam 1 (Exploratory Same-System Family, m = 5)

| System | Corpus chrF++ Delta (b8−b1) | Mean Sent chrF++ Diff (b8−b1) | 95% Percentile CI | Raw p-value | Holm-5 | Holm-15 | Statistical Result |
|---|---:|---:|---|---:|---:|---:|---|
| `nllb_direct` | +1.0936 | +1.4527 | [+0.5137, +2.3611] | 0.003333 | 0.009999 | 0.036663 | Significant gain over greedy |
| `nllb_pivot` | +2.2809 | +1.8088 | [+0.9170, +2.7329] | <0.001 (0/3000) | <0.001 | <0.001 | Significant gain over greedy |
| `m2m100_direct` | +0.7024 | +0.6449 | [+0.0231, +1.2808] | 0.044667 | 0.089334 | 0.402003 | Unadjusted p<0.05; does not survive Holm-5 |
| `m2m100_pivot` | +0.7978 | +1.0779 | [+0.4817, +1.6931] | 0.000667 | 0.002668 | 0.008671 | Significant gain over greedy |
| `opus_pivot` | +0.6679 | +0.6078 | [−0.1735, +1.3850] | 0.127333 | 0.127333 | 0.891331 | Not significant (CI crosses 0) |

**Statistical justification for `beam = 4`:** Under both 5-test (`Holm-5`) and 15-test (`Holm-15`) multiplicity control, moving from `beam=1` to `beam=4` yields statistically significant sentence-chrF++ gains for `nllb_pivot` (`p < 0.001`), `m2m100_pivot` (`p = 0.0013`, `Holm-5 = 0.0053`, `Holm-15 = 0.0160`), and `nllb_direct` (`p = 0.0040`, `Holm-5 = 0.0120`, `Holm-15 = 0.0400`). In contrast, **none of the five `beam=8 − beam=4` comparisons is statistically significant even at the unadjusted 5% level** (all five 95% CIs straddle zero, raw `p >= 0.4667`, `Holm-5 = 1.0000`). This does not prove statistical equivalence or that beam 8 has zero effect, but it demonstrates that no statistically significant improvement over `beam=4` was detected at `n = 250` despite beam 8 increasing latency (up to `2.92×` on NLLB Direct) and VRAM (up to `1.98×` on NLLB Direct).

![Beam-8 vs Beam-4 CIs and Estimand Comparison](../figures/member3/13_beam8_vs_beam4_and_estimands.png)

---

## 13. Inference Performance (RTX 3060 12 GB, FP32, Batch Size = 8)

All latency numbers reported in manifests for `batch_size = 8` are **amortized seconds per sentence** (`total_inference_sec / n`), measured with `torch.cuda.synchronize()` around every batch and excluding model loading (`init_time_sec`) and 1 warm-up batch (`warmup_sec`). True single-sentence P50/P95 latency (`batch_size = 1`) was measured separately on the 50 permitted diagnostics in `outputs/translations/rtx3060_benchmark_report.json`.

PyTorch **`peak_allocated_mb`** (active tensors) is distinct from **`peak_reserved_mb`** (caching allocator reservation) and from **`nvidia-smi`** total process VRAM (which adds CUDA context overhead).

| System | `devtest_1012` b4 (s/sent / sps / Alloc / Resv MiB) | `test_300` b1 (s/sent / Alloc MiB) | `test_300` b4 (s/sent / Alloc MiB) | `test_300` b8 Expl. (s/sent / Alloc MiB) |
|---|---|---|---|---|
| `nllb_direct` | 1.096350* / 0.9121* / 4,212.5 / 24,620.0* | 0.196690 / 2,806.5 | 0.199349 / 3,056.1 | 0.581565 / 6,065.6 |
| `nllb_pivot` | 0.411890 / 2.4278 / 4,358.4 / 4,776.0 | 0.330483 / 3,169.8 | 0.460886 / 4,358.4 | 0.454296 / 3,629.5 |
| `m2m100_direct` | 0.237725 / 4.2065 / 2,554.6 / 2,696.0 | 0.150739 / 2,268.6 | 0.222784 / 2,494.2 | 0.304546 / 3,162.3 |
| `m2m100_pivot` | 0.425893 / 2.3480 / 2,489.9 / 2,696.0 | 0.239292 / 1,999.3 | 0.418652 / 2,448.1 | 0.580882 / 3,349.3 |
| `opus_pivot` | 0.133463 / 7.4927 / 1,463.8 / 1,544.0 | 0.082157 / 1,272.0 | 0.131527 / 1,463.8 | 0.200701 / 1,717.7 |

On `devtest_1012` (`n = 1,012`), pivot hop timings were balanced for `nllb_pivot` (hop 1: `202.44 s`, hop 2: `214.39 s`) and `m2m100_pivot` (hop 1: `210.45 s`, hop 2: `220.55 s`), and faster on hop 1 than hop 2 for `opus_pivot` (`opus-mt-zh-en` smaller than `opus-mt-tc-big-en-tr`).

---

## 14. GPU Memory Incident and Recovery

During the initial `nllb_direct` `devtest_1012` (`beam=4`) run, GPU memory consumption escalated far beyond the model's active working set:

- **Observed system telemetry:** ~11,815 MiB / 12,288 MiB dedicated VRAM, ~13 GB WDDM shared GPU memory, ~21.8 GB / 31.9 GB system RAM, 99–100% GPU utilization, normal operating temperatures.
- **Manifest telemetry confirmation:** `peak_allocated_mb` was only `4,212.50` MiB, whereas `peak_reserved_mb` reached **`24,620.00` MiB** (a 5.84× reserved-to-allocated ratio, confirming severe CUDA caching allocator reservation spilling into Windows WDDM shared host memory).
- **Completion & interruption:** `nllb_direct` nevertheless completed cleanly and saved all 1,012 validated predictions (`0` empty, `0` source-copy). The subsequent `nllb_pivot` run was manually interrupted via `Ctrl+C` (`KeyboardInterrupt`, **not** a confirmed CUDA OOM exception), after which GPU memory returned to ~297 MiB.
- **Recovery:** Inference resumed in a fresh Python process with `$env:PYTORCH_CUDA_ALLOC_CONF = "expandable_segments:True"`. Resume logic skipped the completed `nllb_direct` run and executed `nllb_pivot` (`peak_allocated_mb = 4,358.41` MiB, `peak_reserved_mb = 4,776.00` MiB — ratio 1.10×; `nvidia-smi` ~3,522–3,528 MiB dedicated, 92–96% utilization, 61 C) followed by all remaining official and exploratory runs without incident.
- **Causal discipline:** Because the clean process restart and `expandable_segments:True` were applied simultaneously (and Windows CUDA allocator behavior under WDDM has platform-specific characteristics), this incident does **not** experimentally isolate `expandable_segments:True` from the process restart, although it is consistent with Raouf's independent NTREX-128 OOM diagnosis (`results/ntrex128/oom_diagnosis.md`, PR #9). Model weights, precision, batch size, beam size, and inputs were unchanged. Reported `peak_reserved_mb` (`24,620` MiB) reflects PyTorch's caching-allocator reservation (including WDDM shared system memory spill), **not** dedicated physical GPU VRAM (12,288 MiB).

### 14.1 Completed Supplementary NLLB Direct Latency Reproduction (`m3_nllb_direct_repro_comparison.json`)

Step 12 (`12_optional_repro_nllb_direct.ps1`) was subsequently executed locally outside Antigravity in an isolated directory (`CH2TR_HANDOFF\Omar\repro_nllb_direct`, genuine GPU inference `is_mock=false`, identical FP32 / `batch_size=8` / `beam=4` / pinned revision with `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`) without modifying or replacing the frozen official benchmark artifact (`original_official_preserved=true`, SHA-256 `0bc52922...`):

| Metric (`nllb_direct`, `devtest_1012`, Beam = 4) | Frozen Official Run | Supplementary Reproduction | Ratio / Status |
|---|---:|---:|---|
| Exact-match hypotheses (`id` order + stripped text) | 1,012 | **1,012 / 1,012 (100.00%)** | Bit-for-bit identical (`b6ae5dcd...`) |
| Total inference time (sec) | 1,109.505814 | **183.125691** | **6.0587× speedup** |
| Amortized latency (sec / sentence) | 1.096350 | **0.180954** | −83.5% latency |
| Throughput (sentences / sec) | 0.9121 | **5.5263** | 6.06× throughput |
| PyTorch peak allocated memory (MiB) | 4,212.50 | **4,210.92** | Active working set unchanged |
| PyTorch reported peak reserved memory (MiB) | 24,620.00 | **4,636.00** | −81.2% allocator reservation (5.31× lower) |
| Manifest `output_max_token_hits` | 8 | **8** | Identical deterministic counter |

This confirms that the original `nllb_direct` hypotheses were unaffected by the memory-pressure incident while demonstrating unconfounded RTX 3060 throughput (`5.53` sent/s). Because a fresh process and `expandable_segments:True` were applied together, the reproduction does not isolate the allocator flag alone as the sole cause; the run remains strictly **supplementary** and does not replace the frozen official manifest.

![NLLB Direct Supplementary Reproduction Comparison](../figures/member3/14_nllb_direct_repro_comparison.png)

---

## 15. Translation Quality-Control Flags and Counter Audit

Across all 33 runs (10,090 final predictions), manifests reported **0 empty outputs, 0 source-copy flags, 0 intermediate English script flags, and 0 input truncations**.

Nonzero `output_max_token_hits` occurred only in NLLB runs: `devtest_1012` `nllb_direct` beam=4 (`8`), `test_300` `nllb_direct` beam=1 (`8`), `test_300` `nllb_pivot` beam=1 (`16`), and `test_300` `nllb_direct` beam=8 (`24`). All M2M100 and OPUS-MT runs reported `0`.

**Code audit (`src/ch2tr/translation/nllb.py:123-134`) and Step 11 empirical verification (`outputs/translations/m3_max_token_flag_analysis.json`):**

```python
for seq in rows:
    if len(seq) >= max_new_tokens and (eos_id is None or seq[-1] != eos_id):
        hits += 1
```

In batched decoding (`batch_size = 8`), `model.generate(..., max_new_tokens=512)` returns a rectangular padded tensor of width equal to the longest sequence in the batch (including decoder prefix tokens). Whenever **even a single sentence** in a batch reaches 512 tokens, all 8 rows in that tensor satisfy `len(seq) >= 512`, and the 7 shorter rows end with `pad_token_id` (`1`) rather than `eos_token_id` (`2`). Consequently, `seq[-1] != eos_id` evaluates `True` for all 7 normally terminated padded siblings as well, incrementing `hits` by up to **8 per affected batch** (and summing across both hops for `nllb_pivot`).

Step 11 (`11_analyze_max_token_flags.ps1`) analyzed all 20 official and exploratory forward runs offline using pinned tokenizers (zero text printed) and confirmed an exact 1-to-1 match between historical manifest flags and `8 × affected batches`:

| Flagged Run | Historical Manifest `output_max_token_hits` | Retokenized Final Outputs `>= 508` tok | Retokenized Interm. EN `>= 508` tok | Affected Batches (BS=8) | Implied Padded Rows (`8 × batches`) | Max Retokenized Length | Long Low-TTR Outputs (`>= 400` tok) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nllb_direct` / `devtest_1012` / b4 | 8 | 1 | — | 1 | 8 | 511 | 1 |
| `nllb_direct` / `test_300` / b1 | 8 | 1 | — | 1 | 8 | 511 | 1 |
| `nllb_pivot` / `test_300` / b1 | 16 | 1 | 1 | 2 (1+1) | 16 | 511 (final) / 509 (en) | 1 (final) + 1 (en) |
| `nllb_direct` / `test_300` / b8 | 24 | 3 | — | 3 | 24 | 511 | 3 |

All 16 other official and exploratory forward runs recorded **0** manifest flags and **0** retokenized outputs `>= 508` tokens (note: `m2m100_direct` `test_300` beam=1 had 1 long low-TTR output stopping at `463` tokens, below the 512 limit, explaining its `0` manifest flag). Historical run manifests were intentionally preserved unmodified. **Methodological caveat:** retokenizing decoded text (`add_special_tokens=False`) closely approximates — but is not guaranteed to be bit-for-bit identical to — the raw token ID sequence emitted during generation (hence max retokenized length `511` vs. `512`). Frozen generation code was not altered post-experiment.

![Maximum-Token Flag Audit](../figures/member3/10_max_token_flags.png)

**Nonfatal runtime warnings documented:**
1. M2M100 greedy (`beam=1`): Transformers warns that `early_stopping` is not applicable to greedy decoding (`num_beams=1`). Ignored safely; generation remains deterministic.
2. OPUS-MT MarianTokenizer: `UserWarning: Recommended: pip install sacremoses.` Optional package was intentionally not installed post-experiment to keep the environment unchanged.

---

## 16. Cross-Dataset Observations (FLORES+ vs. Raouf's NTREX-128)

Raouf (`afel6`, PR #9, `origin/results/nt-rex-128 @ fb6918e`) independently evaluated the same five pinned `zh -> tr` pipelines (`beam=4`, FP32, `batch_size=8`, `sacrebleu==2.6.0`) on **NTREX-128** (`n = 1,997`, RTX 5070 Ti Laptop GPU). Raouf's NTREX-128 results are his own experimental contribution and are kept strictly separate from Omar's FLORES+ results:

| System | FLORES+ BLEU (Omar, n=1,012) | NTREX-128 BLEU (Raouf, n=1,997) | FLORES+ chrF++ (Omar, n=1,012) | NTREX-128 chrF++ (Raouf, n=1,997) |
|---|---:|---:|---:|---:|
| `opus_pivot` | **14.0365** (#1) | **10.4813** (#1) | **43.2608** (#1) | **38.8754** (#1) |
| `nllb_pivot` | 11.6856 (#2) | 9.2026 (#2) | 40.7777 (#2) | 37.4562 (#2) |
| `m2m100_direct` | 10.9523 (#3) | 8.2834 (#3) | 40.0419 (#3) | 36.2811 (#3) |
| `nllb_direct` | 10.3551 (#4) | 7.8505 (#4) | 38.8264 (#5) | 35.8456 (#4) |
| `m2m100_pivot` | 10.2246 (#5) | 7.6406 (#5) | 38.9688 (#4) | 35.1655 (#5) |

**Cross-dataset agreement and caveats:**

- **Exact 5/5 BLEU rank agreement** across both datasets (`opus_pivot > nllb_pivot > m2m100_direct > nllb_direct > m2m100_pivot`).
- **Top-3 chrF++ agreement; bottom-2 swap:** `m2m100_pivot` (38.97) slightly edges `nllb_direct` (38.83) on FLORES+ chrF++ (statistically tied: `p = 0.990`), whereas `nllb_direct` (35.85) leads `m2m100_pivot` (35.17) on NTREX-128 chrF++ (`p < 0.001`).
- **Opposite pivot effects replicate:** NLLB benefits from English pivoting on both datasets; M2M100 Direct beats M2M100 Pivot on both datasets.
- **Provenance & hardware caveats:** Higher absolute FLORES+ scores reflect dataset domain/length/reference differences rather than model differences. NTREX-128 is English-original news (Chinese and Turkish both translated from English), which can structurally favor English-pivot systems (`docs/decisions.md`). Inference latencies measured on RTX 3060 vs. RTX 5070 Ti are not hardware-controlled comparisons.
- **Cross-GPU reproducibility verification:** In PR #9 (`results/ntrex128/diagnostics_repro_vs_omar.json`), Raouf independently re-ran all 13 of Omar's diagnostic configurations on an RTX 5070 Ti (`sm_120`) and achieved **7/7 bit-for-bit identical `intermediate_en_sha256`** against Omar's RTX 3060 (`sm_86`) outputs (while `predictions_sha256` differed solely because each prediction row embeds runtime `latency_sec`).

---

## 17. Experimental Limitations and Optional Future Scope

Explicit limitations of Member 3's completed experiments:

1. No models were fine-tuned; all five systems use pretrained checkpoints.
2. Official headline metrics exclude all 50 unchecked diagnostic references pending native-speaker review.
3. Beam 8 is exploratory and supplementary; cross-beam paired bootstrap CIs (`n=250` FLORES+) show no statistically significant improvement over beam 4 (all five `p >= 0.4667`).
4. The 250 FLORES+ items in `test_300` are sampled from `devtest_1012`, not an independent external test set.
5. Full reverse FLORES+ `devtest` (`tr -> zh`) inference has **not** been run (awaiting protocol confirmation); reverse diagnostic inference (`diagnostics_reverse_10`) has been completed.
6. Automatic metrics reported here cover sacreBLEU and chrF++ only; METEOR, COMET/COMETKiwi, LLM judge verdicts, MQM tags, and blind human evaluation belong to downstream team stages. Note also that a Turkish-only blind naturalness check does not replace source-faithfulness evaluation.
7. Initial `nllb_direct` `devtest_1012` latency (`1.096350` s/sent) is confounded by GPU memory pressure (reported `24,620` MiB allocator reservation); the completed supplementary reproduction (`183.13` s, `5.5263` sent/s, `4,636` MiB reserved, `1,012/1,012` identical hypotheses) is recorded separately without altering frozen official artifacts.
8. Historical manifest `output_max_token_hits` overcounts padded rows in `batch_size=8` tensors (`8, 8, 16, 24` corresponding to `1, 1, 2, 3` retokenized outputs `>= 508` tokens in Step 11); retokenized length approximates raw generated sequence length.

### Optional Experiments Scope Discipline Table

| Optional Experiment | Scientific Benefit | Compute Cost (RTX 3060) | Protocol Impact | Addresses Existing Limitation? | Duplicates Teammate? | Status / Priority |
|---|---|---:|---|---|---|---|
| **Joint cross-beam paired bootstrap (`Script 10`)** | High: valid paired CIs for `beam8 vs beam4` and `beam8 vs beam1` | <15 sec (CPU, 0 inference) | None (exploratory output) | **Yes** — closes cross-beam statistical gap | No | **COMPLETE (Verified)** |
| **Max-token per-sentence audit (`Script 11`)** | Medium: separates true ~512-token outputs from padded-batch overcount | <20 sec (CPU, 0 inference) | None (read-only analysis) | **Yes** — verified `1, 1, 2, 3` long outputs | No | **COMPLETE (Verified)** |
| **NLLB Direct `devtest_1012` b4 latency repro (`Script 12`)** | High: confirms `1,012/1,012` identical hypotheses & `6.06×` speedup (`5.53` sent/s) | 183.1 s (1,012 sents) | None (supplementary dir) | **Yes** — quantifies unconfounded latency & allocator reservation | No | **COMPLETE (Supplementary, Verified)** |
| Full `devtest_1012` Beam 8 (all 5 systems) | Low-Medium: confirms beam-8 on n=1,012 | ~28–35 min | Outside frozen beam=4 protocol | No (already explored on `test_300`) | Partially (Raouf ran NLLB b8 on NTREX) | Do not run without authorization |
| Full Reverse `devtest_1012` (`tr -> zh`) | Medium: reverse FLORES+ comparison | ~20–25 min | Scope unconfirmed by Raouf | Reverse FLORES+ coverage | Partially (Raouf ran NLLB reverse on NTREX) | Blocked on team confirmation |
| FP16 / Quantized / New model families | Exploratory only | High | Violates frozen FP32 protocol | No | No | Out of scope |

---

## 18. Reproducibility Instructions

All commands below assume Windows PowerShell from the repository root using `.venv\Scripts\python.exe`:

```powershell
# 1. Run full offline unit test suite (including FLORES+ Gemini guard & 33 translation tests)
.\.venv\Scripts\python.exe -m pytest -rs -q

# 2. Run submission guardrail verifier
.\.venv\Scripts\python.exe scripts\verify_submission.py

# 3. Regenerate all 14 Member 3 figures (PNG + SVG) deterministically from safe aggregates
.\.venv\Scripts\python.exe -m ch2tr.translation.make_m3_figures

# 4. Run text-free local verification of all 33 isolated runs (execute outside Antigravity)
.\.venv\Scripts\python.exe -m ch2tr.translation.diagnostics_tools verify-runs
```

Manual local scripts for restricted-data scoring, flag analysis, private beam-8 packaging, and optional reproduction live outside Git under `CH2TR_OFFICIAL_RUNS\` (`10_score_cross_beam_ablation.ps1`, `11_analyze_max_token_flags.ps1`, `12_optional_repro_nllb_direct.ps1`, `13_package_exploratory_beam8.ps1`).

---

## 19. Handoff Artifact Inventory Summary

Full machine-readable metadata for all 33 runs is stored in `outputs/translations/member3_complete_inventory.json` (additive to `outputs/translations/official_handoff_inventory.json`).

| Stratum | Classification | Runs | Final Predictions | Separately Stored `intermediate_en` | Validation Status |
|---|---|---:|---:|---:|---|
| `original_diagnostics` (`diag_50` b1/b4 + `rev_10` b4) | Permitted diagnostic | 13 | 530 | 320 | 13/13 verified (`0` errors) |
| `official_devtest` (`devtest_1012` b4) | Official benchmark | 5 | 5,060 | 3,036 | 5/5 verified (`0` errors) |
| `official_ablation` (`test_300` b1 & b4) | Official ablation | 10 | 3,000 | 1,800 | 10/10 verified (`0` errors) |
| `exploratory_beam8` (`test_300` b8) | Exploratory supplementary | 5 | 1,500 | 900 | 5/5 verified (`0` errors) |
| **Primary + Exploratory Subtotal** | — | **33** | **10,090*** | **6,056*** | **33/33 verified (`0` errors)** |
| `repro_nllb_direct` (`devtest_1012` b4) | Supplementary reproduction | 1 | 1,012 | 0 | 1,012/1,012 identical hypotheses (`b6ae5dcd...`) |
| **Cumulative Total (incl. Reproduction)** | — | **34** | **11,102*** | **6,056*** | **34/34 verified (`0` errors)** |

*\*11,102 final predictions (10,090 across the 33 primary/ablation/exploratory runs + 1,012 in the supplementary reproduction) represent repeated system/beam evaluations across strata, not unique sentences; 6,056 represents separately stored intermediate English rows for pivot runs.*

---

## 20. Contribution Boundaries

- **Implemented personally by Omar:** Translation run isolation, CUDA latency/VRAM telemetry, revision pinning, language/script safety guards, `diagnostics_tools.py`, `make_m3_figures.py`, standalone PowerShell orchestration scripts (01–13), 33 unit tests in `tests/test_translation.py`, Member 3 research and presentation documentation.
- **Executed personally by Omar:** RTX 3060 environment & 6-model verification, 8-pipeline GPU smoke tests, 40-config RTX 3060 benchmark, 13 diagnostic runs, 15 official FLORES+ runs, 5 exploratory beam-8 runs, local FLORES+ hash verification, Member 3 preliminary sacreBLEU/chrF++ scoring, and private archive packaging.
- **Reused from teammates (explicitly credited):** `scripts/04_eval_metrics.py` and `src/ch2tr/evaluation/metrics.py` (Abdullah `abdu3061`, PR #1 & #3); frozen FLORES+ splits and `ZERO_OVERLAP_VERIFIED` leakage audit (Almutesim `Sam-Ali23`, PR #5); NTREX-128 comparison aggregates and cross-GPU diagnostic verification (Raouf `afel6`, PR #9).

---

## 21. Remaining Downstream Dependencies

1. **Abdullah (`abdu3061`):** Independently reproduced all 15 official BLEU and chrF++ scores identically from Omar's handoff and generated COMET and METEOR results; official `results/metrics_summary.csv` and final project-wide evaluation tables remain his deliverable.
2. **Mohamed (`mokamaleldin`) & Raouf (`afel6`):** Record `judge_pair` in `configs/judges.yaml`, complete API data-use/billing authorization and 50 blind human calibration labels, then run `scripts/build_judge_pairs.py` and `scripts/05_run_judges.py` on Omar's official manifests/predictions.
3. **Rasit (`Rxd3`) & external native reviewer:** Native-speaker spot-check of `diagnostics_primary_50` / `diagnostics_reverse_10` references, MQM error tagging, and final slide integration (diagnostics predictions received and verified).
4. **Raouf (`afel6`) & Almutesim (`Sam-Ali23`):** Merge Member 3 PR #11 after review verification; formal gated FLORES+ access-chain confirmation remains subject to Almutesim's confirmation; full reverse FLORES+ `devtest` scope confirmation remains optional/out of current scope.

---

## 22. Teammate Multi-Archive Integration Guide

Because prediction JSONL files are gitignored and FLORES+ content is restricted, Member 3 deliverables were delivered across **four distinct archives** (plus the supplementary NLLB Direct reproduction evidence). **All five deliverables (Official Forward predictions, Original Diagnostics, FINAL Safe Aggregate scores, Exploratory Beam-8 predictions, and NLLB Direct reproduction evidence) have been received and verified by Raouf:**

| Archive | Contents & Scope | Contains Restricted FLORES+ Text? | Delivery & Verification Status |
|---|---|---|---|
| **1. Diagnostics ZIP** (`CH2TR_Omar_M3_Diagnostics_Handoff_2026-12-10.zip`) | 13 diagnostic runs (`530` predictions + `320` intermediate EN) | No (permitted team diagnostics only) | **Received & verified by Raouf** (unblocks 40 diagnostic human-eval rows & Rasit MQM tagging) |
| **2. Official Forward ZIP** (`CH2TR_Omar_M3_Official_Forward_Handoff_2026-12-11.zip`) | 15 mandatory official runs (`devtest_1012` b4 + `test_300` b1/b4; `8,060` preds + `4,836` interm EN) | **Yes** (derived from gated FLORES+; private channel only) | **Received & verified by Raouf**; BLEU/chrF++ independently reproduced identically across all 15 official runs by Abdullah |
| **3. Safe Aggregate FINAL ZIP** (`CH2TR_Omar_M3_Safe_Aggregate_Results_FINAL_2026-12-11.zip`) | All BLEU/chrF++/bootstrap CSV & JSON tables (including joint cross-beam & Step 11 max-token JSON), figures, report, presentation handoff, inventory | **No** (100% text-free safe aggregates) | **Received & verified by Raouf** |
| **4. Exploratory Beam-8 ZIP (Package B)** (`CH2TR_Omar_M3_Exploratory_Beam8_Handoff_2026-12-11.zip`) | 5 exploratory `test_300` beam=8 runs (`1,500` preds + `900` interm EN) + cross-beam aggregate files | **Yes** (derived from `test_300`; private channel only) | **Received & verified by Raouf** (supplementary only — never pool into headline tables) |

### Safe Extraction Order (Preserving Newer `runs_index.json` & Legacy Aliases)

The Diagnostics ZIP was created on `2026-12-10` (before official runs updated `runs_index.json`). To combine archives into one local `CH2TR` clone **without overwriting newer `runs_index.json` or official manifests**:

1. **Extract the Diagnostics ZIP FIRST** (or extract only `outputs/translations/*/*diagnostics*/**` if you already extracted the Official Forward ZIP):
   ```powershell
   # Option A (fresh clone): Diagnostics FIRST, then Official Forward, then optional Beam-8
   Expand-Archive -Path "CH2TR_Omar_M3_Diagnostics_Handoff_2026-12-10.zip" -DestinationPath "." -Force
   Expand-Archive -Path "CH2TR_Omar_M3_Official_Forward_Handoff_2026-12-11.zip" -DestinationPath "." -Force
   # Optional exploratory Beam-8 (touches only test_300/beam8_exploratory/):
   Expand-Archive -Path "CH2TR_Omar_M3_Exploratory_Beam8_Handoff_2026-12-11.zip" -DestinationPath "." -Force
   ```
   ```powershell
   # Option B (Official Forward ZIP already extracted on Raouf's machine — preserves newer runs_index.json!):
   Expand-Archive -Path "CH2TR_Omar_M3_Diagnostics_Handoff_2026-12-10.zip" -DestinationPath ".\_tmp_diag" -Force
   Get-ChildItem ".\_tmp_diag\outputs\translations" -Recurse -File | Where-Object { $_.FullName -match "diagnostics_(primary_50|reverse_10)" } | ForEach-Object {
       $rel = $_.FullName.Substring((Resolve-Path ".\_tmp_diag").Path.Length + 1)
       $dst = Join-Path "." $rel
       New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
       Copy-Item $_.FullName $dst -Force
   }
   Remove-Item ".\_tmp_diag" -Recurse -Force
   ```
2. **Independently verify every extracted prediction file, SHA-256 hash, count, and ID alignment:**
   ```powershell
   .\.venv\Scripts\python.exe -m ch2tr.translation.diagnostics_tools verify-runs
   ```
3. **Locating beam-specific canonical directories:**
   - Official devtest (`n=1,012`): `outputs/translations/<system>/devtest_1012/beam4/predictions.jsonl`
   - Official ablation (`n=300`): `outputs/translations/<system>/test_300/beam1/predictions.jsonl` and `.../beam4/predictions.jsonl`
   - Exploratory beam 8 (`n=300`, supplementary only): `outputs/translations/<system>/test_300/beam8_exploratory/predictions.jsonl`
   - Diagnostics (`n=50` / `n=10`): `outputs/translations/<system>/diagnostics_primary_50/beam{1,4}/` and `.../diagnostics_reverse_10/beam4/`
   - Pivot intermediate English sits alongside each pivot run as `intermediate_en.jsonl`.
4. **Downstream teammate reminders:**
   - **Reference files for scoring (Abdullah / Raouf):** `scripts/04_eval_metrics.py` requires authorized local `data/raw/devtest_1012.jsonl` (`166174da...`) and `data/raw/test_300.jsonl` (`527c4aba...`) from Almutesim's private handoff. Keep `--score-diagnostics` **disabled** until external native-speaker validation of `diag_*`/`rev_*` is recorded (`BLOCKED.md` item 7), and keep `beam8_exploratory` strictly outside official headline tables.
   - **Judge input building (Mohamed / Raouf):** Once Raouf records `judge_pair` in `configs/judges.yaml` and completes API/calibration gates, `scripts/build_judge_pairs.py` consumes Omar's canonical `run-manifest.json` + `predictions.jsonl` paths directly (verifying `system`, `decoding.num_beams`, `predictions_sha256`, and `test_300.ids.jsonl` hashes fail-closed).
   - **MQM linguistic analysis & human eval (Rasit / Raouf):** Extracting the Diagnostics ZIP supplies all 50 primary (`beam1` + `beam4`) and 10 reverse (`beam4`) predictions + 320 `intermediate_en.jsonl` outputs needed for Hop-1 vs. Hop-2 error attribution and the 40 awaiting human-eval diagnostic rows.
