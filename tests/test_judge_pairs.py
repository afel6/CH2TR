"""Judge-input builder (ch2tr.judging.pairs): fail-closed join of direct/pivot runs with sources. SYNTHETIC data."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ch2tr.judging.pairs import PairBuildError, build_pairs, judge_pair_from_config
from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
PAIR = {"direct": "sysd", "pivot": "sysp", "num_beams": 4, "decision": "SYNTHETIC pair, test, 2026-12-10"}
IDS = [f"flores_devtest_{i:04d}" for i in range(6)] + ["diag_01", "diag_02"]


def _sources(tmp: Path) -> tuple[Path, Path]:
    rows = [{"id": i, "source_zh": f"SYNTHETIC 源 {i}", "reference_tr": f"SYNTHETIC kaynak {i}"} for i in IDS]
    src, ids = tmp / "sources.jsonl", tmp / "ids.jsonl"
    write_jsonl(src, rows)
    write_jsonl(ids, [{"id": r["id"], "split": "devtest" if r["id"].startswith("flores") else "diagnostic",
                       "sha256_src": sha256_text(r["source_zh"]), "sha256_ref": sha256_text(r["reference_tr"])}
                      for r in rows])
    return src, ids


def _run(tmp: Path, name: str, system: str, pipeline: str, ids: list[str], **over: Any) -> Path:
    run = tmp / "runs" / name
    run.mkdir(parents=True)
    preds = run / "predictions.jsonl"
    write_jsonl(preds, [{"id": i, "system": system, "direction": "zh2tr", "hypothesis": f"{system} çeviri {i}",
                         "num_beams": 4} for i in ids])
    manifest = {"system": system, "pipeline": pipeline, "direction": "zh2tr", "is_mock": False,
                "run_status": "completed", "decoding": {"num_beams": 4},
                "predictions_file": preds.relative_to(tmp).as_posix(), "predictions_sha256": sha256_file(preds),
                "num_outputs": len(ids), "empty_outputs": 0, "model_id": "synthetic/model", "revision": "0" * 40,
                "input_file": "data/raw/test_300.jsonl", "input_sha256": "0" * 64} | over
    path = run / "run-manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def _build(tmp: Path, direct: list[Path], pivot: list[Path], **kw: Any) -> dict[str, Any]:
    src, ids = (kw.pop("sources_path"), kw.pop("expected_ids_path")) if "sources_path" in kw else _sources(tmp)
    args: dict[str, Any] = dict(direction="zh-tr", sources_path=src, direct_manifests=direct, pivot_manifests=pivot,
                                output=tmp / "out" / "paired.jsonl", root=tmp, expected_ids_path=ids, pair=PAIR)
    return build_pairs(**(args | kw))


def _two_sides(tmp: Path) -> tuple[list[Path], list[Path]]:
    dev, diag = IDS[:6], IDS[6:]
    return ([_run(tmp, "d1", "sysd", "direct", dev), _run(tmp, "d2", "sysd", "direct", diag)],
            [_run(tmp, "p1", "sysp", "pivot", dev), _run(tmp, "p2", "sysp", "pivot", diag)])


def test_builds_paired_input_and_text_free_sidecar(tmp_path: Path) -> None:
    direct, pivot = _two_sides(tmp_path)
    side = _build(tmp_path, direct, pivot)
    rows = read_jsonl(tmp_path / "out/paired.jsonl")
    assert [r["id"] for r in rows] == IDS
    assert set(rows[0]) == {"id", "source_zh", "reference_tr", "direct_tr", "pivot_tr"}
    assert rows[0]["direct_tr"].startswith("sysd") and rows[0]["pivot_tr"].startswith("sysp")
    assert side["n_items"] == 8 and side["strata"] == {"devtest": 6, "diagnostics": 2} and not side["synthetic"]
    sidecar_text = (tmp_path / "out/paired.pairs.json").read_text(encoding="utf-8")
    assert "çeviri" not in sidecar_text and "kaynak" not in sidecar_text
    assert json.loads(sidecar_text)["output_sha256"] == sha256_file(tmp_path / "out/paired.jsonl")


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda t, d, p: (d, [_run(t, "p3", "sysp", "pivot", IDS[:6])]), "missing"),
        (lambda t, d, p: (d + [_run(t, "d3", "sysd", "direct", IDS[:1])], p), "more than one"),
        (lambda t, d, p: ([_run(t, "d3", "other", "direct", IDS)], p), "recorded direct system"),
        (lambda t, d, p: ([_run(t, "d3", "sysd", "direct", IDS, is_mock=True)], p), "mock"),
        (lambda t, d, p: ([_run(t, "d3", "sysd", "direct", IDS, decoding={"num_beams": 1})], p), "num_beams"),
        (lambda t, d, p: ([_run(t, "d3", "sysd", "pivot", IDS)], p), "pipeline"),
        (lambda t, d, p: ([_run(t, "d3", "sysd", "direct", IDS, run_status="failed")], p), "completed"),
        (lambda t, d, p: ([_run(t, "d3", "sysd", "direct", IDS, predictions_sha256="0" * 64)], p), "changed"),
    ],
    ids=["missing-ids", "duplicate", "wrong-system", "mock", "beams", "pipeline", "incomplete", "tampered"],
)
def test_refuses_untrustworthy_runs(tmp_path: Path, mutate: Any, needle: str) -> None:
    direct, pivot = mutate(tmp_path, *_two_sides(tmp_path))
    with pytest.raises(PairBuildError, match=needle):
        _build(tmp_path, direct, pivot)
    assert not (tmp_path / "out/paired.jsonl").exists()


def test_refuses_sources_that_are_not_the_frozen_handoff(tmp_path: Path) -> None:
    direct, pivot = _two_sides(tmp_path)
    src, ids = _sources(tmp_path)
    rows = read_jsonl(src)
    rows[0]["reference_tr"] += " (edited)"
    write_jsonl(src, rows)
    with pytest.raises(PairBuildError, match="committed split hashes") as exc:
        _build(tmp_path, direct, pivot, sources_path=src, expected_ids_path=ids)
    assert "edited" not in str(exc.value) and "kaynak" not in str(exc.value)


def test_refuses_overwrite_and_unrecorded_pair(tmp_path: Path) -> None:
    direct, pivot = _two_sides(tmp_path)
    _build(tmp_path, direct, pivot)
    with pytest.raises(PairBuildError, match="already exists"):
        _build(tmp_path, direct, pivot)
    with pytest.raises(PairBuildError, match="Raouf records"):
        judge_pair_from_config({"judge_pair": {"zh-tr": {"direct": None, "pivot": None, "num_beams": 4}}}, "zh-tr")
    with pytest.raises(PairBuildError, match="Raouf records"):
        judge_pair_from_config(__import__("yaml").safe_load((ROOT / "configs/judges.yaml").read_text()), "zh-tr")


def test_reverse_direction_uses_swapped_roles(tmp_path: Path) -> None:
    rev = ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"
    ids = [r["id"] for r in read_jsonl(rev)]

    def run(name: str, system: str, pipeline: str) -> Path:
        path = _run(tmp_path, name, system, pipeline, ids, direction="tr2zh")
        preds = tmp_path / json.loads(path.read_text())["predictions_file"]
        write_jsonl(preds, [{**r, "direction": "tr2zh", "hypothesis": f"{system} 译文 {r['id']}"}
                            for r in read_jsonl(preds)])
        path.write_text(json.dumps(json.loads(path.read_text()) | {"predictions_sha256": sha256_file(preds)}))
        return path

    side = build_pairs(direction="tr-zh", sources_path=rev, direct_manifests=[run("d", "sysd", "direct")],
                       pivot_manifests=[run("p", "sysp", "pivot")], output=tmp_path / "rev.jsonl", root=tmp_path,
                       expected_ids_path=None, pair=PAIR | {"decision": "SYNTHETIC, test, 2026-12-10"})
    row = read_jsonl(tmp_path / "rev.jsonl")[0]
    first = read_jsonl(rev)[0]
    assert set(row) == {"id", "source_tr", "reference_zh", "direct_zh", "pivot_zh"} and side["n_items"] == len(ids)
    assert (row["source_tr"], row["reference_zh"]) == (first["reference_tr"], first["source_zh"])


def test_cli_refuses_without_recorded_pair(tmp_path: Path) -> None:
    direct, pivot = _two_sides(tmp_path)
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/build_judge_pairs.py"), "--config",
                           str(ROOT / "configs/judges.yaml"), "--direct-manifests", *map(str, direct),
                           "--pivot-manifests", *map(str, pivot), "--output", str(tmp_path / "x.jsonl")],
                          capture_output=True, text=True, check=False, cwd=tmp_path)
    assert proc.returncode == 2 and "judge_pair.zh-tr" in proc.stderr
    assert not (tmp_path / "x.jsonl").exists()
