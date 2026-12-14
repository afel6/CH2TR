"""Tests for scripts/run_nim_judge_and_kappa.py. SYNTHETIC data only.

The 05/06 steps are never executed: in-process tests replace `run_child`; subprocess tests only cover
cases that exit before the judge step.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from human_blind_data import ROOT
from judge_stubs import load_script

from ch2tr.utils.hashing import sha256_text, write_jsonl

SCRIPT = ROOT / "scripts/run_nim_judge_and_kappa.py"
MARKER = "SYNTHETIC-MARKER-7f3a"
SYNTHETIC = b"".join(b'{"id": "syn-%d", "x": "%s"}\n' % (i, MARKER.encode()) for i in range(3))
PAIRS_ARG = "in/paired.jsonl"
SOURCES_FILE = "data/raw/test_300.jsonl"
JUDGE_INPUT_FILE = "outputs/judgments/judge_input_test_300.jsonl"
KAPPA_EXIT = 7
IDS = ["syn-0", "syn-1", "syn-2"]
PAIRS = [{"id": i, "direct_tr": f"SYN-DIRECT-{i}", "pivot_tr": f"SYN-PIVOT-{i}", "intermediate_en": f"SYN-EN-{i}",
          "direct_system": "sysd", "pivot_system": "sysp", "num_beams": 4} for i in IDS]
SOURCES = [{"id": i, "source_zh": f"SYN-SRC-{i}", "reference_tr": f"SYN-REF-{i}"} for i in IDS]
TEXTS = [r[k] for r in PAIRS for k in ("direct_tr", "pivot_tr", "intermediate_en")] + [
    r[k] for r in SOURCES for k in ("source_zh", "reference_tr")]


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


def make_tree(root: Path, pairs: list[dict[str, Any]] = PAIRS, sources: list[dict[str, Any]] = SOURCES,
              split_ids: list[str] = IDS) -> None:
    """Locked pairs, sources and an ids file whose hashes are those of the unchanged SOURCES."""
    data = "".join(json.dumps(r) + "\n" for r in pairs).encode("utf-8")
    (root / "in").mkdir()
    (root / PAIRS_ARG).write_bytes(data)
    (root / "results").mkdir()
    lock = {"inputs": {"paired_sha256": hashlib.sha256(data).hexdigest()}}
    (root / "results/human_blind_reconstruction.json").write_text(json.dumps(lock))
    write_jsonl(root / SOURCES_FILE, sources)
    frozen = {s["id"]: s for s in SOURCES}
    write_jsonl(root / "data/splits/test_300.ids.jsonl", [
        {"id": i, "split": "devtest", "sha256_src": sha256_text(frozen[i]["source_zh"]),
         "sha256_ref": sha256_text(frozen[i]["reference_tr"])} for i in split_ids])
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


def assert_blocked_before_children(mod: ModuleType, root: Path, calls: list[list[str]], code: int,
                                   capsys: pytest.CaptureFixture[str], *args: str) -> str:
    """main exits with `code`, runs no child, writes no judge input and prints none of the synthetic text."""
    assert mod.main(["--pairs", PAIRS_ARG, *args]) == code
    assert calls == []
    assert not (root / JUDGE_INPUT_FILE).exists()
    captured = capsys.readouterr()
    assert not any(t in captured.out + captured.err for t in TEXTS)
    return captured.out


# ---------------------------------------------------------------- real process, exits before 05


def test_missing_pairs_prints_blocked_line_and_exits_3(tmp_path: Path) -> None:
    missing = str(tmp_path / "nope.jsonl")
    proc = run_script("--pairs", missing)
    assert proc.returncode == 3
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].startswith("BLOCKED") and missing in lines[0]


def test_missing_non_ascii_path_under_ascii_stdout_is_one_friendly_line(tmp_path: Path) -> None:
    proc = run_script("--pairs", str(tmp_path / "Raşit_missing.jsonl"), extra_env={"PYTHONIOENCODING": "ascii"})
    assert proc.returncode == 3
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].startswith("BLOCKED: pairs file ")
    assert "Traceback" not in proc.stdout + proc.stderr


def test_help_under_ascii_stdout_exits_0_without_traceback() -> None:
    proc = run_script("--help", extra_env={"PYTHONIOENCODING": "ascii"})
    assert proc.returncode == 0
    assert "Traceback" not in proc.stdout + proc.stderr


def test_directory_pairs_is_one_friendly_line_exit_3(tmp_path: Path) -> None:
    proc = run_script("--pairs", str(tmp_path))
    assert proc.returncode == 3
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].startswith("BLOCKED")
    assert "Traceback" not in proc.stdout + proc.stderr


def test_wrong_hash_exits_4_without_leaking_content(tmp_path: Path) -> None:
    bad = tmp_path / "wrong.jsonl"
    bad.write_bytes(SYNTHETIC)
    got = hashlib.sha256(SYNTHETIC).hexdigest()
    want = json.loads((ROOT / "results/human_blind_reconstruction.json").read_text(encoding="utf-8"))["inputs"]["paired_sha256"]
    proc = run_script("--pairs", str(bad))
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


# ---------------------------------------------------------------- sources check, children faked


def test_missing_sources_exits_3_naming_file_and_owners(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    (tmp_path / SOURCES_FILE).unlink()
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 3, capsys)
    blocked = [ln for ln in out.splitlines() if ln.startswith("BLOCKED")]
    assert len(blocked) == 1
    assert all(s in blocked[0] for s in (SOURCES_FILE, "Omar", "Almutesim", "docs/open-items.md"))


def test_sources_directory_exits_3(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert_blocked_before_children(mod, tmp_path, calls, 3, capsys, "--sources", "data/raw")


def test_changed_reference_exits_4_without_text(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    changed = [*SOURCES[:2], {**SOURCES[2], "reference_tr": "SYN-REF-syn-2 changed"}]
    make_tree(tmp_path, sources=changed)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)
    assert "SYN-REF-syn-2 changed" not in out


def test_changed_source_exits_4(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path, sources=[{**SOURCES[0], "source_zh": "SYN-SRC-other"}, *SOURCES[1:]])
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)


def test_sources_lacking_a_listed_id_exits_4(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path, sources=SOURCES[:2])
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)


def test_sources_with_an_id_the_ids_file_lacks_exits_4(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    extra = {"id": "syn-extra", "source_zh": "SYN-SRC-extra", "reference_tr": "SYN-REF-extra"}
    make_tree(tmp_path, sources=[*SOURCES, extra])
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)
    assert extra["source_zh"] not in out and extra["reference_tr"] not in out


def test_pairs_id_absent_from_sources_and_ids_file_exits_4(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path, sources=SOURCES[:2], split_ids=IDS[:2])
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)


def test_sources_line_not_json_exits_4(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    with open(tmp_path / SOURCES_FILE, "a", encoding="utf-8") as f:
        f.write("not json\n")
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)


def test_pairs_line_not_json_exits_4(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    data = (tmp_path / PAIRS_ARG).read_bytes() + b"not json\n"
    (tmp_path / PAIRS_ARG).write_bytes(data)
    lock = {"inputs": {"paired_sha256": hashlib.sha256(data).hexdigest()}}
    (tmp_path / "results/human_blind_reconstruction.json").write_text(json.dumps(lock))
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert_blocked_before_children(mod, tmp_path, calls, 4, capsys)


def fail_write(path: Path, data: bytes) -> None:
    raise OSError(errno.ENOSPC, "No space left on device")


@pytest.mark.parametrize("failure", ["write", "mkdir"])
def test_judge_input_write_failure_is_one_friendly_line_exit_3(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        failure: str) -> None:
    make_tree(tmp_path)
    if failure == "write":
        monkeypatch.setattr(mod, "_atomic_write", fail_write)
    else:  # outputs/judgments is a file, so creating the directory fails
        shutil.rmtree(tmp_path / "outputs/judgments")
        (tmp_path / "outputs/judgments").write_bytes(b"")
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 3, capsys)
    blocked = [ln for ln in out.splitlines() if ln.startswith("BLOCKED")]
    prefix = f"BLOCKED: cannot write {JUDGE_INPUT_FILE}: "
    assert len(blocked) == 1 and blocked[0].startswith(prefix) and len(blocked[0]) > len(prefix)
    if failure == "write":
        assert blocked[0] == prefix + "No space left on device"


# ---------------------------------------------------------------- main, children faked


def test_happy_path_joins_then_runs_judge_on_joined_file_then_kappa(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    seen: list[list[dict[str, Any]]] = []
    fake = mod.run_child

    def reading_fake(argv: list[str]) -> int:
        if "scripts/05_run_judges.py" in argv:
            text = (tmp_path / JUDGE_INPUT_FILE).read_text(encoding="utf-8")
            seen.append([json.loads(line) for line in text.splitlines()])
        return fake(argv)

    monkeypatch.setattr(mod, "run_child", reading_fake)
    assert mod.main(["--pairs", PAIRS_ARG]) == KAPPA_EXIT
    by_id = {s["id"]: s for s in SOURCES}
    expected = [{**p, "source_zh": by_id[p["id"]]["source_zh"], "reference_tr": by_id[p["id"]]["reference_tr"]}
                for p in PAIRS]
    assert len(seen) == 1 and sorted(seen[0], key=lambda r: r["id"]) == expected
    judge = calls[0]
    assert judge[judge.index("--input") + 1] == "outputs/judgments/judge_input_test_300.jsonl"
    assert not any(PAIRS_ARG in a for a in judge)
    assert calls[1] == mod.kappa_argv("outputs/judgments/run_new")
    out = capsys.readouterr().out
    written = (tmp_path / JUDGE_INPUT_FILE).read_bytes()
    assert any(f"{len(IDS)} lines" in ln and hashlib.sha256(written).hexdigest() in ln for ln in out.splitlines())
    assert not any(t in out for t in TEXTS)


def test_judge_failure_code_is_returned_and_kappa_not_run(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"], judge_code=2)
    assert mod.main(["--pairs", PAIRS_ARG]) == 2
    assert len(calls) == 1


@pytest.mark.parametrize("new_runs", [[], ["run_a", "run_b"]], ids=["none", "two"])
def test_unidentifiable_run_dir_exits_5_and_skips_kappa(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_runs: list[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, new_runs)
    assert mod.main(["--pairs", PAIRS_ARG]) == 5
    assert len(calls) == 1


def test_dry_run_passes_flag_to_judge_and_skips_kappa(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--pairs", PAIRS_ARG, "--dry-run"]) == 0
    assert calls == [mod.judge_argv("outputs/judgments/judge_input_test_300.jsonl", True)]
    assert "skipped" in capsys.readouterr().out


def test_workers_is_passed_to_judge_argv(mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--pairs", PAIRS_ARG, "--workers", "8"]) == KAPPA_EXIT
    judge_call = calls[0]
    assert judge_call[judge_call.index("--workers") + 1] == "8"
    assert judge_call[:-2] == mod.judge_argv("outputs/judgments/judge_input_test_300.jsonl", False)


def test_missing_lock_file_exits_4_without_running_children(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    (tmp_path / "results/human_blind_reconstruction.json").unlink()
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert assert_blocked_before_children(mod, tmp_path, calls, 4, capsys).startswith("BLOCKED:")


def test_run_child_uses_repo_root_as_working_directory(mod: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(argv: list[str], **kwargs: object) -> SimpleNamespace:
        seen.update(kwargs)
        return SimpleNamespace(returncode=9)

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.run_child(["x"]) == 9
    assert seen["cwd"] == mod.ROOT


# ---------------------------------------------------------------- batch options and ids subset

IDS_ARG = "in/subset.ids.jsonl"
SPLIT_IDS_ARG = "data/splits/test_300.ids.jsonl"


def write_ids(root: Path, text: str, name: str = IDS_ARG) -> None:
    (root / name).write_bytes(text.encode("utf-8"))


def blocked_lines(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if ln.startswith("BLOCKED")]


@pytest.mark.parametrize("dry_run", [False, True])
def test_judge_argv_with_batch_options_is_exact(mod: ModuleType, dry_run: bool) -> None:
    expected = [sys.executable, "scripts/05_run_judges.py", "--judges", "nim_judge",
                "--prompt-version", "v1-batch-terse", "--input", "some/in.jsonl", "--output-dir", "outputs/judgments",
                "--workers", "10", "--batch-size", "5", "--max-rpm", "6"]
    got = mod.judge_argv("some/in.jsonl", dry_run, workers=10, prompt_version="v1-batch-terse",
                         batch_size=5, max_rpm=6.0)
    assert got == (expected + ["--dry-run"] if dry_run else expected)


def test_judge_argv_prints_fractional_max_rpm_without_padding(mod: ModuleType) -> None:
    argv = mod.judge_argv("some/in.jsonl", False, max_rpm=12.5)
    assert argv[argv.index("--max-rpm") + 1] == "12.5"


def test_kappa_argv_uses_given_expected_ids(mod: ModuleType) -> None:
    assert mod.kappa_argv("outputs/judgments/run_x", "x.jsonl") == [
        sys.executable, "scripts/06_compute_kappa.py", "--judgments-dir", "outputs/judgments/run_x",
        "--expected-ids", "x.jsonl"]


def test_batch_options_reach_the_judge_call(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--pairs", PAIRS_ARG, "--prompt-version", "v1-batch", "--batch-size", "4",
                     "--max-rpm", "30"]) == KAPPA_EXIT
    judge = calls[0]
    assert judge[judge.index("--prompt-version") + 1] == "v1-batch"
    assert judge[judge.index("--batch-size") + 1] == "4"
    assert judge[judge.index("--max-rpm") + 1] == "30"


def test_default_judge_call_has_prompt_v1_and_no_batch_or_rate_flags(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--pairs", PAIRS_ARG]) == KAPPA_EXIT
    judge = calls[0]
    assert judge[judge.index("--prompt-version") + 1] == "v1"
    assert "--batch-size" not in judge and "--max-rpm" not in judge
    assert calls[1] == mod.kappa_argv("outputs/judgments/run_new")


def test_unknown_prompt_version_exits_2_without_children(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    with pytest.raises(SystemExit) as info:
        mod.main(["--pairs", PAIRS_ARG, "--prompt-version", "v2"])
    assert info.value.code == 2
    assert calls == []


def test_ids_file_limits_judge_input_to_listed_ids_in_pairs_order(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    write_ids(tmp_path, json.dumps({"id": "syn-2"}) + "\n\n" + json.dumps({"id": "syn-0"}) + "\n")
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--pairs", PAIRS_ARG, "--ids", IDS_ARG]) == KAPPA_EXIT
    rows = [json.loads(ln) for ln in (tmp_path / JUDGE_INPUT_FILE).read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["syn-0", "syn-2"]
    assert calls[1] == mod.kappa_argv("outputs/judgments/run_new", IDS_ARG)
    assert calls[1][calls[1].index("--expected-ids") + 1] == IDS_ARG


def test_ids_file_with_extra_keys_is_accepted(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    assert mod.main(["--pairs", PAIRS_ARG, "--ids", SPLIT_IDS_ARG]) == KAPPA_EXIT
    rows = [json.loads(ln) for ln in (tmp_path / JUDGE_INPUT_FILE).read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == IDS
    assert calls[1] == mod.kappa_argv("outputs/judgments/run_new", SPLIT_IDS_ARG)


def test_missing_ids_file_exits_3_with_one_blocked_line(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 3, capsys, "--ids", IDS_ARG)
    lines = blocked_lines(out)
    assert len(lines) == 1 and lines[0].startswith("BLOCKED: ids file") and IDS_ARG in lines[0]


def test_ids_path_that_is_a_directory_exits_3(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    make_tree(tmp_path)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 3, capsys, "--ids", "data/splits")
    assert len(blocked_lines(out)) == 1


@pytest.mark.parametrize("content", [
    json.dumps({"id": "syn-0"}) + "\n" + json.dumps({"id": "syn-unknown"}) + "\n",
    json.dumps({"id": "syn-0"}) + "\n" + json.dumps({"name": "syn-1"}) + "\n",
    json.dumps({"id": "syn-0"}) + "\n" + json.dumps({"id": 7}) + "\n",
    json.dumps({"id": "syn-0"}) + "\nnot json\n",
    json.dumps({"id": "syn-0"}) + "\n[1, 2]\n",
], ids=["unknown-id", "missing-id", "non-string-id", "not-json", "not-an-object"])
def test_invalid_ids_file_exits_4_before_children(
        mod: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        content: str) -> None:
    make_tree(tmp_path)
    write_ids(tmp_path, content)
    calls = install_fake(mod, monkeypatch, tmp_path, ["run_new"])
    out = assert_blocked_before_children(mod, tmp_path, calls, 4, capsys, "--ids", IDS_ARG)
    assert len(blocked_lines(out)) == 1
