"""Tests for the CH2TR facts-as-a-graph builder and validator."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ch2tr.graph.facts_graph import (
    ALLOWED_EDGE_TYPES,
    ALLOWED_NODE_TYPES,
    DEFAULT_GRAPH_PATH,
    DIAGNOSTICS_SCORES_FILE,
    NTREX_SCORES_FILE,
    build_facts_graph,
    load_facts_graph,
    validate_facts_graph,
)

ROOT = Path(__file__).resolve().parents[1]


def test_build_and_validate_repo_graph() -> None:
    graph = build_facts_graph(ROOT)
    assert validate_facts_graph(graph, root=ROOT) == []

    summary = graph["summary"]
    assert summary["node_counts"] == {
        "diagnostic_item": 60,
        "language": 3,
        "metric": 5,
        "phenomenon": 13,
        "system": 8,
    }
    assert summary["total_nodes"] == 89
    assert summary["edge_counts"] == {
        "HAS_PHENOMENON": 60,
        "SCORED_BY": 46,
        "TESTED_BY": 60,
        "TRANSLATES": 280,
    }
    assert summary["total_edges"] == 446
    assert summary["todo_count"] == 2

    todo_ids = [t["id"] for t in graph["todos"]]
    assert todo_ids == [
        "todo:scored_by_flores_devtest",
        "todo:translates_quality_outcomes",
    ]

    # Every node and edge uses only allowed types.
    assert {n["type"] for n in graph["nodes"]} <= ALLOWED_NODE_TYPES
    assert {e["type"] for e in graph["edges"]} <= ALLOWED_EDGE_TYPES


def test_diagnostics_scored_by_edges_are_exact_and_provisional() -> None:
    graph = build_facts_graph(ROOT)
    scored = [e for e in graph["edges"] if e["type"] == "SCORED_BY" and e["attributes"]["stratum"] == "diagnostic"]
    assert len(scored) == 24

    zh2tr_b4 = [e for e in scored if e["attributes"]["direction"] == "zh2tr" and e["attributes"]["beam"] == 4]
    zh2tr_b1 = [e for e in scored if e["attributes"]["direction"] == "zh2tr" and e["attributes"]["beam"] == 1]
    tr2zh_b4 = [e for e in scored if e["attributes"]["direction"] == "tr2zh" and e["attributes"]["beam"] == 4]
    assert len(zh2tr_b4) == 10
    assert len(zh2tr_b1) == 10
    assert len(tr2zh_b4) == 4

    for edge in scored:
        attrs = edge["attributes"]
        assert attrs["provisional"] is True
        assert attrs["stratum"] == "diagnostic"
        expected_n = 50 if attrs["direction"] == "zh2tr" else 10
        assert attrs["sentence_count"] == expected_n
        assert edge["provenance"][0]["source_file"] == DIAGNOSTICS_SCORES_FILE
        assert edge["provenance"][0]["source"] == "diagnostics reproduction, 2026-12-10, 5070 Ti machine"

    by_key = {
        (e["source"], e["target"], e["attributes"]["beam"], e["attributes"]["direction"]): e["attributes"]["score"]
        for e in scored
    }
    assert by_key[("sys:opus_pivot", "metric:sacrebleu", 4, "zh2tr")] == 21.42
    assert by_key[("sys:opus_pivot", "metric:chrf_pp", 4, "zh2tr")] == 48.26
    assert by_key[("sys:m2m100_direct", "metric:sacrebleu", 4, "zh2tr")] == 18.52
    assert by_key[("sys:nllb_direct", "metric:chrf_pp", 1, "zh2tr")] == 38.86
    assert by_key[("sys:opus_pivot_tr2zh", "metric:sacrebleu", 4, "tr2zh")] == 41.97
    assert by_key[("sys:nllb_pivot_tr2zh", "metric:chrf_pp", 4, "tr2zh")] == 26.25


def test_ntrex128_scored_by_edges_are_exact_provisional_and_not_double_counted() -> None:
    graph = build_facts_graph(ROOT)
    ntrex = [e for e in graph["edges"] if e["type"] == "SCORED_BY" and e["attributes"]["stratum"] == "ntrex128"]
    # 10 zh2tr beam-4 + 4 zh2tr NLLB beam-1 + 4 zh2tr NLLB beam-8 + 4 tr2zh NLLB beam-4 = 22 (no beam-4 double count)
    assert len(ntrex) == 22

    for edge in ntrex:
        attrs = edge["attributes"]
        assert attrs["provisional"] is True
        assert attrs["sentence_count"] == 1997
        assert isinstance(attrs["sec_per_sentence"], float)
        assert edge["provenance"][0]["source_file"] == NTREX_SCORES_FILE
        assert edge["provenance"][0]["source"] == "5070 Ti NTREX-128 benchmark, scored 2026-12-10"

    by_key = {
        (e["source"], e["target"], e["attributes"]["beam"], e["attributes"]["direction"]): e["attributes"]
        for e in ntrex
    }
    assert by_key[("sys:opus_pivot", "metric:sacrebleu", 4, "zh2tr")]["score"] == 10.48
    assert by_key[("sys:opus_pivot", "metric:chrf_pp", 4, "zh2tr")]["score"] == 38.88
    assert by_key[("sys:opus_pivot", "metric:chrf_pp", 4, "zh2tr")]["sec_per_sentence"] == 0.101
    assert by_key[("sys:opus_pivot", "metric:chrf_pp", 4, "zh2tr")]["peak_vram_gb"] == 1.5
    assert by_key[("sys:nllb_direct", "metric:sacrebleu", 1, "zh2tr")]["score"] == 6.11
    assert by_key[("sys:nllb_pivot", "metric:chrf_pp", 8, "zh2tr")]["score"] == 37.39
    assert by_key[("sys:nllb_direct_tr2zh", "metric:sacrebleu", 4, "tr2zh")]["score"] == 18.82
    assert by_key[("sys:nllb_pivot_tr2zh", "metric:chrf_pp", 4, "tr2zh")]["score"] == 14.03

    assert len(graph["benchmark_notes"]) == 1
    assert graph["benchmark_notes"][0]["stratum"] == "ntrex128"
    assert len(graph["benchmark_notes"][0]["paired_bootstrap_chrf_pp"]) == 4


def test_committed_graph_matches_fresh_build() -> None:
    committed = load_facts_graph(ROOT / DEFAULT_GRAPH_PATH)
    fresh = build_facts_graph(ROOT)
    assert committed == fresh
    assert validate_facts_graph(committed, root=ROOT) == []


def test_validator_rejects_dangling_edge() -> None:
    graph = copy.deepcopy(build_facts_graph(ROOT))
    graph["edges"].append(
        {
            "id": "edge:dangling",
            "type": "HAS_PHENOMENON",
            "source": "item:does_not_exist",
            "target": "phen:chengyu",
            "attributes": {},
            "provenance": [{"source_file": "data/diagnostics/zh_tr_diagnostics.jsonl", "line": 26}],
        }
    )
    errors = validate_facts_graph(graph, root=ROOT)
    assert any("Dangling edge 'edge:dangling'" in err for err in errors)


def test_validator_rejects_missing_provenance_on_node_and_edge() -> None:
    graph = copy.deepcopy(build_facts_graph(ROOT))
    graph["nodes"][0]["provenance"] = []
    graph["edges"][0]["provenance"] = []
    errors = validate_facts_graph(graph, root=ROOT)
    assert any("Node '" in err and "missing or empty provenance" in err for err in errors)
    assert any("Edge '" in err and "missing or empty provenance" in err for err in errors)


def test_validator_rejects_unknown_node_type() -> None:
    graph = copy.deepcopy(build_facts_graph(ROOT))
    graph["nodes"].append(
        {
            "id": "weird:1",
            "type": "dataset_rumour",
            "label": "Unknown node type",
            "attributes": {},
            "provenance": [{"source_file": "docs/decisions.md", "line": 1}],
        }
    )
    errors = validate_facts_graph(graph, root=ROOT)
    assert any("unknown type 'dataset_rumour'" in err for err in errors)


def test_validator_rejects_forbidden_flores_provenance() -> None:
    graph = copy.deepcopy(build_facts_graph(ROOT))
    graph["nodes"][0]["provenance"] = [{"source_file": "data/raw/flores_devtest.jsonl", "line": 1}]
    errors = validate_facts_graph(graph, root=ROOT)
    assert any("forbidden FLORES+/output path" in err for err in errors)


@pytest.mark.parametrize(
    ("missing_field", "expected_fragment"),
    [
        ("score", "missing numeric 'score'"),
        ("beam", "missing positive integer 'beam'"),
        ("direction", "missing valid 'direction'"),
        ("sentence_count", "missing positive integer 'sentence_count'"),
        ("provisional", "missing boolean 'provisional' flag"),
        ("metric", "missing non-empty 'metric' name"),
        ("provenance", "missing or empty provenance"),
    ],
)
def test_validator_rejects_incomplete_scored_by_edge(missing_field: str, expected_fragment: str) -> None:
    graph = copy.deepcopy(build_facts_graph(ROOT))
    scored_edge = next(e for e in graph["edges"] if e["type"] == "SCORED_BY")
    if missing_field == "provenance":
        scored_edge["provenance"] = []
    else:
        del scored_edge["attributes"][missing_field]
    errors = validate_facts_graph(graph, root=ROOT)
    assert any(expected_fragment in err for err in errors)


def test_validator_rejects_scored_by_without_manifest_sha256() -> None:
    graph = copy.deepcopy(build_facts_graph(ROOT))
    scored_edge = next(e for e in graph["edges"] if e["type"] == "SCORED_BY")
    scored_edge["provenance"] = [{"source_file": "docs/decisions.md", "line": 1}]
    errors = validate_facts_graph(graph, root=ROOT)
    assert any("must cite a results source/manifest with a 64-char SHA-256" in err for err in errors)


def test_cli_validate_only_pass_and_fail(tmp_path: Path) -> None:
    script = ROOT / "scripts/build_facts_graph.py"
    env_ok = subprocess.run(
        [sys.executable, str(script), "--validate-only", "--graph", str(ROOT / DEFAULT_GRAPH_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert env_ok.returncode == 0, env_ok.stderr
    assert "CH2TR facts graph OK" in env_ok.stdout

    broken_path = tmp_path / "broken_graph.json"
    broken = copy.deepcopy(build_facts_graph(ROOT))
    broken["nodes"][0]["type"] = "invented_type"
    broken_path.write_text(json.dumps(broken), encoding="utf-8")

    env_fail = subprocess.run(
        [sys.executable, str(script), "--validate-only", "--graph", str(broken_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert env_fail.returncode == 2
    assert "FACTS GRAPH INVALID" in env_fail.stderr
