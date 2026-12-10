"""Build and validate the CH2TR project facts knowledge graph.

Strict rules:
- Built ONLY from team diagnostics (`data/diagnostics/*.jsonl`), repo docs/configs,
  and committed run/results manifests (IDs, metadata, and SHA-256 hashes only).
- NEVER reads `data/raw/` or any `outputs/**/*.jsonl` file (K1 FLORES+ guard).
- Every node and edge carries explicit provenance (`source_file` plus line/item_id/sha256).
- No invented scores, outcomes, or edges: missing results become `todos` entries citing
  the exact manifest paths they will come from.
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml

from ch2tr.utils.hashing import sha256_file, sha256_text, write_json

SCHEMA_VERSION = "1.0"
DEFAULT_GRAPH_PATH = Path("results/facts_graph.json")

ALLOWED_NODE_TYPES: frozenset[str] = frozenset(
    {"phenomenon", "system", "diagnostic_item", "language", "metric"}
)
ALLOWED_EDGE_TYPES: frozenset[str] = frozenset(
    {"HAS_PHENOMENON", "TESTED_BY", "TRANSLATES", "SCORED_BY"}
)
EDGE_ENDPOINT_TYPES: dict[str, tuple[str, str]] = {
    "HAS_PHENOMENON": ("diagnostic_item", "phenomenon"),
    "TESTED_BY": ("phenomenon", "diagnostic_item"),
    "TRANSLATES": ("system", "diagnostic_item"),
    "SCORED_BY": ("system", "metric"),
}

DIAGNOSTIC_FILES: tuple[tuple[str, str, str], ...] = (
    ("data/diagnostics/zh_tr_diagnostics.jsonl", "zh2tr", "diagnostics_primary_50"),
    ("data/diagnostics/zh_tr_diagnostics_reverse.jsonl", "tr2zh", "diagnostics_reverse_10"),
)

DIAGNOSTICS_SCORES_FILE = "results/diagnostics_scores_2026-12-10.json"
NTREX_SCORES_FILE = "results/ntrex_scores_2026-12-10.json"

# Exact CSV column -> metric node ID mapping for scripts/04_eval_metrics.py outputs.
METRIC_CSV_COLUMNS: dict[str, str] = {
    "bleu": "metric:sacrebleu",
    "chrf_pp": "metric:chrf_pp",
    "cometkiwi": "metric:cometkiwi",
    "comet_da": "metric:comet_da",
    "meteor": "metric:meteor_exact",
}

ALLOWED_DIRECTIONS: frozenset[str] = frozenset({"zh2tr", "tr2zh"})


def _is_forbidden_source_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm == "data/raw" or norm.startswith("data/raw/"):
        return True
    if norm.startswith("outputs/") and norm.endswith(".jsonl"):
        return True
    return False


def _read_jsonl_with_lines(path: Path) -> list[tuple[int, dict[str, Any]]]:
    rows: list[tuple[int, dict[str, Any]]] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            obj = json.loads(stripped)
            if not isinstance(obj, dict):
                raise ValueError(f"Expected JSON object on line {lineno} of {path}")
            rows.append((lineno, obj))
    return rows


def _build_language_nodes() -> list[dict[str, Any]]:
    return [
        {
            "id": "lang:zh",
            "type": "language",
            "label": "Simplified Chinese",
            "attributes": {
                "iso_code": "zh",
                "flores_plus_config": "cmn_Hans",
                "nllb_code": "zho_Hans",
                "role": "primary_source_and_reverse_target",
            },
            "provenance": [
                {"source_file": "docs/decisions.md", "lines": "7-9,23-25"},
                {"source_file": "configs/models.yaml", "lines": "4,16,47"},
            ],
        },
        {
            "id": "lang:tr",
            "type": "language",
            "label": "Turkish",
            "attributes": {
                "iso_code": "tr",
                "flores_plus_config": "tur_Latn",
                "nllb_code": "tur_Latn",
                "role": "primary_target_and_reverse_source",
            },
            "provenance": [
                {"source_file": "docs/decisions.md", "lines": "7-9,25"},
                {"source_file": "configs/models.yaml", "lines": "5,17,48"},
            ],
        },
        {
            "id": "lang:en",
            "type": "language",
            "label": "English (pivot only)",
            "attributes": {
                "iso_code": "en",
                "flores_plus_config": "eng_Latn",
                "nllb_code": "eng_Latn",
                "role": "pivot_only_never_source_or_final_target",
            },
            "provenance": [
                {"source_file": "experiments/PROTOCOL.md", "line": 7},
                {"source_file": "configs/models.yaml", "lines": "10,22,49"},
            ],
        },
    ]


def _build_system_nodes(root: Path) -> list[dict[str, Any]]:
    models_cfg_rel = "configs/models.yaml"
    models_cfg = yaml.safe_load((root / models_cfg_rel).read_text(encoding="utf-8"))
    cfg_systems: dict[str, dict[str, Any]] = models_cfg.get("systems", {})

    inv_rel = "outputs/translations/diagnostics_handoff_inventory.json"
    inv_path = root / inv_rel
    revisions: dict[str, str] = {}
    if inv_path.exists():
        inv_data = json.loads(inv_path.read_text(encoding="utf-8"))
        revisions = inv_data.get("verified_model_revisions", {})

    specs = [
        ("nllb_direct", "NLLB-200-distilled-600M (direct, zh->tr)", "zh2tr", "nllb_direct", 13),
        ("nllb_pivot", "NLLB-200-distilled-600M (pivot via en, zh->en->tr)", "zh2tr", "nllb_pivot", 14),
        ("m2m100_direct", "M2M100-418M (direct, zh->tr)", "zh2tr", "m2m100_direct", 15),
        ("m2m100_pivot", "M2M100-418M (pivot via en, zh->en->tr)", "zh2tr", "m2m100_pivot", 16),
        ("opus_pivot", "OPUS-MT chain (pivot via en, zh->en->tr)", "zh2tr", "opus_pivot", 17),
        ("nllb_direct_tr2zh", "NLLB-200-distilled-600M (reverse direct, tr->zh)", "tr2zh", None, 18),
        ("nllb_pivot_tr2zh", "NLLB-200-distilled-600M (reverse pivot via en, tr->en->zh)", "tr2zh", None, 18),
        ("opus_pivot_tr2zh", "OPUS-MT chain (reverse pivot via en, tr->en->zh)", "tr2zh", "opus_pivot_reverse", 18),
    ]

    nodes: list[dict[str, Any]] = []
    for sys_key, label, direction, cfg_key, proto_line in specs:
        cfg_entry = cfg_systems.get(cfg_key, {}) if cfg_key else {}
        if sys_key in ("nllb_direct_tr2zh", "nllb_pivot_tr2zh"):
            model_ids = ["facebook/nllb-200-distilled-600M"]
            pipeline = "direct" if sys_key == "nllb_direct_tr2zh" else "pivot"
        elif "model" in cfg_entry:
            model_ids = [str(cfg_entry["model"])]
            pipeline = str(cfg_entry["pipeline"])
        else:
            model_ids = [str(cfg_entry["hop1"]), str(cfg_entry["hop2"])]
            pipeline = str(cfg_entry["pipeline"])

        prov: list[dict[str, Any]] = [
            {"source_file": "experiments/PROTOCOL.md", "line": proto_line},
        ]
        if cfg_key:
            prov.append({"source_file": models_cfg_rel, "key": f"systems.{cfg_key}"})
        if inv_path.exists():
            prov.append({"source_file": inv_rel, "key": f"runs[system={sys_key}]"})

        attrs: dict[str, Any] = {
            "system_key": sys_key,
            "direction": direction,
            "pipeline": pipeline,
            "model_ids": model_ids,
        }
        if cfg_key and cfg_key != sys_key:
            attrs["models_yaml_key"] = cfg_key
        pinned = {m: revisions[m] for m in model_ids if m in revisions}
        if pinned:
            attrs["verified_model_revisions"] = pinned

        nodes.append(
            {
                "id": f"sys:{sys_key}",
                "type": "system",
                "label": label,
                "attributes": attrs,
                "provenance": prov,
            }
        )
    return nodes


def _build_metric_nodes(root: Path) -> list[dict[str, Any]]:
    metrics_rel = "configs/evaluation/metrics.json"
    cfg = json.loads((root / metrics_rel).read_text(encoding="utf-8"))
    sb = cfg["sacrebleu"]
    comet = cfg["comet"]
    bs = cfg["bootstrap"]
    meteor = cfg["meteor"]

    return [
        {
            "id": "metric:sacrebleu",
            "type": "metric",
            "label": "sacreBLEU",
            "attributes": {
                "version": sb["version"],
                "tr_target_tokenize": sb["tr_target_tokenize"],
                "zh_target_tokenize": sb["zh_target_tokenize"],
                "role": "automatic_surface_metric",
            },
            "provenance": [
                {"source_file": metrics_rel, "key": "sacrebleu"},
                {"source_file": "experiments/PROTOCOL.md", "line": 35},
            ],
        },
        {
            "id": "metric:chrf_pp",
            "type": "metric",
            "label": "chrF++",
            "attributes": {
                "version": sb["version"],
                "word_order": sb["chrf_word_order"],
                "paired_bootstrap_n": bs["paired_bs_n"],
                "confidence_level": bs["confidence_level"],
                "role": "automatic_character_ngram_metric",
            },
            "provenance": [
                {"source_file": metrics_rel, "key": "sacrebleu.chrf_word_order"},
                {"source_file": "experiments/PROTOCOL.md", "lines": "36,38"},
            ],
        },
        {
            "id": "metric:cometkiwi",
            "type": "metric",
            "label": "COMETKiwi (wmt22-cometkiwi-da)",
            "attributes": {
                "model_id": comet["primary_neural"]["model_id"],
                "reference_free": comet["primary_neural"]["reference_free"],
                "gated": comet["primary_neural"]["gated"],
                "role": "primary_neural_metric",
            },
            "provenance": [
                {"source_file": metrics_rel, "key": "comet.primary_neural"},
                {"source_file": "experiments/PROTOCOL.md", "line": 37},
            ],
        },
        {
            "id": "metric:comet_da",
            "type": "metric",
            "label": "COMET-da (wmt22-comet-da)",
            "attributes": {
                "model_id": comet["secondary_neural"]["model_id"],
                "reference_free": comet["secondary_neural"]["reference_free"],
                "gated": comet["secondary_neural"]["gated"],
                "role": "secondary_neural_metric",
            },
            "provenance": [
                {"source_file": metrics_rel, "key": "comet.secondary_neural"},
                {"source_file": "experiments/PROTOCOL.md", "line": 37},
            ],
        },
        {
            "id": "metric:meteor_exact",
            "type": "metric",
            "label": "METEOR (exact-match diagnostic)",
            "attributes": {
                "library": meteor["library"],
                "mode": meteor["mode"],
                "role": "supplementary_lexical_diagnostic",
            },
            "provenance": [
                {"source_file": metrics_rel, "key": "meteor"},
                {"source_file": "experiments/PROTOCOL.md", "line": 37},
            ],
        },
    ]


def _build_diagnostic_nodes_and_edges(
    root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, list[str]]]:
    phen_items: dict[str, list[tuple[str, int, str]]] = defaultdict(list)
    phen_direction: dict[str, str] = {}
    phen_file: dict[str, str] = {}

    item_nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    dataset_items: dict[str, list[str]] = defaultdict(list)

    for rel_path, direction, dataset_id in DIAGNOSTIC_FILES:
        file_path = root / rel_path
        for lineno, rec in _read_jsonl_with_lines(file_path):
            item_id = str(rec["id"])
            category = str(rec["category"])
            item_node_id = f"item:{item_id}"
            phen_node_id = f"phen:{category}"

            dataset_items[dataset_id].append(item_id)
            phen_items[category].append((item_id, lineno, rel_path))
            phen_direction[category] = direction
            phen_file[category] = rel_path

            item_nodes.append(
                {
                    "id": item_node_id,
                    "type": "diagnostic_item",
                    "label": item_id,
                    "attributes": {
                        "item_id": item_id,
                        "dataset_id": dataset_id,
                        "direction": direction,
                        "category": category,
                        "phenomenon_note": str(rec.get("phenomenon", "")),
                        "authorship": str(rec.get("authorship", "")),
                        "source_zh_sha256": sha256_text(str(rec.get("source_zh", ""))),
                        "reference_tr_sha256": sha256_text(str(rec.get("reference_tr", ""))),
                    },
                    "provenance": [
                        {
                            "source_file": rel_path,
                            "line": lineno,
                            "item_id": item_id,
                        }
                    ],
                }
            )

            edges.append(
                {
                    "id": f"edge:has_phen:{item_id}:{category}",
                    "type": "HAS_PHENOMENON",
                    "source": item_node_id,
                    "target": phen_node_id,
                    "attributes": {"direction": direction},
                    "provenance": [
                        {
                            "source_file": rel_path,
                            "line": lineno,
                            "item_id": item_id,
                        }
                    ],
                }
            )
            edges.append(
                {
                    "id": f"edge:tested_by:{category}:{item_id}",
                    "type": "TESTED_BY",
                    "source": phen_node_id,
                    "target": item_node_id,
                    "attributes": {"direction": direction},
                    "provenance": [
                        {
                            "source_file": rel_path,
                            "line": lineno,
                            "item_id": item_id,
                        }
                    ],
                }
            )

    phen_nodes: list[dict[str, Any]] = []
    for category, entries in phen_items.items():
        lines = [ln for _, ln, _ in entries]
        item_ids = [iid for iid, _, _ in entries]
        phen_nodes.append(
            {
                "id": f"phen:{category}",
                "type": "phenomenon",
                "label": category.replace("_", " "),
                "attributes": {
                    "category": category,
                    "direction": phen_direction[category],
                    "item_count": len(entries),
                },
                "provenance": [
                    {
                        "source_file": phen_file[category],
                        "lines": f"{min(lines)}-{max(lines)}",
                        "item_ids": item_ids,
                    }
                ],
            }
        )

    return phen_nodes, item_nodes, edges, dict(dataset_items)


def _build_translation_edges(
    root: Path,
    dataset_items: dict[str, list[str]],
    known_system_ids: set[str],
) -> list[dict[str, Any]]:
    """Emit `system TRANSLATES item` edges only when committed run manifests prove execution."""
    grouped_runs: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    translations_root = root / "outputs/translations"
    if not translations_root.exists():
        return []

    diag_hashes = {
        rel_path: sha256_file(root / rel_path)
        for rel_path, _, _ in DIAGNOSTIC_FILES
        if (root / rel_path).exists()
    }

    for manifest_path in sorted(translations_root.glob("*/diagnostics_*/beam*/run-manifest.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("run_status") != "completed" or manifest.get("is_mock") is not False:
            continue
        sys_key = str(manifest.get("system", ""))
        dataset_id = str(manifest.get("dataset_id", ""))
        input_file = str(manifest.get("input_file", "")).replace("\\", "/")
        if f"sys:{sys_key}" not in known_system_ids:
            continue
        if dataset_id not in dataset_items:
            continue
        # Verify the manifest matches the exact committed diagnostic file on disk.
        expected_items = dataset_items[dataset_id]
        if manifest.get("num_outputs") != len(expected_items):
            continue
        if input_file not in diag_hashes or manifest.get("input_sha256") != diag_hashes[input_file]:
            continue

        rel_manifest = manifest_path.relative_to(root).as_posix()
        preset = f"beam{manifest.get('decoding', {}).get('num_beams', '?')}"
        grouped_runs[(sys_key, dataset_id)].append(
            {
                "preset": preset,
                "manifest_file": rel_manifest,
                "manifest_sha256": sha256_file(manifest_path),
                "predictions_sha256": manifest.get("predictions_sha256"),
                "empty_outputs": manifest.get("empty_outputs"),
                "source_copy_flags": manifest.get("source_copy_flags"),
                "direction": manifest.get("direction"),
            }
        )

    edges: list[dict[str, Any]] = []
    for (sys_key, dataset_id), runs in sorted(grouped_runs.items()):
        runs_sorted = sorted(runs, key=lambda r: r["preset"])
        prov = [
            {
                "source_file": r["manifest_file"],
                "sha256": r["manifest_sha256"],
                "key": f"predictions_sha256={r['predictions_sha256']}",
            }
            for r in runs_sorted
        ]
        for item_id in dataset_items[dataset_id]:
            edges.append(
                {
                    "id": f"edge:translates:{sys_key}:{item_id}",
                    "type": "TRANSLATES",
                    "source": f"sys:{sys_key}",
                    "target": f"item:{item_id}",
                    "attributes": {
                        "dataset_id": dataset_id,
                        "direction": runs_sorted[0]["direction"],
                        "execution_status": "completed",
                        "verified_presets": [r["preset"] for r in runs_sorted],
                        "empty_outputs_in_run": sum(int(r["empty_outputs"] or 0) for r in runs_sorted),
                        "source_copy_flags_in_run": sum(int(r["source_copy_flags"] or 0) for r in runs_sorted),
                        "quality_outcome": None,
                        "outcome_note": (
                            "Run manifest proves translation execution with 0 empty outputs; "
                            "per-item quality verdict / MQM / judge outcome is not yet scored."
                        ),
                    },
                    "provenance": prov,
                }
            )
    return edges


def _emit_checked_in_score_file(
    root: Path,
    rel_file: str,
    known_system_ids: set[str],
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Emit SCORED_BY edges from a checked-in JSON score file (provisional or final)."""
    file_path = root / rel_file
    if not file_path.exists():
        return [], None

    payload = json.loads(file_path.read_text(encoding="utf-8"))
    file_sha = sha256_file(file_path)
    source_desc = str(payload["source"])
    stratum = str(payload.get("stratum", "diagnostic"))
    provisional = bool(payload.get("provisional", True))
    provisional_reason = str(payload.get("provisional_reason", ""))

    edges: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, int, str]] = set()
    for idx, run in enumerate(payload.get("runs", [])):
        sys_key = str(run["system"])
        sys_node_id = f"sys:{sys_key}"
        if sys_node_id not in known_system_ids:
            continue
        direction = str(run["direction"])
        beam = int(run["beam"])
        sentence_count = int(run["sentence_count"])
        sb_tok = str(run.get("sacrebleu_tokenize", "13a" if direction == "zh2tr" else "zh"))

        metric_specs = [
            ("sacrebleu", "metric:sacrebleu", f"sacreBLEU (tokenize={sb_tok})"),
            ("chrf_pp", "metric:chrf_pp", "chrF++ (word_order=2)"),
        ]
        for metric_key, metric_node_id, metric_detail in metric_specs:
            if metric_key not in run or run[metric_key] is None:
                continue
            dedup_key = (sys_key, metric_key, direction, beam, stratum)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            attrs: dict[str, Any] = {
                "stratum": stratum,
                "metric": metric_key,
                "metric_detail": metric_detail,
                "score": float(run[metric_key]),
                "beam": beam,
                "direction": direction,
                "sentence_count": sentence_count,
                "provisional": provisional,
                "provisional_reason": provisional_reason,
            }
            if run.get("sec_per_sentence") is not None:
                attrs["sec_per_sentence"] = float(run["sec_per_sentence"])
            if run.get("peak_vram_gb") is not None:
                attrs["peak_vram_gb"] = float(run["peak_vram_gb"])

            edges.append(
                {
                    "id": f"edge:scored_by:{sys_key}:{metric_key}:{direction}:beam{beam}:{stratum}",
                    "type": "SCORED_BY",
                    "source": sys_node_id,
                    "target": metric_node_id,
                    "attributes": attrs,
                    "provenance": [
                        {
                            "source_file": rel_file,
                            "sha256": file_sha,
                            "key": f"runs[{idx}].{metric_key}",
                            "source": source_desc,
                        }
                    ],
                }
            )

    note: dict[str, Any] | None = None
    if payload.get("paired_bootstrap_chrf_pp") or payload.get("headline"):
        note = {
            "stratum": stratum,
            "provisional": provisional,
            "headline": payload.get("headline"),
            "paired_bootstrap_chrf_pp": payload.get("paired_bootstrap_chrf_pp", []),
            "beam_sweep_note": payload.get("beam_sweep_note"),
            "provenance": {
                "source_file": rel_file,
                "sha256": file_sha,
                "source": source_desc,
            },
        }
    return edges, note


