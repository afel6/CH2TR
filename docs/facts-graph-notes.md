# CH2TR Facts-as-a-Graph — Notes

This document explains the CH2TR project knowledge graph stored at `results/facts_graph.json`, generated and validated by `scripts/build_facts_graph.py` (`src/ch2tr/graph/facts_graph.py`).

## 1. What the graph shows

The graph models the verified, repository-backed facts of CH2TR as typed nodes and edges, where **every node and every edge carries provenance** (source file plus line number, item ID, config key, or SHA-256 hash). No fact enters the graph without a checked-in source in the repository.

### Current inventory (`results/facts_graph.json`)

| Entity | Count | Source in repository |
|---|---:|---|
| `language` nodes | 3 | `docs/decisions.md`, `configs/models.yaml`, `experiments/PROTOCOL.md` (`zh`, `tr`, `en` pivot-only) |
| `system` nodes | 8 | `configs/models.yaml`, `experiments/PROTOCOL.md`, `outputs/translations/diagnostics_handoff_inventory.json` (5 `zh -> tr` + 3 `tr -> zh`) |
| `metric` nodes | 5 | `configs/evaluation/metrics.json`, `experiments/PROTOCOL.md` (`sacreBLEU`, `chrF++`, `COMETKiwi`, `COMET-da`, exact-match `METEOR`) |
| `phenomenon` nodes | 13 | `data/diagnostics/zh_tr_diagnostics.jsonl` (10 `zh -> tr` categories) and `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` (3 `tr -> zh` categories) |
| `diagnostic_item` nodes | 60 | 50 primary (`diag_01`–`diag_50`: 10 seed + 40 drafted) and 10 reverse (`rev_01`–`rev_10`: 1 seed + 9 drafted) |
| **Total nodes** | **89** | |

| Edge type | Count | Meaning and provenance |
|---|---:|---|
| `HAS_PHENOMENON` | 60 | `diagnostic_item -> phenomenon` (source file, line number, `item_id`) |
| `TESTED_BY` | 60 | `phenomenon -> diagnostic_item` (inverse traversal; same provenance) |
| `TRANSLATES` | 280 | `system -> diagnostic_item` (5 primary systems × 50 primary items + 3 reverse systems × 10 reverse items). Emitted **only** because committed `run-manifest.json` files prove completed, non-mock runs with matching `input_sha256` and 0 empty outputs. |
| `SCORED_BY` | 46 | `system -> metric`: **24** provisional diagnostics edges (`results/diagnostics_scores_2026-12-10.json`) + **22** provisional NTREX-128 edges (`results/ntrex_scores_2026-12-10.json`), each carrying `score`, `metric`, `beam`, `direction`, `sentence_count`, SHA-256 provenance, and `provisional: true` (plus `sec_per_sentence` and `peak_vram_gb` where measured on NTREX-128). |
| **Total edges** | **446** | |

### Provisional NTREX-128 benchmark scores (`results/ntrex_scores_2026-12-10.json`)

All **22** NTREX-128 `SCORED_BY` edges (`n = 1,997`, 5070 Ti NTREX-128 benchmark, scored 2026-12-10) are generated from `results/ntrex_scores_2026-12-10.json` without double-counting NLLB beam 4, replacing `todo:scored_by_ntrex128` while keeping every edge marked **`provisional: true`** pending the outside native-speaker check (`BLOCKED.md` item 7).

**Headline (provisional):** OPUS-MT pivot is the best system overall (BLEU 10.48, chrF++ 38.88 at beam 4); pivot beats direct for NLLB, M2M100 goes the other way.

| Direction & split | Beam | System | sacreBLEU | chrF++ | Sec / sent | Peak VRAM | Status |
|---|---:|---|---:|---:|---:|---:|---|
| `zh -> tr` (`n = 1,997`, `13a`) | 4 | `opus_pivot` | 10.48 | 38.88 | 0.101 | 1.5 GB | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 4 | `nllb_pivot` | 9.20 | 37.46 | 0.260 | 4.6 GB | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 4 | `m2m100_direct` | 8.28 | 36.28 | 0.152 | 2.9 GB | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 4 | `nllb_direct` | 7.85 | 35.85 | 0.179 | 4.3 GB | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 4 | `m2m100_pivot` | 7.64 | 35.17 | 0.220 | 2.9 GB | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 1 | `nllb_direct` | 6.11 | 33.79 | 0.102 | — | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 1 | `nllb_pivot` | 8.45 | 36.18 | 0.142 | — | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 8 | `nllb_direct` | 7.91 | 35.89 | 0.323 | — | provisional |
| `zh -> tr` (`n = 1,997`, `13a`) | 8 | `nllb_pivot` | 9.13 | 37.39 | 0.367 | — | provisional |
| `tr -> zh` (`n = 1,997`, `zh`) | 4 | `nllb_direct_tr2zh` | 18.82 | 14.43 | 0.112 | — | provisional |
| `tr -> zh` (`n = 1,997`, `zh`) | 4 | `nllb_pivot_tr2zh` | 18.23 | 14.03 | 0.218 | — | provisional |

