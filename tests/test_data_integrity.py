"""Review fixes M6 (leakage pairs, NFC, staged certificate), M7 (seed, terciles) and M13 (one seed per record)."""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import shutil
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
        leakage_audit_path=tmp_path / "data/leakage_audit.json",
        splits_dir=tmp_path / "data/splits",
    )
    assert result == {"counts": {"dev": 997, "devtest": 1012, "test_300": 300}, "leakage_overlaps": 0}
    audit = json.loads((tmp_path / "data/leakage_audit.json").read_text("utf-8"))
    assert audit["certificate"] == "ZERO_OVERLAP_VERIFIED"
    assert audit["counts_checked"] == {"train_or_val": 997, "devtest": 1012, "diagnostics_primary": 50, "diagnostics_reverse": 10}
    _verifier(monkeypatch, tmp_path).check_leakage_and_splits("final")  # the real outputs satisfy --stage final
    strat = json.loads((tmp_path / "data/splits/split_manifest.json").read_text("utf-8"))["stratification"]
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


FULL = {"train_or_val": 997, "devtest": 1012, "diagnostics_primary": 50, "diagnostics_reverse": 10}
NONE = {"train_or_val": 0}


def _write_cert(root: Path, certificate: str, counts: dict[str, int], version: str, split_manifest: bool) -> None:
    (root / "data/splits").mkdir(parents=True, exist_ok=True)
    cert = {"audit_version": version, "overlaps_found": 0, "certificate": certificate, "counts_checked": counts}
    (root / "data/leakage_audit.json").write_text(json.dumps(cert), encoding="utf-8")
    if split_manifest:
        (root / "data/splits/split_manifest.json").write_text(json.dumps({"dev_ids": ["a"], "devtest_ids": ["b"]}), "utf-8")


@pytest.mark.parametrize(
    ("certificate", "counts", "version", "split_manifest", "stage", "ok"),
    [
        ("PENDING", NONE, "1.0", False, "scaffold", True),
        ("PENDING", NONE, "1.0", True, "final", False),
        ("ZERO_OVERLAP_VERIFIED", NONE, "1.1", False, "scaffold", False),  # a certificate that compared nothing
        ("ZERO_OVERLAP_VERIFIED", FULL, "1.1", True, "final", True),
        ("LEAKAGE_DETECTED", FULL, "1.1", True, "scaffold", False),
        ("ZERO_OVERLAP_VERIFIED", {"train_or_val": 997}, "1.1", True, "final", False),  # only dev compared
        ("ZERO_OVERLAP_VERIFIED", FULL, "1.0", True, "final", False),  # pre-M6 audit format
        ("ZERO_OVERLAP_VERIFIED", FULL, "1.1", False, "final", False),  # no split manifest
    ],
)
def test_leakage_certificate_by_stage(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    certificate: str,
    counts: dict[str, int],
    version: str,
    split_manifest: bool,
    stage: str,
    ok: bool,
) -> None:
    _write_cert(tmp_path, certificate, counts, version, split_manifest)
    mod = _verifier(monkeypatch, tmp_path)
    if ok:
        mod.check_leakage_and_splits(stage)
    else:
        with pytest.raises(SystemExit):
            mod.check_leakage_and_splits(stage)


@pytest.mark.parametrize(("manifest", "stage", "ok"), [(None, "scaffold", True), (None, "final", False),
                                                       ({"files": {}}, "final", False), ("one", "final", True)])
