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
| `SCORED_BY` | 24 | `system -> metric` (10 beam-4 `zh -> tr` + 10 beam-1 `zh -> tr` + 4 beam-4 `tr -> zh`). Generated from `results/diagnostics_scores_2026-12-10.json` (diagnostics reproduction, 2026-12-10, 5070 Ti machine), each carrying `score`, `metric`, `beam`, `direction`, `sentence_count`, SHA-256 provenance, and `provisional: true`. |
| **Total edges** | **424** | |

### Provisional diagnostics scores in the graph (`results/diagnostics_scores_2026-12-10.json`)

All 24 `SCORED_BY` edges come from the 2026-12-10 diagnostics reproduction on the 5070 Ti machine and are marked **`provisional: true`** until the outside native Chinese–Turkish speaker check completes (`BLOCKED.md` item 7). They replace the earlier `todo:scored_by_diagnostics_stratum` placeholder while keeping the provisional status explicit on every edge.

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

1. **Diagnostics scores are provisional, not final.** Forty of the 50 primary diagnostic items and nine of the 10 reverse items are labelled `drafted-by-agent-pattern, unchecked` pending the outside native Chinese–Turkish review (`BLOCKED.md` item 7). Every diagnostics `SCORED_BY` edge is therefore flagged `provisional: true`, and the diagnostic stratum is never pooled with headline benchmark numbers.
2. **No headline benchmark scores yet.** NTREX-128 (`todo:scored_by_ntrex128`) and FLORES+ devtest (`todo:scored_by_flores_devtest`) scores are not yet in the repository; those TODOs remain open.
3. **No neural metrics or reverse direct scores yet.** COMETKiwi (`BLOCKED.md` item 4b), COMET-da, exact-match METEOR, and `nllb_direct_tr2zh` reverse scores are not included because no checked-in source file provides them.
4. **No per-item quality outcomes yet.** A `TRANSLATES` edge proves that a system executed cleanly on a diagnostic item (`execution_status: "completed"`, `empty_outputs_in_run: 0`, manifest SHA-256 recorded). Its `quality_outcome` field remains `null` (`todo:translates_quality_outcomes`) until MQM error annotations and judge-council verdicts land.
5. **English-original confound applies to future benchmark scores.** Both FLORES+ and NTREX-128 are primarily English-original corpora (`docs/decisions.md`), so any future pivot advantage on those benchmarks must be read alongside the Chinese-original diagnostic stratum.

## 3. How to extend the graph when NTREX-128 (and later) numbers land

The 5070 Ti machine is running the NTREX-128 benchmark independently. When those numbers are committed, no manual JSON editing is required:

1. **Commit the scored CSV and register its SHA-256 in `results/handoff_manifest.json`.**
   - Expected paths for NTREX-128: `results/ntrex_metrics_summary.csv` and `results/ntrex_bootstrap_ci.json`, with their SHA-256 digests listed under `"files"` in `results/handoff_manifest.json`.
   - Expected paths for FLORES+ devtest: `results/metrics_summary.csv` and `results/bootstrap_ci.json`, similarly listed in `results/handoff_manifest.json`.
2. **Ensure CSV columns match `scripts/04_eval_metrics.py`.**
   - `build_facts_graph.py` automatically scans every verified `.csv` listed in `results/handoff_manifest.json`, checks its SHA-256 on disk, and emits `system SCORED_BY metric` edges for populated `bleu`, `chrf_pp`, `cometkiwi`, `comet_da`, and `meteor` columns, citing both the CSV row and `results/handoff_manifest.json` SHA-256.
3. **Rebuild and validate the graph:**
   ```powershell
   .venv\Scripts\python scripts\build_facts_graph.py
   .venv\Scripts\python -m pytest tests\test_facts_graph.py
   ```
4. **When MQM / judge outcomes land (`results/kappa_report.json`, `analysis/mqm_error_table.md`):**
   - Extend `_build_translation_edges` in `src/ch2tr/graph/facts_graph.py` to attach per-item `quality_outcome` values only for item IDs present in the hash-verified output files, keeping `null` for any unscored item.
