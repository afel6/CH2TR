"""Review fixes M6 (leakage pairs, NFC, staged certificate), M7 (seed, terciles) and M13 (one seed per record)."""

from __future__ import annotations

import importlib.util
import inspect
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

import ch2tr.data.flores as flores
from ch2tr.data.diagnostics import load_diagnostics
from ch2tr.data.flores import STRATIFY_SEED, length_tercile_cuts, prepare_all, stratify_devtest
from ch2tr.data.leakage import audit_all_pairs
from ch2tr.utils.hashing import read_jsonl, sha256_text

ROOT = Path(__file__).resolve().parent.parent
DOMAINS = ("wikinews", "wikivoyage", "wikibooks", "wikijunior")


def _fake_flores_split(split: str) -> list[dict[str, object]]:
    n = flores.EXPECTED_DEV_N if split == "dev" else flores.EXPECTED_DEVTEST_N
    return [
        {
            "id": f"flores_{split}_{i:04d}",
            "flores_id": i,
            "split": split,
            "source_zh": f"{split}{i:04d}" + "长" * (i % 60),  # ascii prefix: no n-gram overlap with the diagnostics
            "reference_tr": f"tr {split} {i}",
            "reference_en": f"en {split} {i}",
            "domain": DOMAINS[i % len(DOMAINS)],
            "topic": "synthetic",
            "origin": f"flores_{split}",
        }
        for i in range(n)
    ]


def test_prepare_all_wires_seed_terciles_and_all_pair_audit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(flores, "load_flores_split", _fake_flores_split)
    result = prepare_all(
        raw_dir=tmp_path / "raw",
        diagnostics_path=ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl",
        diagnostics_reverse_path=ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl",
        leakage_audit_path=tmp_path / "leakage_audit.json",
        splits_dir=tmp_path / "splits",
    )
    assert result == {"counts": {"dev": 997, "devtest": 1012, "test_300": 300}, "leakage_overlaps": 0}
    audit = json.loads((tmp_path / "leakage_audit.json").read_text("utf-8"))
    assert audit["certificate"] == "ZERO_OVERLAP_VERIFIED"
    assert audit["counts_checked"] == {"train_or_val": 997, "devtest": 1012, "diagnostics_primary": 50, "diagnostics_reverse": 10}
    strat = json.loads((tmp_path / "splits/split_manifest.json").read_text("utf-8"))["stratification"]
    assert strat["seed"] == STRATIFY_SEED and sum(strat["strata"].values()) == 250
    test_300 = read_jsonl(tmp_path / "raw/test_300.jsonl")
    assert {r["length_bucket"] for r in test_300} == {"short", "medium", "long"}
    assert sum(1 for r in test_300 if str(STRATIFY_SEED) in r.get("stratification_rule", "")) == 250


def test_opus_inventory_records_unknown_not_false_on_api_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def _offline(*_args: object, **_kwargs: object) -> None:
        raise OSError("network down")

    monkeypatch.setattr(flores.urllib.request, "urlopen", _offline)
    payload = flores.fetch_opus_inventory(tmp_path / "opus.json")
    assert payload["opus_api_error"] == "network down"
    assert payload["open_subtitles_zh_tr_in_opus_api"] is None  # unknown, not "absent"
    assert payload["open_subtitles_decision"].startswith("dropped")


def test_sha256_text_hashes_nfc_normalised_text() -> None:
    assert sha256_text("Café açık") == sha256_text("Café açık")


def test_audit_all_pairs_catches_diagnostic_near_duplicate_of_devtest() -> None:
    dev = ["今天天气很好，我们去公园散步。"]
    devtest = ["博物馆把这幅画借给了市政府，市民很高兴。"]
    clean = audit_all_pairs(dev, devtest, ["他昨天去了图书馆。"], ["她是一名外科医生。"])
    assert clean["certificate"] == "ZERO_OVERLAP_VERIFIED"
    assert clean["counts_checked"] == {"train_or_val": 1, "devtest": 1, "diagnostics_primary": 1, "diagnostics_reverse": 1}
    near_dup = audit_all_pairs(dev, devtest, ["博物馆把这幅画借给了市政府，市民很高兴！"], [])
    assert near_dup["pairs"]["diagnostics_vs_dev_devtest"]["ngram_overlaps_found"] == 1
    assert near_dup["certificate"] == "LEAKAGE_DETECTED"
    assert audit_all_pairs(dev, dev, [], [])["pairs"]["dev_vs_devtest"]["exact_overlaps_found"] == 1


def test_stratification_seed_and_length_terciles() -> None:
    assert STRATIFY_SEED == 20261214
    assert inspect.signature(stratify_devtest).parameters["seed"].default == STRATIFY_SEED
    assert inspect.signature(prepare_all).parameters["seed"].default == STRATIFY_SEED
    assert length_tercile_cuts(["x" * n for n in range(1, 10)]) == (4, 7)  # 3 short, 3 medium, 3 long


def test_stratify_cli_default_seed() -> None:
    text = (ROOT / "scripts/01_prepare_flores.py").read_text(encoding="utf-8")
    assert "default=42" not in text
    assert json.loads((ROOT / "configs/datasets/flores_zh_tr.json").read_text("utf-8"))["test_300"]["seed"] == STRATIFY_SEED


def test_diag_11_is_one_seed_sentence_and_moved_seed_is_reverse() -> None:
    diags = {d["id"]: d for d in load_diagnostics(ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl")}
    assert " / " not in diags["diag_11"]["source_zh"] and " / " not in diags["diag_11"]["reference_tr"]
    assert diags["diag_11"]["source_zh"] == "医生进了病房，她微笑着安慰病人。"
    rev = load_diagnostics(ROOT / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl")
    moved = [r for r in rev if r["reference_tr"] == "Toplantıda konuştu ama kim olduğunu bilmiyorum."]
    assert len(moved) == 1 and moved[0]["authorship"] == "seed-from-research-report"
    assert moved[0]["source_zh"] == "他在会议上发言，但我不知道他是谁。"
    assert len(rev) == 10


def _verifier(monkeypatch: pytest.MonkeyPatch, root: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("verify_cli", ROOT / "scripts/verify_submission.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "ROOT", root)
    return mod


def _write_cert(root: Path, certificate: str, train_or_val: int) -> None:
    (root / "data").mkdir(parents=True, exist_ok=True)
    cert = {"overlaps_found": 0, "certificate": certificate, "counts_checked": {"train_or_val": train_or_val}}
    (root / "data/leakage_audit.json").write_text(json.dumps(cert), encoding="utf-8")


@pytest.mark.parametrize(
    ("certificate", "train_or_val", "stage", "ok"),
    [
        ("PENDING", 0, "scaffold", True),
        ("PENDING", 0, "final", False),
        ("ZERO_OVERLAP_VERIFIED", 0, "scaffold", False),  # a certificate that compared nothing
        ("ZERO_OVERLAP_VERIFIED", 997, "final", True),
        ("LEAKAGE_DETECTED", 997, "scaffold", False),
    ],
)
def test_leakage_certificate_by_stage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, certificate: str, train_or_val: int, stage: str, ok: bool
) -> None:
    _write_cert(tmp_path, certificate, train_or_val)
    mod = _verifier(monkeypatch, tmp_path)
    if ok:
        mod.check_leakage_and_splits(stage)
    else:
        with pytest.raises(SystemExit):
            mod.check_leakage_and_splits(stage)


def test_verify_final_stage_fails_on_scaffold() -> None:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/verify_submission.py"), "--stage", "final"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "VERIFY FAILED:" in proc.stderr and "Traceback" not in proc.stderr