**Paired bootstrap on chrF++ (95% CI, recorded in `benchmark_notes`, provisional):**
- NLLB `zh -> tr` beam 4 (direct − pivot): **−1.51 [−1.92, −1.11]**, `p < 0.001` (pivot better).
- M2M100 `zh -> tr` beam 4 (direct − pivot): **+1.11 [+0.82, +1.41]**, `p < 0.001` (direct better).
- OPUS pivot vs. NLLB pivot (`zh -> tr` beam 4): OPUS pivot beats NLLB pivot by **1.44**, `p < 0.001`.
- NLLB reverse `tr -> zh` beam 4 (direct − pivot): **+0.21 [−0.06, +0.50]**, `p = 0.14` (no significant difference).
- Beam sweep note: beam 4 gains about 2 chrF++ over greedy; beam 8 adds almost nothing at nearly twice the time.

### Provisional diagnostics scores (`results/diagnostics_scores_2026-12-10.json`)

All **24** diagnostics `SCORED_BY` edges come from the 2026-12-10 diagnostics reproduction on the 5070 Ti machine and are marked **`provisional: true`** until the outside native Chinese–Turkish speaker check completes (`BLOCKED.md` item 7).

| Direction & split | Beam | System | sacreBLEU | chrF++ | Status |
|---|---:|---|---:|---:|---|
| `zh -> tr` (50 sentences, `13a`) | 4 | `opus_pivot` | 21.42 | 48.26 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 4 | `m2m100_direct` | 18.52 | 46.46 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 4 | `nllb_pivot` | 17.49 | 45.88 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 4 | `m2m100_pivot` | 16.12 | 43.55 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 4 | `nllb_direct` | 12.29 | 43.00 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 1 | `opus_pivot` | 18.72 | 44.45 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 1 | `nllb_pivot` | 16.99 | 45.29 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 1 | `m2m100_pivot` | 15.05 | 41.28 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 1 | `m2m100_direct` | 14.03 | 42.80 | provisional |
| `zh -> tr` (50 sentences, `13a`) | 1 | `nllb_direct` | 10.90 | 38.86 | provisional |
| `tr -> zh` (10 sentences, `zh`) | 4 | `opus_pivot_tr2zh` | 41.97 | 31.55 | provisional |
| `tr -> zh` (10 sentences, `zh`) | 4 | `nllb_pivot_tr2zh` | 35.36 | 26.25 | provisional |

### Data-governance guard (K1 / FLORES+)

The builder and validator enforce the project's K1 rule (`BLOCKED.md` item 1, `docs/decisions.md`):
- The builder never reads `data/raw/` or any `outputs/**/*.jsonl` file.
- The validator rejects any provenance entry pointing to `data/raw/` or `outputs/**/*.jsonl`.
- Diagnostic item nodes store NFC-normalised SHA-256 hashes and metadata rather than duplicating raw corpora, and no FLORES+ text appears anywhere in the graph.

## 2. What the graph does NOT prove

Being explicit about absence and provisionality is the point of an honest facts graph:

1. **All 46 `SCORED_BY` edges are provisional.** Both the diagnostics stratum (40/50 primary and 9/10 reverse references `unchecked`) and NTREX-128 scores remain flagged `provisional: true` pending the outside native Chinese–Turkish review (`BLOCKED.md` item 7).
2. **NTREX-128 is English-original.** Because NTREX-128's source file is `newstest2019-src.eng.txt` (`docs/decisions.md`), an English-pivot advantage on NTREX-128 may partly reflect the shared English original and must be read alongside the Chinese-original diagnostic stratum.
3. **No FLORES+ devtest scores yet.** Official FLORES+ devtest (1,012 sentences) remains open as `todo:scored_by_flores_devtest` (`BLOCKED.md` items 4a, 4b, 9, 10).
4. **No neural metrics yet.** COMETKiwi (`BLOCKED.md` item 4b), COMET-da, and exact-match METEOR are not yet scored.
5. **No per-item quality outcomes yet.** Every `TRANSLATES` edge still carries `quality_outcome: null` (`todo:translates_quality_outcomes`) until MQM error annotations and judge-council verdicts land.

## 3. How to extend the graph when FLORES+ and MQM/judge numbers land

1. **Commit the scored CSV and register its SHA-256 in `results/handoff_manifest.json`** (`results/metrics_summary.csv`, `results/bootstrap_ci.json`). `build_facts_graph.py` automatically verifies every CSV listed in `results/handoff_manifest.json` and emits `SCORED_BY` edges for populated `bleu`, `chrf_pp`, `cometkiwi`, `comet_da`, and `meteor` columns.
2. **Rebuild and validate the graph:**
   ```powershell
   .venv\Scripts\python scripts\build_facts_graph.py
   .venv\Scripts\python -m pytest tests\test_facts_graph.py
   ```
3. **When MQM / judge outcomes land (`results/kappa_report.json`, `analysis/mqm_error_table.md`):** attach per-item `quality_outcome` values only for item IDs present in the hash-verified output files, keeping `null` for any unscored item.