def test_final_stage_needs_a_non_empty_handoff_manifest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, manifest: object, stage: str, ok: bool
) -> None:
    (tmp_path / "results").mkdir()
    if manifest == "one":
        (tmp_path / "results/metrics.csv").write_text("x", encoding="utf-8")
        manifest = {"files": {"results/metrics.csv": hashlib.sha256(b"x").hexdigest()}}
    if manifest is not None:
        (tmp_path / "results/handoff_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    mod = _verifier(monkeypatch, tmp_path)
    if ok:
        mod.check_handoff_manifest(stage)
    else:
        with pytest.raises(SystemExit):
            mod.check_handoff_manifest(stage)


def test_verify_final_stage_passes_with_committed_handoff_manifest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = json.loads((ROOT / "results/handoff_manifest.json").read_text(encoding="utf-8"))["files"]
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/verify_submission.py"), "--stage", "final"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert f"verified {len(listed)} handoff file(s)" in proc.stdout

    # A listed file whose bytes no longer match its hash fails the final stage with a VERIFY FAILED line.
    (tmp_path / "results").mkdir()
    (tmp_path / "results/metrics.csv").write_text("changed", encoding="utf-8")
    tampered = {"files": {"results/metrics.csv": hashlib.sha256(b"original").hexdigest()}}
    (tmp_path / "results/handoff_manifest.json").write_text(json.dumps(tampered), encoding="utf-8")
    mod = _verifier(monkeypatch, tmp_path)
    with pytest.raises(SystemExit) as exc:
        mod.check_handoff_manifest("final")
    assert exc.value.code == 2
    assert "VERIFY FAILED: SHA-256 mismatch for results/metrics.csv" in capsys.readouterr().err


TEMPLATE_HEADER = (
    "slot_id,split_group,item_id,diagnostic_category,intermediate_en,candidate_A_tr,candidate_B_tr,"
    "hop2_en_to_tr_verdict,monolingual_tr_fluency_A_1to5,monolingual_tr_fluency_B_1to5,"
    "overall_blind_verdict,target_lang_ok_A,target_lang_ok_B,notes"
)


def _write_template(root: Path, cell: tuple[int, str, str] | None = None, extra_cell: str | None = None) -> None:
    """Blank 100-row template; `cell` = (row index, column index as str, value) fills one cell."""
    rows = [f"blind_devtest_{i:03d},devtest_60" + "," * 12 for i in range(1, 61)]
    rows += [f"blind_diag_{i:03d},diagnostic_40" + "," * 12 for i in range(1, 41)]
    if cell is not None:
        row, col, value = cell
        parts = rows[row].split(",")
        parts[int(col)] = value
        rows[row] = ",".join(parts)
    if extra_cell is not None:
        rows[0] += "," + extra_cell  # one cell beyond the 14 header columns
    (root / "evals").mkdir(parents=True, exist_ok=True)
    (root / "evals/human_blind_template.csv").write_text("\n".join([TEMPLATE_HEADER, *rows]) + "\n", encoding="utf-8")


def test_human_template_blank_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _write_template(tmp_path)
    _verifier(monkeypatch, tmp_path).check_human_template()


@pytest.mark.parametrize(
    ("row", "col", "value"),
    [(0, "2", "flores_devtest_0001"), (70, "10", "A"), (5, "13", "note"), (3, "5", "text"), (9, "8", "3"), (4, "4", " x ")],
)
def test_human_template_refuses_filled_cell(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, row: int, col: str, value: str) -> None:
    _write_template(tmp_path, (row, col, value))
    with pytest.raises(SystemExit):
        _verifier(monkeypatch, tmp_path).check_human_template()


def test_human_template_whitespace_cell_counts_as_blank(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _write_template(tmp_path, (2, "13", "   "))
    _verifier(monkeypatch, tmp_path).check_human_template()


def test_human_template_blank_extra_cell_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _write_template(tmp_path, extra_cell="")
    _verifier(monkeypatch, tmp_path).check_human_template()


def test_human_template_refuses_filled_extra_cell(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _write_template(tmp_path, extra_cell="stray")
    with pytest.raises(SystemExit):
        _verifier(monkeypatch, tmp_path).check_human_template()


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _repo_with(tmp_path: Path, files: list[str], track: bool) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    for name in files:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n", encoding="utf-8")
        if track:
            _git(root, "add", "-f", name)
    return root


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
@pytest.mark.parametrize("name", ["private/human_blind_annotation.csv", "somewhere/my_blind_key.json", "human_blind_key.json"])
def test_tracked_private_file_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str) -> None:
    root = _repo_with(tmp_path, [name], track=True)
    with pytest.raises(SystemExit):
        _verifier(monkeypatch, root).check_no_tracked_private()


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_untracked_private_file_and_tracked_ordinary_file_pass(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _repo_with(tmp_path, ["private/a.csv", "x_blind_key.json"], track=False)
    (root / "ok.txt").write_text("x\n", encoding="utf-8")
    _git(root, "add", "-f", "ok.txt")
    _verifier(monkeypatch, root).check_no_tracked_private()


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_tracked_private_check_skips_outside_work_tree(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = tmp_path / "plain"
    (root / "private").mkdir(parents=True)
    (root / "private/a.csv").write_text("x\n", encoding="utf-8")
    probe = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, check=False)
    if probe.returncode == 0:
        pytest.skip("temp folder is inside a git work tree")
    _verifier(monkeypatch, root).check_no_tracked_private()


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_main_runs_the_tracked_private_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo_with(tmp_path, ["private/x.csv"], track=True)
    mod = _verifier(monkeypatch, root)
    for name in ("check_required_files", "check_frozen_protocol", "check_forbidden_patterns", "check_diagnostics", "check_human_template", "check_leakage_and_splits"):
        monkeypatch.setattr(mod, name, lambda *a, **k: None)
    monkeypatch.setattr(mod, "check_handoff_manifest", lambda *a, **k: "ok")
    monkeypatch.setattr(sys, "argv", ["verify_submission.py"])
    capsys.readouterr()
    with pytest.raises(SystemExit) as info:
        mod.main()
    assert info.value.code == 2
    assert "private/x.csv" in capsys.readouterr().err
