"""Tests for scripts/run_nim_judge_and_kappa.py.

The 05/06 steps are never executed: in-process tests replace `run_child`; subprocess tests only cover
cases that exit before the judge step.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from human_blind_data import ROOT
from judge_stubs import load_script

SCRIPT = ROOT / "scripts/run_nim_judge_and_kappa.py"
MARKER = "SYNTHETIC-MARKER-7f3a"
SYNTHETIC = b"".join(b'{"id": "syn-%d", "x": "%s"}\n' % (i, MARKER.encode()) for i in range(3))
INPUT_ARG = "in/paired.jsonl"
KAPPA_EXIT = 7


@pytest.fixture
def mod(tmp_path: Path) -> ModuleType:
    module = load_script("run_nim_judge_and_kappa.py")
    module.ROOT = tmp_path
    return module


def run_script(*args: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    pythonpath = str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONPATH": pythonpath, **(extra_env or {})}, timeout=300, check=False,
    )


def make_tree(root: Path) -> None:
    (root / "in").mkdir()
    (root / INPUT_ARG).write_bytes(SYNTHETIC)
    (root / "results").mkdir()
    want = hashlib.sha256(SYNTHETIC).hexdigest()
    (root / "results/human_blind_reconstruction.json").write_text(json.dumps({"inputs": {"paired_sha256": want}}))
    (root / "outputs/judgments/run_old").mkdir(parents=True)


def install_fake(mod: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, new_runs: list[str],
                 judge_code: int = 0) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake(argv: list[str]) -> int:
        calls.append(argv)
        if "scripts/05_run_judges.py" in argv:
            for name in new_runs:
                (tmp_path / "outputs/judgments" / name).mkdir()
            return judge_code
        return KAPPA_EXIT

    monkeypatch.setattr(mod, "run_child", fake)
    return calls


# ---------------------------------------------------------------- real process, exits before 05


def test_missing_input_prints_blocked_line_and_exits_3(tmp_path: Path) -> None:
    missing = str(tmp_path / "nope.jsonl")
    proc = run_script("--input", missing)
    assert proc.returncode == 3
    assert proc.stdout.strip() == f"BLOCKED: judge input {missing} not found; place paired_test_300.jsonl there (docs/open-items.md)"


def test_missing_non_ascii_path_under_ascii_stdout_is_one_friendly_line(tmp_path: Path) -> None:
    proc = run_script("--input", str(tmp_path / "Raşit_missing.jsonl"), extra_env={"PYTHONIOENCODING": "ascii"})
    assert proc.returncode == 3
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].startswith("BLOCKED: judge input ")
    assert "Traceback" not in proc.stdout + proc.stderr


def test_help_under_ascii_stdout_exits_0_without_traceback() -> None:
    proc = run_script("--help", extra_env={"PYTHONIOENCODING": "ascii"})
    assert proc.returncode == 0
    assert "Traceback" not in proc.stdout + proc.stderr


def test_directory_input_is_one_friendly_line_exit_3(tmp_path: Path) -> None:
    proc = run_script("--input", str(tmp_path))
    assert proc.returncode == 3
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].startswith("BLOCKED")
    assert "Traceback" not in proc.stdout + proc.stderr


def test_wrong_hash_exits_4_without_leaking_content(tmp_path: Path) -> None:
    bad = tmp_path / "wrong.jsonl"
    bad.write_bytes(SYNTHETIC)
    got = hashlib.sha256(SYNTHETIC).hexdigest()
    want = json.loads((ROOT / "results/human_blind_reconstruction.json").read_text(encoding="utf-8"))["inputs"]["paired_sha256"]
    proc = run_script("--input", str(bad))
    assert proc.returncode == 4
    assert f"BLOCKED: sha256 {got} != locked paired_sha256 {want}" in proc.stdout
    assert MARKER not in proc.stdout and MARKER not in proc.stderr


# ---------------------------------------------------------------- argv builders


@pytest.mark.parametrize("dry_run", [False, True])
def test_judge_argv_is_exact(mod: ModuleType, dry_run: bool) -> None:
    expected = [sys.executable, "scripts/05_run_judges.py", "--judges", "nim_judge", "--prompt-version", "v1",
                "--input", "some/in.jsonl", "--output-dir", "outputs/judgments"]
    assert mod.judge_argv("some/in.jsonl", dry_run) == (expected + ["--dry-run"] if dry_run else expected)


def test_kappa_argv_is_exact(mod: ModuleType) -> None:
    assert mod.kappa_argv("outputs/judgments/run_x") == [
        sys.executable, "scripts/06_compute_kappa.py", "--judgments-dir", "outputs/judgments/run_x",
        "--expected-ids", "data/splits/test_300.ids.jsonl"]


# ---------------------------------------------------------------- main, children faked


def test_happy_path_runs_judge_then_kappa_and_returns_kappa_code(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--input", INPUT_ARG]) == KAPPA_EXIT
    assert calls == [mod.judge_argv(INPUT_ARG, False), mod.kappa_argv("outputs/judgments/run_new")]
    out = capsys.readouterr().out
    assert f"Judge input: 3 lines, sha256 {hashlib.sha256(SYNTHETIC).hexdigest()}" in out.splitlines()
    assert MARKER not in out


def test_judge_failure_code_is_returned_and_kappa_not_run(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"], judge_code=2)
    assert mod.main(["--input", INPUT_ARG]) == 2
    assert len(calls) == 1


@pytest.mark.parametrize("new_runs", [[], ["run_a", "run_b"]], ids=["none", "two"])
def test_unidentifiable_run_dir_exits_5_and_skips_kappa(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_runs: list[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, new_runs)
    assert mod.main(["--input", INPUT_ARG]) == 5
    assert len(calls) == 1


def test_dry_run_passes_flag_to_judge_and_skips_kappa(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--input", INPUT_ARG, "--dry-run"]) == 0
    assert len(calls) == 1 and calls[0][-1] == "--dry-run"
    assert "skipped" in capsys.readouterr().out


def test_missing_lock_file_exits_4_without_running_children(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    (tmp_path / "results/human_blind_reconstruction.json").unlink()
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--input", INPUT_ARG]) == 4
    assert calls == []
    assert capsys.readouterr().out.startswith("BLOCKED:")


def test_run_child_uses_repo_root_as_working_directory(mod: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(argv: list[str], **kwargs: object) -> SimpleNamespace:
        seen.update(kwargs)
        return SimpleNamespace(returncode=9)

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.run_child(["x"]) == 9
    assert seen["cwd"] == mod.ROOT
