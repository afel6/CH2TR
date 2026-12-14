"""Recompute scripts (judge kappa, Jev run metadata, NTREX-128 scores) and the addendum hash lock, on committed files."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest
from judge_stubs import load_script

ROOT = Path(__file__).resolve().parents[1]
JEV_EXPORT = "results/judgments_safe/run_20261214T074301Z.json"
# Reported human-vs-judge kappa (FLORES+ devtest, n = 60) and the judge-REVIEW-excluded sensitivity values.
EXPECTED = {"kimi": (0.2749, 0.4749, 39), "minimax": (0.2199, 0.299, 47), "jev": (0.2031, 0.3105, 45)}


@pytest.fixture(scope="module")
def kappa_mod() -> ModuleType:
    return load_script("recompute_kappa.py")


@pytest.fixture(scope="module")
def meta_mod() -> ModuleType:
    return load_script("make_jev_run_metadata.py")


def _copy_inputs(mod: ModuleType, dst: Path) -> None:
    rels = [mod.HUMAN_LABELS, "configs/judges.yaml", "results/exploratory_judges/jev/usage.jsonl",
            "results/exploratory_judges/jev/run_metadata.json"]
    for _, run_id, report in mod.RUNS:
        rels += [f"results/judgments_safe/{run_id}.json", report]
    for rel in rels:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst / rel)


def test_every_committed_kappa_recomputes_from_safe_exports(kappa_mod: ModuleType) -> None:
    summary = kappa_mod.run(ROOT)
    by_judge = {r["judge"]: r for r in summary["runs"]}
    assert sorted(by_judge) == sorted(EXPECTED)
    for judge, (kappa, sens_kappa, sens_n) in EXPECTED.items():
        r = by_judge[judge]
        assert r["matches_committed_report"], r["differences"]
        assert r["human_vs_judge_devtest"]["n"] == 60
        assert r["human_vs_judge_devtest"]["kappa"] == kappa
        assert r["sensitivity_judge_review_excluded"]["kappa"] == sens_kappa
        assert r["sensitivity_judge_review_excluded"]["n"] == sens_n
    assert by_judge["jev"]["human_vs_judge_devtest"]["ci95"] == [0.0268, 0.3795]


def test_committed_recompute_file_is_current(kappa_mod: ModuleType) -> None:
    committed = json.loads((ROOT / kappa_mod.DEFAULT_OUT).read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(kappa_mod.run(ROOT)))


def test_a_changed_verdict_is_reported_as_a_mismatch(kappa_mod: ModuleType, tmp_path: Path,
                                                     capsys: pytest.CaptureFixture[str]) -> None:
    _copy_inputs(kappa_mod, tmp_path)
    export = json.loads((tmp_path / JEV_EXPORT).read_text(encoding="utf-8"))
    row = next(r for r in export["rounds"]["round1_jev_judge"] if r["id"].startswith("flores_devtest"))
    flip = {"A": ("B", "PIVOT"), "B": ("A", "DIRECT")}.get(row["verdict"], ("A", "DIRECT"))
    row["verdict"], row["verdict_system"] = flip
    (tmp_path / JEV_EXPORT).write_text(json.dumps(export), encoding="utf-8")
    assert kappa_mod.main(["--root", str(tmp_path)]) == 1
    assert "jev" in capsys.readouterr().out.split("MISMATCH")[0].splitlines()[-1]


def test_labels_that_differ_from_the_run_lock_are_refused(kappa_mod: ModuleType, tmp_path: Path) -> None:
    _copy_inputs(kappa_mod, tmp_path)
    labels = tmp_path / kappa_mod.HUMAN_LABELS
    labels.write_bytes(labels.read_bytes() + b"\n")
    assert kappa_mod.main(["--root", str(tmp_path)]) == 2


def test_review_excluded_drops_only_judge_review_columns(kappa_mod: ModuleType) -> None:
    confusion = {"DIRECT": {"DIRECT": 3, "PIVOT": 1, "TIE": 0, "REVIEW": 5},
                 "PIVOT": {"DIRECT": 1, "PIVOT": 3, "TIE": 0, "REVIEW": 5},
                 "TIE": {"DIRECT": 0, "PIVOT": 0, "TIE": 0, "REVIEW": 0},
                 "REVIEW": {"DIRECT": 0, "PIVOT": 0, "TIE": 0, "REVIEW": 0}}
    out = kappa_mod.review_excluded(confusion)
    assert out["n"] == 8
    assert out["po"] == 0.75
    assert out["kappa"] == 0.5  # po 0.75, pe 0.5


def test_jev_run_metadata_rebuilds_byte_for_byte(meta_mod: ModuleType) -> None:
    assert meta_mod.main(["--check"]) == 0


def test_jev_run_metadata_check_fails_on_changed_usage(meta_mod: ModuleType, kappa_mod: ModuleType,
                                                       tmp_path: Path) -> None:
    _copy_inputs(kappa_mod, tmp_path)
    usage = tmp_path / "results/exploratory_judges/jev/usage.jsonl"
    rows = [json.loads(line) for line in usage.read_text(encoding="utf-8").splitlines()]
    rows[0]["input_tokens"] += 1
    usage.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert meta_mod.main(["--root", str(tmp_path), "--check"]) == 1


def test_jev_run_metadata_check_is_byte_exact(meta_mod: ModuleType, kappa_mod: ModuleType, tmp_path: Path) -> None:
    _copy_inputs(kappa_mod, tmp_path)
    assert meta_mod.main(["--root", str(tmp_path), "--check"]) == 0
    target = tmp_path / meta_mod.OUT
    target.write_bytes(target.read_bytes().replace(b"\n", b"\r\n"))  # same text, CRLF line endings
    assert meta_mod.main(["--root", str(tmp_path), "--check"]) == 1


def test_jev_run_metadata_missing_input_exits_2(meta_mod: ModuleType, kappa_mod: ModuleType, tmp_path: Path,
                                               capsys: pytest.CaptureFixture[str]) -> None:
    _copy_inputs(kappa_mod, tmp_path)
    (tmp_path / "results/exploratory_judges/jev/usage.jsonl").unlink()
    assert meta_mod.main(["--root", str(tmp_path), "--check"]) == 2
    assert "usage.jsonl" in capsys.readouterr().err


def test_addendum_manifest_hashes_hold_and_a_changed_file_fails(monkeypatch: pytest.MonkeyPatch,
                                                                tmp_path: Path) -> None:
    mod = load_script("verify_submission.py")
    listed = json.loads((ROOT / "results/addendum_manifest.json").read_text(encoding="utf-8"))["files"]
    assert JEV_EXPORT in listed
    assert mod.check_addendum_manifest() == f"; verified {len(listed)} post-deadline addendum file(s)"

    (tmp_path / "results").mkdir()
    (tmp_path / "results/x.json").write_text("changed", encoding="utf-8")
    manifest = {"files": {"results/x.json": hashlib.sha256(b"original").hexdigest()}}
    (tmp_path / "results/addendum_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    with pytest.raises(SystemExit) as exc:
        mod.check_addendum_manifest()
    assert exc.value.code == 2


@pytest.fixture(scope="module")
def ntrex_mod() -> ModuleType:
    return load_script("recompute_ntrex_metrics.py")


def test_ntrex_predictions_rescore_to_the_committed_table(ntrex_mod: ModuleType) -> None:
    summary = ntrex_mod.run(ROOT, with_bootstrap=sys.version_info[:2] == ntrex_mod.SCORING_PYTHON)
    assert summary["matches_committed"], summary["mismatches"]
    scores = {s: (v["bleu"], v["chrf_pp"]) for s, v in summary["scores"].items()}
    assert scores == {"m2m100_direct": (8.2834, 36.2811), "m2m100_pivot": (7.6406, 35.1655),
                      "opus_pivot": (10.4813, 38.8754)}
    assert all(v["n"] == 1997 for v in summary["scores"].values())


def test_ntrex_prediction_that_differs_from_the_manifest_hash_is_refused(ntrex_mod: ModuleType,
                                                                          tmp_path: Path) -> None:
    rels = [ntrex_mod.MANIFEST, ntrex_mod.REFERENCES, ntrex_mod.METRICS_CSV, ntrex_mod.BOOTSTRAP_JSON]
    rels += [ntrex_mod.PREDICTIONS.format(system=s) for s in ntrex_mod.SYSTEMS]
    for rel in rels:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, tmp_path / rel)
    pred = tmp_path / ntrex_mod.PREDICTIONS.format(system="opus_pivot")
    pred.write_bytes(pred.read_bytes() + b"\n")
    assert ntrex_mod.main(["--root", str(tmp_path)]) == 2


@pytest.mark.parametrize("missing", ["MANIFEST", "METRICS_CSV", "BOOTSTRAP_JSON"])
def test_ntrex_missing_committed_input_exits_2(ntrex_mod: ModuleType, tmp_path: Path, missing: str,
                                               monkeypatch: pytest.MonkeyPatch,
                                               capsys: pytest.CaptureFixture[str]) -> None:
    rels = [ntrex_mod.MANIFEST, ntrex_mod.REFERENCES, ntrex_mod.METRICS_CSV, ntrex_mod.BOOTSTRAP_JSON]
    rels += [ntrex_mod.PREDICTIONS.format(system=s) for s in ntrex_mod.SYSTEMS]
    for rel in rels:
        if rel != getattr(ntrex_mod, missing):
            (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, tmp_path / rel)
    # the bootstrap file is read only on the scoring Python; force that path so every case reaches its read
    real_run = ntrex_mod.run
    monkeypatch.setattr(ntrex_mod, "run", lambda root, with_bootstrap: real_run(root, with_bootstrap=True))
    assert ntrex_mod.main(["--root", str(tmp_path)]) == 2
    assert f"missing file: {getattr(ntrex_mod, missing)}" in capsys.readouterr().err
