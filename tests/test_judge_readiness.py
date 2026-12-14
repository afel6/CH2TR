"""Offline readiness checker (ch2tr.judging.readiness). SYNTHETIC fixtures only; no network, no judge call."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from ch2tr.judging import readiness as readiness_module
from ch2tr.judging.pairs import build_pairs
from ch2tr.judging.readiness import BLOCKED, INVALID, MISSING, READY, as_json, readiness
from ch2tr.utils.hashing import read_jsonl, sha256_file, sha256_text, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
SECRET = "sk-SYNTHETIC-SENTINEL-never-printed-123"
DATED = "approved for the test, SYNTHETIC, 2026-12-10"


def _by_req(checks: list[Any], needle: str) -> Any:
    return next(c for c in checks if needle in c.requirement)


def test_repo_state_is_not_ready_and_names_owners() -> None:
    checks = readiness(ROOT, ROOT / "configs/judges.yaml", ROOT / "absent.jsonl", ROOT / "absent.sha256")
    result = as_json(checks)
    assert result["ready_for_full_live_run"] is False
    assert _by_req(checks, "judge system pair").status == BLOCKED
    nim = _by_req(checks, "nim_judge: model")
    assert nim.status == READY  # access tier and dated data-use decision recorded in configs/judges.yaml
    assert nim.detail == "access_tier 'trial_terms_reviewed'; data-use decision recorded"
    assert _by_req(checks, ">= 50 blind labels").status == MISSING
    assert _by_req(checks, ">= 50 blind labels").owner == "Rasit (annotate) + Mohamed (build-key/export)"
    assert _by_req(checks, "test_300.ids.jsonl").status == READY
    assert all(c.status in (READY, BLOCKED, MISSING, INVALID) for c in checks)
    assert all(c.owner != "-" for c in checks)


def test_missing_parent_package_counts_as_a_missing_judge_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no `google` package at all, find_spec("google.genai") raises instead of returning None."""
    real_find_spec = importlib.util.find_spec

    def find_spec_without_google(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "google" or name.startswith("google."):
            raise ModuleNotFoundError("No module named 'google'", name="google")
        return real_find_spec(name, *args, **kwargs)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec_without_google)
    checks = readiness(ROOT, ROOT / "configs/judges.yaml", ROOT / "absent.jsonl", ROOT / "absent.sha256")
    deps = _by_req(checks, "dependencies installed")
    assert deps.status == MISSING
    assert "google-genai" in deps.detail


