#!/usr/bin/env python3
"""Build and/or validate the CH2TR project facts knowledge graph.

Examples:
    python scripts/build_facts_graph.py
    python scripts/build_facts_graph.py --validate-only
    python scripts/build_facts_graph.py --graph results/facts_graph.json --validate-only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ch2tr.graph.facts_graph import (
    DEFAULT_GRAPH_PATH,
    load_facts_graph,
    validate_facts_graph,
    write_facts_graph,
)

ROOT = Path(__file__).resolve().parent.parent


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and validate the CH2TR facts knowledge graph.")
    parser.add_argument(
        "--graph",
        type=Path,
        default=ROOT / DEFAULT_GRAPH_PATH,
        help="Path to the facts graph JSON file (default: results/facts_graph.json).",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Load and validate an existing graph JSON without rebuilding it.",
    )
    parser.add_argument(
        "--skip-file-check",
        action="store_true",
        help="Skip checking that provenance source_file paths exist on disk.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    check_root = None if args.skip_file_check else ROOT

    if args.validate_only:
        if not args.graph.exists():
            print(f"FACTS GRAPH INVALID: file not found: {args.graph}", file=sys.stderr)
            return 2
        try:
            graph = load_facts_graph(args.graph)
        except Exception as exc:
            print(f"FACTS GRAPH INVALID: failed to parse JSON: {exc}", file=sys.stderr)
            return 2
        errors = validate_facts_graph(graph, root=check_root)
    else:
        try:
            graph = write_facts_graph(ROOT, output_path=args.graph)
        except Exception as exc:
            print(f"FACTS GRAPH BUILD FAILED: {exc}", file=sys.stderr)
            return 2
        errors = validate_facts_graph(graph, root=check_root)

    if errors:
        for err in errors:
            print(f"FACTS GRAPH INVALID: {err}", file=sys.stderr)
        return 2

    summary = graph.get("summary", {})
    print(
        f"CH2TR facts graph OK: {summary.get('total_nodes', len(graph['nodes']))} nodes, "
        f"{summary.get('total_edges', len(graph['edges']))} edges, "
        f"{summary.get('todo_count', len(graph['todos']))} TODOs ({args.graph})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