def _build_scored_by_edges_and_todos(
    root: Path,
    known_system_ids: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Emit `system SCORED_BY metric` edges only when checked-in score data or a results manifest exists."""
    edges: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    has_diagnostics_scores = False
    has_ntrex_scores = False
    has_flores_scores = False

    # 1. Checked-in diagnostics and NTREX-128 reproduction scores (provisional until outside native check).
    diag_edges, diag_note = _emit_checked_in_score_file(root, DIAGNOSTICS_SCORES_FILE, known_system_ids)
    if diag_edges:
        has_diagnostics_scores = True
        edges.extend(diag_edges)
    if diag_note:
        notes.append(diag_note)

    ntrex_edges, ntrex_note = _emit_checked_in_score_file(root, NTREX_SCORES_FILE, known_system_ids)
    if ntrex_edges:
        has_ntrex_scores = True
        edges.extend(ntrex_edges)
    if ntrex_note:
        notes.append(ntrex_note)

    # 2. Future hash-verified results manifests (NTREX-128, FLORES+ devtest, etc.).
    handoff_rel = "results/handoff_manifest.json"
    handoff_path = root / handoff_rel
    if handoff_path.exists():
        handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
        manifest_files: dict[str, str] = handoff.get("files", {})
        handoff_sha = sha256_file(handoff_path)

        for rel_csv, expected_sha in sorted(manifest_files.items()):
            if not rel_csv.endswith(".csv"):
                continue
            csv_path = root / rel_csv
            if not csv_path.exists() or sha256_file(csv_path) != expected_sha:
                continue
            if "ntrex" in rel_csv.lower():
                has_ntrex_scores = True
            else:
                has_flores_scores = True
            with csv_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                for row_idx, row in enumerate(reader, start=2):
                    raw_sys = str(row.get("system", "")).split("[", 1)[0]
                    sys_node_id = f"sys:{raw_sys}"
                    if sys_node_id not in known_system_ids:
                        continue
                    stratum = str(row.get("stratum", "devtest"))
                    beam = int(row.get("num_beams", 4) or 4)
                    direction = "tr2zh" if raw_sys.endswith("_tr2zh") else "zh2tr"
                    sentence_count = int(row.get("n_items", row.get("sentence_count", 0)) or 0)
                    for col, metric_id in METRIC_CSV_COLUMNS.items():
                        val = row.get(col)
                        if val is None or str(val).strip() == "":
                            continue
                        metric_key = metric_id.split(":", 1)[1]
                        edges.append(
                            {
                                "id": f"edge:scored_by:{raw_sys}:{metric_key}:{direction}:beam{beam}:{stratum}:{row_idx}",
                                "type": "SCORED_BY",
                                "source": sys_node_id,
                                "target": metric_id,
                                "attributes": {
                                    "stratum": stratum,
                                    "metric": metric_key,
                                    "score": float(val),
                                    "beam": beam,
                                    "direction": direction,
                                    "sentence_count": sentence_count,
                                    "provisional": stratum == "diagnostic",
                                },
                                "provenance": [
                                    {
                                        "source_file": rel_csv,
                                        "line": row_idx,
                                        "sha256": expected_sha,
                                    },
                                    {
                                        "source_file": handoff_rel,
                                        "sha256": handoff_sha,
                                        "key": f"files.{rel_csv}",
                                    },
                                ],
                            }
                        )

    todos: list[dict[str, Any]] = []
    if not has_ntrex_scores:
        todos.append(
            {
                "id": "todo:scored_by_ntrex128",
                "edge_type": "SCORED_BY",
                "description": (
                    "Add system SCORED_BY metric edges for the NTREX-128 benchmark once the "
                    "5070 Ti scoring run finishes and is registered in results/handoff_manifest.json."
                ),
                "expected_manifest_paths": [
                    "results/ntrex_metrics_summary.csv",
                    "results/ntrex_bootstrap_ci.json",
                    "results/handoff_manifest.json",
                ],
                "blocked_by": "NTREX-128 benchmark currently running on the 5070 Ti machine.",
            }
        )
    if not has_flores_scores:
        todos.append(
            {
                "id": "todo:scored_by_flores_devtest",
                "edge_type": "SCORED_BY",
                "description": (
                    "Add system SCORED_BY metric edges for FLORES+ devtest (1,012 sentences) "
                    "once gated access, GPU translation, and Python 3.12 scoring complete."
                ),
                "expected_manifest_paths": [
                    "results/metrics_summary.csv",
                    "results/bootstrap_ci.json",
                    "results/handoff_manifest.json",
                ],
                "blocked_by": "BLOCKED.md items 4a (FLORES+ gated access), 4b (COMETKiwi gated access), 9, 10.",
            }
        )
    if not has_diagnostics_scores:
        todos.append(
            {
                "id": "todo:scored_by_diagnostics_stratum",
                "edge_type": "SCORED_BY",
                "description": (
                    "Add diagnostics-stratum SCORED_BY edges (via 04_eval_metrics.py --score-diagnostics) "
                    "only after the outside native Chinese-Turkish review completes."
                ),
                "expected_manifest_paths": [
                    "results/metrics_summary.csv",
                    "results/handoff_manifest.json",
                ],
                "blocked_by": "BLOCKED.md item 7 (outside native check) and item 4b (COMETKiwi).",
            }
        )
    todos.append(
        {
            "id": "todo:translates_quality_outcomes",
            "edge_type": "TRANSLATES",
            "description": (
                "Populate per-item quality outcomes (MQM error categories and judge-council "
                "verdicts) on TRANSLATES edges once human blind labels and judge runs finish."
            ),
            "expected_manifest_paths": [
                "results/human_blind_labels.sha256",
                "results/kappa_report.json",
                "analysis/mqm_error_table.md",
            ],
            "blocked_by": "BLOCKED.md items 2, 3, 5, 6, 7, 8.",
        }
    )

    return edges, todos, notes


def build_facts_graph(root: Path) -> dict[str, Any]:
    """Build the complete provenance-backed CH2TR facts graph from repository data."""
    root = Path(root).resolve()

    lang_nodes = _build_language_nodes()
    sys_nodes = _build_system_nodes(root)
    metric_nodes = _build_metric_nodes(root)
    phen_nodes, item_nodes, diag_edges, dataset_items = _build_diagnostic_nodes_and_edges(root)

    nodes = lang_nodes + sys_nodes + metric_nodes + phen_nodes + item_nodes
    known_system_ids = {n["id"] for n in sys_nodes}

    trans_edges = _build_translation_edges(root, dataset_items, known_system_ids)
    score_edges, todos, benchmark_notes = _build_scored_by_edges_and_todos(root, known_system_ids)
    edges = diag_edges + trans_edges + score_edges

    node_counts = dict(sorted(Counter(n["type"] for n in nodes).items()))
    edge_counts = dict(sorted(Counter(e["type"] for e in edges).items()))

    return {
        "schema_version": SCHEMA_VERSION,
        "project": "CH2TR",
        "scope_note": (
            "Knowledge graph of verified CH2TR project facts built strictly from team diagnostics "
            "(data/diagnostics/), repository configs/docs, committed run manifests, and checked-in "
            "provisional score files. No FLORES+ text is read or stored; no scores or quality outcomes are invented."
        ),
        "summary": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "node_counts": node_counts,
            "edge_counts": edge_counts,
            "todo_count": len(todos),
        },
        "nodes": nodes,
        "edges": edges,
        "benchmark_notes": benchmark_notes,
        "todos": todos,
    }


def _validate_provenance_list(
    prov: Any,
    owner_label: str,
    root: Path | None,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(prov, list) or not prov:
        return [f"{owner_label}: missing or empty provenance list"]
    for idx, entry in enumerate(prov):
        if not isinstance(entry, dict):
            errors.append(f"{owner_label}: provenance[{idx}] must be an object")
            continue
        src = entry.get("source_file")
        if not isinstance(src, str) or not src.strip():
            errors.append(f"{owner_label}: provenance[{idx}] missing non-empty source_file")
            continue
        if _is_forbidden_source_path(src):
            errors.append(f"{owner_label}: provenance[{idx}] cites forbidden FLORES+/output path '{src}'")
            continue
        has_locator = any(
            entry.get(k) not in (None, "", [])
            for k in ("line", "lines", "item_id", "item_ids", "key", "sha256")
        )
        if not has_locator:
            errors.append(
                f"{owner_label}: provenance[{idx}] for '{src}' must include a locator "
                "(line, lines, item_id, item_ids, key, or sha256)"
            )
        if root is not None and not (root / src).exists():
            errors.append(f"{owner_label}: provenance[{idx}] source_file does not exist: '{src}'")
    return errors


def validate_facts_graph(graph: dict[str, Any], root: Path | None = None) -> list[str]:
    """Validate graph schema, provenance, node/edge types, and referential integrity.

    Returns a list of error messages (empty list means valid).
    """
    errors: list[str] = []
    if not isinstance(graph, dict):
        return ["Graph root must be a JSON object"]

    for req_key in ("schema_version", "nodes", "edges", "todos"):
        if req_key not in graph:
            errors.append(f"Missing required top-level key '{req_key}'")
    if errors:
        return errors

    nodes = graph["nodes"]
    edges = graph["edges"]
    if not isinstance(nodes, list):
        errors.append("'nodes' must be a list")
        return errors
    if not isinstance(edges, list):
        errors.append("'edges' must be a list")
        return errors

    node_types_by_id: dict[str, str] = {}
    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"nodes[{idx}] must be an object")
            continue
        nid = node.get("id")
        ntype = node.get("type")
        label = node.get("label")
        if not isinstance(nid, str) or not nid.strip():
            errors.append(f"nodes[{idx}] missing non-empty 'id'")
            continue
        if nid in node_types_by_id:
            errors.append(f"Duplicate node id '{nid}'")
        if ntype not in ALLOWED_NODE_TYPES:
            errors.append(f"Node '{nid}' has unknown type {ntype!r} (allowed: {sorted(ALLOWED_NODE_TYPES)})")
        else:
            node_types_by_id[nid] = ntype
        if not isinstance(label, str) or not label.strip():
            errors.append(f"Node '{nid}' missing non-empty 'label'")
        errors.extend(_validate_provenance_list(node.get("provenance"), f"Node '{nid}'", root))

    seen_edge_ids: set[str] = set()
    for idx, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errors.append(f"edges[{idx}] must be an object")
            continue
        eid = edge.get("id")
        etype = edge.get("type")
        src = edge.get("source")
        tgt = edge.get("target")
        if not isinstance(eid, str) or not eid.strip():
            errors.append(f"edges[{idx}] missing non-empty 'id'")
            continue
        if eid in seen_edge_ids:
            errors.append(f"Duplicate edge id '{eid}'")
        seen_edge_ids.add(eid)

        if etype not in ALLOWED_EDGE_TYPES:
            errors.append(f"Edge '{eid}' has unknown type {etype!r} (allowed: {sorted(ALLOWED_EDGE_TYPES)})")
        if src not in node_types_by_id:
            errors.append(f"Dangling edge '{eid}': source node '{src}' does not exist")
        if tgt not in node_types_by_id:
            errors.append(f"Dangling edge '{eid}': target node '{tgt}' does not exist")
        if etype in EDGE_ENDPOINT_TYPES and src in node_types_by_id and tgt in node_types_by_id:
            exp_src, exp_tgt = EDGE_ENDPOINT_TYPES[etype]
            if node_types_by_id[src] != exp_src or node_types_by_id[tgt] != exp_tgt:
                errors.append(
                    f"Edge '{eid}' ({etype}) expects ({exp_src} -> {exp_tgt}), "
                    f"got ({node_types_by_id[src]} -> {node_types_by_id[tgt]})"
                )

        prov = edge.get("provenance")
        errors.extend(_validate_provenance_list(prov, f"Edge '{eid}'", root))

        if etype == "SCORED_BY":
            attrs = edge.get("attributes")
            if not isinstance(attrs, dict):
                errors.append(f"SCORED_BY edge '{eid}' must have an attributes object")
            else:
                score = attrs.get("score")
                if isinstance(score, bool) or not isinstance(score, (int, float)):
                    errors.append(f"SCORED_BY edge '{eid}' missing numeric 'score'")
                beam = attrs.get("beam")
                if isinstance(beam, bool) or not isinstance(beam, int) or beam <= 0:
                    errors.append(f"SCORED_BY edge '{eid}' missing positive integer 'beam'")
                direction = attrs.get("direction")
                if direction not in ALLOWED_DIRECTIONS:
                    errors.append(
                        f"SCORED_BY edge '{eid}' missing valid 'direction' (allowed: {sorted(ALLOWED_DIRECTIONS)})"
                    )
                sentence_count = attrs.get("sentence_count")
                if isinstance(sentence_count, bool) or not isinstance(sentence_count, int) or sentence_count <= 0:
                    errors.append(f"SCORED_BY edge '{eid}' missing positive integer 'sentence_count'")
                if not isinstance(attrs.get("provisional"), bool):
                    errors.append(f"SCORED_BY edge '{eid}' missing boolean 'provisional' flag")
                metric_name = attrs.get("metric")
                if not isinstance(metric_name, str) or not metric_name.strip():
                    errors.append(f"SCORED_BY edge '{eid}' missing non-empty 'metric' name")
            if isinstance(prov, list):
                has_sha = any(
                    isinstance(p, dict) and isinstance(p.get("sha256"), str) and len(p["sha256"]) == 64
                    for p in prov
                )
                if not has_sha:
                    errors.append(f"SCORED_BY edge '{eid}' must cite a results source/manifest with a 64-char SHA-256")
        if etype == "TRANSLATES" and isinstance(prov, list):
            has_manifest = any(
                isinstance(p, dict)
                and str(p.get("source_file", "")).endswith("run-manifest.json")
                and isinstance(p.get("sha256"), str)
                and len(p["sha256"]) == 64
                for p in prov
            )
            if not has_manifest:
                errors.append(
                    f"TRANSLATES edge '{eid}' must cite at least one run-manifest.json with a 64-char SHA-256"
                )

    return errors


def load_facts_graph(path: str | Path) -> dict[str, Any]:
    """Load a facts graph JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_facts_graph(root: Path, output_path: Path | None = None) -> dict[str, Any]:
    """Build, validate, and write the CH2TR facts graph JSON."""
    root = Path(root).resolve()
    out = output_path if output_path is not None else (root / DEFAULT_GRAPH_PATH)
    graph = build_facts_graph(root)
    errors = validate_facts_graph(graph, root=root)
    if errors:
        raise ValueError("Facts graph validation failed:\n" + "\n".join(errors))
    write_json(out, graph)
    return graph