def _ready_root(tmp: Path) -> Path:
    """A synthetic copy of the repo layout in which every required check passes."""
    root = tmp / "repo"
    for rel in ("data/splits/dev_997.ids.jsonl", "data/splits/devtest_1012.ids.jsonl",
                "data/diagnostics/zh_tr_diagnostics.jsonl", "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, root / rel)
    (root / "data/leakage_audit.json").write_text(json.dumps({"certificate": "ZERO_OVERLAP_VERIFIED"}))
    diag = read_jsonl(ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl")
    sources = [{"id": f"flores_devtest_{i:04d}", "source_zh": f"SYNTHETIC 源 {i}", "reference_tr": f"SYNTHETIC {i}"}
               for i in range(250)] + [{k: d[k] for k in ("id", "source_zh", "reference_tr")} for d in diag]
    write_jsonl(root / "data/splits/test_300.ids.jsonl",
                [{"id": s["id"], "split": "devtest" if s["id"].startswith("flores") else "diagnostic",
                  "sha256_src": sha256_text(s["source_zh"]), "sha256_ref": sha256_text(s["reference_tr"])}
                 for s in sources])
    (root / "data/raw").mkdir()
    write_jsonl(root / "data/raw/test_300.jsonl", sources)
    manifests: dict[str, list[Path]] = {"direct": [], "pivot": []}
    for side, system in (("direct", "sysd"), ("pivot", "sysp")):
        for dataset, ids, input_file in (("devtest_250", [s["id"] for s in sources[:250]], "data/raw/test_300.jsonl"),
                                         ("diag_50", [d["id"] for d in diag], "data/diagnostics/zh_tr_diagnostics.jsonl")):
            run = root / "outputs/translations" / system / dataset
            run.mkdir(parents=True)
            write_jsonl(run / "predictions.jsonl", [{"id": i, "system": system, "hypothesis": f"{system} {i}",
                                                     "num_beams": 4} for i in ids])
            (run / "run-manifest.json").write_text(json.dumps({
                "system": system, "pipeline": side, "direction": "zh2tr", "is_mock": False, "run_status": "completed",
                "decoding": {"num_beams": 4}, "input_file": input_file, "num_outputs": len(ids), "empty_outputs": 0,
                "predictions_file": (run / "predictions.jsonl").relative_to(root).as_posix(),
                "predictions_sha256": sha256_file(run / "predictions.jsonl")}))
            manifests[side].append(run / "run-manifest.json")
    cfg = yaml.safe_load((ROOT / "configs/judges.yaml").read_text(encoding="utf-8"))
    pair = {"direct": "sysd", "pivot": "sysp", "num_beams": 4, "decision": DATED}
    cfg["judge_pair"]["zh-tr"] = pair
    cfg["prompt_version"], cfg["prompt_v2_approval"] = "v2", DATED
    nim = cfg["judges"]["nim_judge"]
    nim.update(model="synthetic/verified-model", slug_status="verified", slug_verified_on="2026-12-10",
               data_use_decision=DATED, access_tier="paid")
    cfg["judges"]["claude_judge"].update(data_use_decision=DATED, access_tier="paid", access_arrangement=DATED)
    (root / "configs").mkdir()
    (root / "configs/judges.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / ".gitignore").write_text("outputs/\ndata/raw/\n")
    (root / "outputs/judgments").mkdir(parents=True)
    build_pairs(direction="zh-tr", sources_path=root / "data/raw/test_300.jsonl",
                direct_manifests=manifests["direct"], pivot_manifests=manifests["pivot"],
                output=root / "outputs/judgments/paired_test_300.jsonl", root=root,
                expected_ids_path=root / "data/splits/test_300.ids.jsonl", pair=pair)
    labels = [{"id": s["id"], "annotator": "SYNTHETIC", "scope": "hop2_en_to_tr_and_monolingual_tr",
               "verdict_system": "TIE", "notes": ""} for s in sources[:60]]
    (root / "evals").mkdir()
    (root / "results").mkdir()
    write_jsonl(root / "evals/human_blind_labels.jsonl", labels)
    (root / "results/human_blind_labels.sha256").write_text(sha256_file(root / "evals/human_blind_labels.jsonl"))
    return root


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git for the ignore check")
def test_fully_prepared_synthetic_setup_is_ready_without_leaking_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _ready_root(tmp_path)
    monkeypatch.setattr(readiness_module, "_installed", lambda module: True)  # CI installs no judge SDKs
    for env in ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(env, SECRET)
    checks = readiness(root, root / "configs/judges.yaml", root / "evals/human_blind_labels.jsonl",
                       root / "results/human_blind_labels.sha256")
    not_ready = [(c.requirement, c.status, c.detail) for c in checks if c.required and c.status != READY]
    assert not_ready == []
    assert as_json(checks)["ready_for_full_live_run"] is True
    labels = _by_req(checks, ">= 50 blind labels")
    assert "60/100 completed" in labels.detail and "60 of the 100" in labels.detail
    assert "not validated" in _by_req(checks, "NVIDIA_API_KEY").detail
    assert SECRET not in json.dumps(as_json(checks))
    assert "SYNTHETIC 源" not in json.dumps(as_json(checks))

    paired = root / "outputs/judgments/paired_test_300.jsonl"
    paired.write_text(paired.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    checks = readiness(root, root / "configs/judges.yaml", root / "evals/human_blind_labels.jsonl",
                       root / "results/human_blind_labels.sha256")
    assert _by_req(checks, "matches its sidecar").status == INVALID

    (root / "results/kappa_report.json").write_text('{"banner": "MOCK / SYNTHETIC - NOT EXPERIMENTAL RESULTS"}')
    checks = readiness(root, root / "configs/judges.yaml", root / "evals/human_blind_labels.jsonl",
                       root / "results/human_blind_labels.sha256")
    assert _by_req(checks, "no mock/synthetic output").status == INVALID


def test_too_few_labels_is_blocked_not_invalid(tmp_path: Path) -> None:
    labels, lock = tmp_path / "l.jsonl", tmp_path / "l.sha256"
    ids = [r["id"] for r in read_jsonl(ROOT / "data/splits/test_300.ids.jsonl")][:10]
    write_jsonl(labels, [{"id": i, "annotator": "SYNTHETIC", "scope": "x", "verdict_system": "TIE", "notes": ""}
                         for i in ids])
    lock.write_text(sha256_file(labels))
    checks = readiness(ROOT, ROOT / "configs/judges.yaml", labels, lock)
    assert _by_req(checks, ">= 50 blind labels").status == BLOCKED


def test_cli_never_prints_a_key(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"NVIDIA_API_KEY={SECRET}\n")
    out = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/check_judge_readiness.py"), "--env-file",
                           str(env_file), "--json", str(out)], capture_output=True, text=True, check=False,
                          env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})
    assert proc.returncode == 1, proc.stderr
    assert SECRET not in proc.stdout + proc.stderr + out.read_text()
    assert "READY" in proc.stdout and "NOT READY" in proc.stdout
    assert "present (not validated" in proc.stdout
