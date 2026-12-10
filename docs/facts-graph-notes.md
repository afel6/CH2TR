# CH2TR Facts-as-a-Graph — Notes

This document explains the CH2TR project knowledge graph stored at `results/facts_graph.json`, generated and validated by `scripts/build_facts_graph.py` (`src/ch2tr/graph/facts_graph.py`).

## 1. What the graph shows

The graph models the verified, repository-backed facts of CH2TR as typed nodes and edges, where **every node and every edge carries provenance** (source file plus line number, item ID, config key, or SHA-256 hash). No fact enters the graph without a source in the repository.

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
| `SCORED_BY` | 0 | `system -> metric`. Intentionally absent until a results manifest exists in `results/handoff_manifest.json`. |
| **Total edges** | **400** | |

### Data-governance guard (K1 / FLORES+)

The builder and validator enforce the project's K1 rule (`BLOCKED.md` item 1, `docs/decisions.md`):
- The builder never reads `data/raw/` or any `outputs/**/*.jsonl` file.
- The validator rejects any provenance entry pointing to `data/raw/` or `outputs/**/*.jsonl`.
- Diagnostic item nodes store NFC-normalised SHA-256 hashes and metadata rather than duplicating raw corpora, and no FLORES+ text appears anywhere in the graph.

## 2. What the graph does NOT prove

Being explicit about absence is the point of an honest facts graph:

1. **No translation quality winner yet.** A `TRANSLATES` edge proves that a system executed cleanly on a diagnostic item (`execution_status: "completed"`, `empty_outputs_in_run: 0`, manifest SHA-256 recorded). Its `quality_outcome` field is `null` because neither MQM error annotations nor judge-council verdicts have been completed yet.
2. **No automatic metric scores yet.** There are **0** `SCORED_BY` edges because `results/handoff_manifest.json` and `results/metrics_summary.csv` do not yet exist in the repository. All missing score links are recorded in the top-level `todos` list rather than invented.
3. **Diagnostic references are unchecked.** Forty of the 50 primary diagnostic items and nine of the 10 reverse items are labelled `drafted-by-agent-pattern, unchecked` pending the outside native Chinese–Turkish review (`BLOCKED.md` item 7). They are a separate diagnostic stratum and are never pooled with headline benchmark numbers.
4. **No FLORES+ devtest coverage yet.** Official FLORES+ devtest (1,012 sentences) remains gated on `BLOCKED.md` items 4a and 10.
5. **English-original confound applies to future benchmark scores.** Both FLORES+ and NTREX-128 are primarily English-original corpora (`docs/decisions.md`), so any future pivot advantage on those benchmarks must be read alongside the Chinese-original diagnostic stratum.

## 3. How to extend the graph when NTREX-128 (and later) numbers land

The 5070 Ti machine is running the NTREX-128 benchmark independently. When those numbers are committed, no manual JSON editing is required:

1. **Commit the scored CSV and register its SHA-256 in `results/handoff_manifest.json`.**
   - Expected paths for NTREX-128: `results/ntrex_metrics_summary.csv` and `results/ntrex_bootstrap_ci.json`, with their SHA-256 digests listed under `"files"` in `results/handoff_manifest.json`.
   - Expected paths for FLORES+ devtest / diagnostics stratum: `results/metrics_summary.csv` and `results/bootstrap_ci.json`, similarly listed in `results/handoff_manifest.json`.
2. **Ensure CSV columns match `scripts/04_eval_metrics.py`.**
   - `build_facts_graph.py` automatically scans every verified `.csv` listed in `results/handoff_manifest.json`, checks its SHA-256 on disk, and emits `system SCORED_BY metric` edges for populated `bleu`, `chrf_pp`, `cometkiwi`, `comet_da`, and `meteor` columns, citing both the CSV row and `results/handoff_manifest.json` SHA-256.
3. **Rebuild and validate the graph:**
   ```powershell
   .venv\Scripts\python scripts\build_facts_graph.py
   .venv\Scripts\python -m pytest tests\test_facts_graph.py
   ```
4. **When MQM / judge outcomes land (`results/kappa_report.json`, `analysis/mqm_error_table.md`):**
   - Extend `_build_translation_edges` in `src/ch2tr/graph/facts_graph.py` to attach per-item `quality_outcome` values only for item IDs present in the hash-verified output files, keeping `null` for any unscored item.
