"""Build the judge input (`outputs/judgments/paired_test_300.jsonl`) from translation runs, fail-closed.

Omar's handoff inventory names this file as the judge input: direct and pivot predictions joined on `id` with the
source and reference. This module is the join, with the checks that make it trustworthy:

  * each side (direct / pivot) is one system, the one Raouf recorded in `configs/judges.yaml` `judge_pair`
    (the frozen protocol lists five systems but does not name the judged pair, so it is never guessed here);
  * every run manifest is a completed, non-mock run in the right direction and pipeline, with the recorded
    decoding (`num_beams`, protocol section 4: beam 4), and its predictions file still has the recorded SHA-256;
  * each side covers the expected ids exactly once (no missing, extra or duplicate rows), every hypothesis is a
    non-empty string, and every prediction's `system` / `num_beams` matches its manifest;
  * zh-tr sources: every `source_zh` / `reference_tr` hashes to the committed `data/splits/test_300.ids.jsonl`
    values, so the FLORES+ file is proven to be the frozen team handoff without this code (or a reviewer) reading it;
  * the output holds only the fields the judge runner needs and is written atomically under a git-ignored path,
    with a text-free sidecar manifest (systems, revisions, decoding, file hashes, counts).

Errors name files, counts and field names only, never text.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

from ch2tr.judging.provenance import DIRECTION_FIELDS
from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text

PAIRS_SCHEMA_VERSION = 1
MANIFEST_DIRECTION = {"zh-tr": "zh2tr", "tr-zh": "tr2zh"}
# Reverse diagnostics keep the primary key names with swapped roles (docs/contracts/data.md): reference_tr is the
# Turkish source and source_zh the Chinese reference.
SOURCE_KEYS = {"zh-tr": ("source_zh", "reference_tr"), "tr-zh": ("reference_tr", "source_zh")}


class PairBuildError(ValueError):
    """A refusal; the message names files, counts and fields only."""


def judge_pair_from_config(cfg: Mapping[str, Any], direction: str) -> dict[str, Any]:
    """The recorded {direct, pivot, num_beams, decision} for `direction`; refuses an unrecorded pair."""
    pair = ((cfg.get("judge_pair") or {}).get(direction)) or {}
    missing = [k for k in ("direct", "pivot", "num_beams", "decision") if not pair.get(k)]
    if missing:
        raise PairBuildError(f"judge_pair.{direction} has no {missing} in the judge config: Raouf records the "
                             "approved system pair before the judge input is built")
    return dict(pair)


def _check_manifest(path: Path, root: Path, side: str, direction: str, system: str | None, num_beams: int | None,
                    allow_mock: bool) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PairBuildError(f"{path.as_posix()}: unreadable run manifest ({type(exc).__name__})") from None
    name = path.as_posix()
    if m.get("is_mock") is not False and not allow_mock:
        raise PairBuildError(f"{name}: mock translation run (real judge inputs need is_mock: false)")
    if m.get("run_status") != "completed":
        raise PairBuildError(f"{name}: run_status is not 'completed'")
    if m.get("direction") != MANIFEST_DIRECTION[direction]:
        raise PairBuildError(f"{name}: direction {m.get('direction')!r}, expected {MANIFEST_DIRECTION[direction]!r}")
    if m.get("pipeline") != side:
        raise PairBuildError(f"{name}: pipeline {m.get('pipeline')!r} given as the {side} side")
    if system is not None and m.get("system") != system:
        raise PairBuildError(f"{name}: system {m.get('system')!r} is not the recorded {side} system {system!r}")
    beams = (m.get("decoding") or {}).get("num_beams")
    if num_beams is not None and beams != num_beams:
        raise PairBuildError(f"{name}: num_beams {beams!r}, the recorded judge pair uses {num_beams}")
    preds_path = root / str(m.get("predictions_file", ""))
    if not preds_path.is_file():
        raise PairBuildError(f"{name}: predictions file {m.get('predictions_file')!r} not found")
    if sha256_file(preds_path) != m.get("predictions_sha256"):
        raise PairBuildError(f"{name}: predictions file changed since the run (sha256 differs)")
    try:
        preds = read_jsonl(preds_path)
    except ValueError:
        raise PairBuildError(f"{name}: predictions file is not JSONL") from None
    if len(preds) != m.get("num_outputs") or m.get("empty_outputs", 0) != 0:
        raise PairBuildError(f"{name}: {len(preds)} predictions, manifest says {m.get('num_outputs')} "
                             f"({m.get('empty_outputs')} empty)")
    for pos, rec in enumerate(preds, start=1):
        hyp = rec.get("hypothesis")
        if not isinstance(hyp, str) or not hyp.strip():
            raise PairBuildError(f"{name}: prediction #{pos} has no non-empty hypothesis")
        if rec.get("system") != m.get("system") or rec.get("num_beams", beams) != beams:
            raise PairBuildError(f"{name}: prediction #{pos} system/num_beams differ from its manifest")
    return m, preds


def _side(manifests: Iterable[Path], root: Path, side: str, direction: str, system: str | None,
          num_beams: int | None, allow_mock: bool) -> tuple[dict[str, str], list[dict[str, Any]]]:
    hyps: dict[str, str] = {}
    records = []
    for path in manifests:
        m, preds = _check_manifest(path, root, side, direction, system, num_beams, allow_mock)
        for rec in preds:
            item = str(rec.get("id"))
            if item in hyps:
                raise PairBuildError(f"{side} side: id {item!r} appears in more than one prediction row")
            hyps[item] = rec["hypothesis"]
        records.append({k: m.get(k) for k in ("system", "model_id", "revision", "hop2_model_id", "hop2_revision",
                                              "pipeline", "direction", "dataset_id", "is_mock", "input_file",
                                              "input_sha256", "predictions_file", "predictions_sha256")}
                       | {"num_beams": (m.get("decoding") or {}).get("num_beams"), "manifest": path.as_posix(),
                          "manifest_sha256": sha256_file(path)})
    systems = {r["system"] for r in records}
    if len(systems) != 1:
        raise PairBuildError(f"{side} side mixes systems {sorted(map(str, systems))}; give one system per side")
    return hyps, records


def _sources(path: Path, direction: str, expected: list[dict[str, Any]] | None) -> dict[str, tuple[str, str]]:
    src_key, ref_key = SOURCE_KEYS[direction]
    try:
        rows = read_jsonl(path)
    except (OSError, ValueError) as exc:
        raise PairBuildError(f"{path.as_posix()}: unreadable source file ({type(exc).__name__})") from None
    out: dict[str, tuple[str, str]] = {}
    for pos, row in enumerate(rows, start=1):
        item, src, ref = row.get("id"), row.get(src_key), row.get(ref_key)
        if not isinstance(item, str) or not all(isinstance(t, str) and t for t in (src, ref)):
            raise PairBuildError(f"{path.as_posix()}: row #{pos} needs id, {src_key} and {ref_key} strings")
        if item in out:
            raise PairBuildError(f"{path.as_posix()}: duplicate id {item!r}")
        out[item] = (src, ref)
    if expected is not None:
        want = {str(r["id"]): r for r in expected}
        if len(want) != len(expected):
            raise PairBuildError("expected-ids file has duplicate ids")
        if set(out) != set(want):
            raise PairBuildError(f"source file ids differ from the expected ids "
                                 f"({len(set(want) - set(out))} missing, {len(set(out) - set(want))} extra)")
        bad = sum(sha256_text(out[i][0]) != r.get("sha256_src") or sha256_text(out[i][1]) != r.get("sha256_ref")
                  for i, r in want.items())
        if bad:
            raise PairBuildError(f"{bad} source/reference text(s) do not match the committed split hashes: this is "
                                 "not the frozen team handoff")
    return out


def _require_ignored(path: Path) -> None:
    """Refuse an output path git would pick up (when it is inside a git work tree)."""
    try:
        top = subprocess.run(["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return
    if top.returncode != 0:
        return
    rel = path.resolve().relative_to(Path(top.stdout.strip()).resolve()).as_posix()
    ignored = subprocess.run(["git", "-C", top.stdout.strip(), "check-ignore", "-q", "--", rel], capture_output=True,
                             timeout=60, check=False)
    if ignored.returncode != 0:
        raise PairBuildError(f"{rel} is not git-ignored; judge inputs hold restricted text and must stay local")


def _atomic_write(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def build_pairs(
    *,
    direction: str,
    sources_path: Path,
    direct_manifests: list[Path],
    pivot_manifests: list[Path],
    output: Path,
    root: Path,
    expected_ids_path: Path | None,
    pair: Mapping[str, Any] | None,
    allow_mock: bool = False,
) -> dict[str, Any]:
    """Check everything, then write `output` and `<output stem>.pairs.json`. Returns the sidecar manifest."""
    if direction not in DIRECTION_FIELDS:
        raise PairBuildError(f"unknown direction {direction!r}")
    if not direct_manifests or not pivot_manifests:
        raise PairBuildError("give at least one direct and one pivot run manifest")
    if output.exists():
        raise PairBuildError(f"{output.as_posix()} already exists; refusing to overwrite a judge input")
    beams = int(pair["num_beams"]) if pair else None
    expected = read_jsonl(expected_ids_path) if expected_ids_path is not None else None
    sources = _sources(sources_path, direction, expected)
    direct, direct_runs = _side(direct_manifests, root, "direct", direction, str(pair["direct"]) if pair else None, beams, allow_mock)
    pivot, pivot_runs = _side(pivot_manifests, root, "pivot", direction, str(pair["pivot"]) if pair else None, beams, allow_mock)
    if direct_runs[0]["num_beams"] != pivot_runs[0]["num_beams"]:
        raise PairBuildError("direct and pivot runs use different num_beams; the comparison would not be fair")
    for side, hyps in (("direct", direct), ("pivot", pivot)):
        if set(hyps) != set(sources):
            raise PairBuildError(f"{side} predictions cover {len(set(hyps) & set(sources))}/{len(sources)} ids "
                                 f"({len(set(sources) - set(hyps))} missing, {len(set(hyps) - set(sources))} extra)")
    fields = DIRECTION_FIELDS[direction]
    order = [str(r["id"]) for r in expected] if expected is not None else list(sources)
    rows = [{"id": i, fields["source"]: sources[i][0], fields["reference"]: sources[i][1],
             fields["direct"]: direct[i], fields["pivot"]: pivot[i]} for i in order]
    synthetic = any(r["is_mock"] is not False for r in direct_runs + pivot_runs)
    output.parent.mkdir(parents=True, exist_ok=True)
    _require_ignored(output)
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    sidecar = {
        "schema_version": PAIRS_SCHEMA_VERSION,
        "synthetic": synthetic,
        "direction": direction,
        "judge_pair": dict(pair) if pair else None,
        "n_items": len(rows),
        "strata": dict(sorted(Counter("devtest" if i.startswith("flores_devtest_") else "diagnostics"
                                      for i in order).items())),
        "identical_candidates": sum(direct[i].strip() == pivot[i].strip() for i in order),
        "sources_file": sources_path.as_posix(),
        "sources_sha256": sha256_file(sources_path),
        "expected_ids_file": expected_ids_path.as_posix() if expected_ids_path else None,
        "expected_ids_sha256": sha256_file(expected_ids_path) if expected_ids_path else None,
        "direct_runs": direct_runs,
        "pivot_runs": pivot_runs,
        "output_file": output.as_posix(),
        "output_sha256": None,
    }
    _atomic_write(output, payload)
    sidecar["output_sha256"] = sha256_file(output)
    side_path = output.with_name(output.stem + ".pairs.json")
    _atomic_write(side_path, (json.dumps(sidecar, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return sidecar
