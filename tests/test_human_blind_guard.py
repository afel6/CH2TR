"""Human blind label tool: path guard for the key and annotation CSV locations (synthetic data only)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import ModuleType

import pytest
from human_blind_data import HAS_GIT, ROOT, Env, build_args, ok, read_csv, refuse, write_csv

GIT_MISSING = "ch2tr-no-such-git"



def has_git_ancestor(path: Path) -> bool:
    return any((p / ".git").exists() for p in [path, *path.parents])


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    if not HAS_GIT:
        pytest.skip("git not installed")
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True, capture_output=True)
    (root / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    return root


@pytest.mark.parametrize("which", ["key", "sheet"])
def test_path_in_repo_and_not_ignored_is_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, repo: Path, which: str
) -> None:
    setattr(env, which, repo / "tracked_area/deep" / ("key.json" if which == "key" else "a.csv"))
    refuse(cli, capsys, build_args(env))
    assert not (repo / "tracked_area").exists()
    assert not env.key.exists() and not env.sheet.exists()


def test_ignored_path_in_repo_is_allowed(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, repo: Path) -> None:
    env.key = repo / "ignored/key/key.json"
    env.sheet = repo / "ignored/csv/a.csv"
    ok(cli, capsys, build_args(env))
    assert env.key.is_file() and env.sheet.is_file()


@pytest.mark.skipif(not HAS_GIT, reason="git not installed")
def test_path_outside_any_repo_is_allowed(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path) -> None:
    probe = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "--show-toplevel"], capture_output=True, check=False)
    if probe.returncode == 0:
        pytest.skip("temp folder is inside a git work tree")
    ok(cli, capsys, build_args(env))
    assert env.key.is_file() and env.sheet.is_file()


def test_missing_git_with_dot_git_ancestor_is_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "fake/.git").mkdir(parents=True)
    (tmp_path / "fake/.gitignore").write_text("ignored/\n", encoding="utf-8")  # ignored, still refused: git cannot confirm it
    env.key = tmp_path / "fake/ignored/key/key.json"
    env.sheet = tmp_path / "fake/ignored/csv/a.csv"
    monkeypatch.setattr(cli, "GIT", GIT_MISSING)
    refuse(cli, capsys, build_args(env))
    assert not env.key.exists() and not env.sheet.exists()


def test_missing_git_without_dot_git_ancestor_is_allowed(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if has_git_ancestor(tmp_path):
        pytest.skip("temp folder sits under a .git folder")
    monkeypatch.setattr(cli, "GIT", GIT_MISSING)
    ok(cli, capsys, build_args(env))
    assert env.key.is_file() and env.sheet.is_file()


def test_key_and_sheet_in_one_directory_are_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    env.sheet = env.key.parent / "annotation.csv"
    refuse(cli, capsys, build_args(env))
    assert not env.key.exists() and not env.sheet.exists()


def repo_with_root_rules(repo: Path) -> Path:
    for name in (".gitignore", ".gitattributes"):
        shutil.copy(ROOT / name, repo / name)
    return repo


@pytest.mark.parametrize(
    ("path", "ignored"),
    [("private/human_blind_annotation.csv", True), ("anywhere/x_blind_key.json", True), ("evals/human_blind_labels.jsonl", False)],
)
def test_repo_ignore_rules(repo: Path, path: str, ignored: bool) -> None:
    repo_with_root_rules(repo)
    proc = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", path], capture_output=True, check=False)
    assert (proc.returncode == 0) is ignored


def test_repo_keeps_label_files_binary_safe(repo: Path) -> None:
    repo_with_root_rules(repo)
    paths = ["evals/human_blind_labels.jsonl", "results/human_blind_labels.sha256"]
    out = subprocess.run(["git", "-C", str(repo), "check-attr", "text", "--", *paths], capture_output=True, text=True, check=True).stdout
    lines = out.splitlines()
    assert len(lines) == 2 and all(line.endswith(": text: unset") for line in lines)


def test_git_check_ignore_that_cannot_run_refuses(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = cli._git

    def flaky(folder: Path, *args: str) -> object:
        if "check-ignore" in args:
            raise OSError("git vanished")
        return real(folder, *args)

    monkeypatch.setattr(cli, "_git", flaky)
    env.key = repo / "ignored/key/key.json"
    env.sheet = repo / "ignored/csv/a.csv"
    refuse(cli, capsys, build_args(env))
    assert not (repo / "ignored").exists()


DUBIOUS = "fatal: detected dubious ownership in repository at 'X'\n"


def outside_git(path: Path) -> None:
    if not HAS_GIT:
        pytest.skip("git not installed")
    probe = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, check=False)
    if probe.returncode == 0 or has_git_ancestor(path):
        pytest.skip("temp folder is inside a git work tree")


def fake_git(monkeypatch: pytest.MonkeyPatch, cli: ModuleType, top: Path, rev: tuple[int, str], ignore: int = 0) -> None:
    def run(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
        argv = ["git", "-C", str(folder), *args]
        if "rev-parse" in args:
            return subprocess.CompletedProcess(argv, rev[0], f"{top}\n" if rev[0] == 0 else "", "" if rev[0] == 0 else rev[1])
        assert "check-ignore" in args
        return subprocess.CompletedProcess(argv, ignore, "", "")

    monkeypatch.setattr(cli, "_git", run)


def assert_nothing_created(env: Env) -> None:
    assert not env.key.exists() and not env.sheet.exists()
    assert not env.key.parent.exists() and not env.sheet.parent.exists()


def filled_copy(src: Path, dst: Path) -> None:
    lines = src.read_bytes().decode("utf-8-sig").splitlines()
    delimiter = ";" if lines[0].count(";") > lines[0].count(",") else ","
    header, rows, _ = read_csv(src)
    out = []
    for row in rows:
        same = row["candidate_A_tr"].strip() == row["candidate_B_tr"].strip()
        out.append(dict(row, overall_blind_verdict="TIE" if same else "A"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    write_csv(dst, header, out, delimiter)


@pytest.mark.parametrize("option", ["--key-out", "--annotation-out"])
def test_tilde_in_output_option_expands_to_home(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, option: str
) -> None:
    outside_git(tmp_path)
    home, cwd = tmp_path / "home", tmp_path / "cwd"
    home.mkdir()
    cwd.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(cwd)
    target = "~/keys/human_blind_key.json" if option == "--key-out" else "~/send/annotation.csv"
    args = build_args(env)
    args[args.index(option) + 1] = target
    ok(cli, capsys, args)
    assert (home / target[2:]).is_file()
    assert list(cwd.rglob("*")) == []


def test_tilde_in_check_annotations_expands_to_home(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside_git(tmp_path)
    ok(cli, capsys, build_args(env))
    home, cwd = tmp_path / "home", tmp_path / "cwd"
    cwd.mkdir()
    filled_copy(env.sheet, home / "filled.csv")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(cwd)
    ok(cli, capsys, ["check", "--annotations", "~/filled.csv"])


@pytest.mark.parametrize("key_deeper", [True, False])
def test_key_folder_containing_or_inside_sheet_folder_is_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, key_deeper: bool
) -> None:
    outside_git(tmp_path)
    private = tmp_path / "out/private"
    deep, shallow = private / "keys", private
    env.key, env.sheet = (deep / "key.json", shallow / "a.csv") if key_deeper else (shallow / "key.json", deep / "a.csv")
    refuse(cli, capsys, build_args(env))
    assert not private.exists()


def test_git_failure_on_rev_parse_names_exit_code(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_git(monkeypatch, cli, env.root, (128, DUBIOUS))
    err = refuse(cli, capsys, build_args(env))
    assert "git could not inspect" in err and "(exit 128)" in err
    assert_nothing_created(env)


def test_rev_parse_other_exit_code_is_named(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_git(monkeypatch, cli, env.root, (3, "fatal: boom\n"))
    err = refuse(cli, capsys, build_args(env))
    assert "git could not inspect" in err and "(exit 3)" in err
    assert_nothing_created(env)


def test_check_ignore_exit_1_says_not_git_ignored(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_git(monkeypatch, cli, env.root.resolve(), (0, ""), ignore=1)
    err = refuse(cli, capsys, build_args(env))
    assert "not git-ignored" in err
    assert_nothing_created(env)


def test_check_ignore_exit_128_says_git_could_not_inspect(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_git(monkeypatch, cli, env.root.resolve(), (0, ""), ignore=128)
    err = refuse(cli, capsys, build_args(env))
    assert "git could not inspect" in err and "not git-ignored" not in err
    assert_nothing_created(env)


def test_dot_git_file_in_ancestor_with_git_missing_is_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "wt").mkdir()
    (tmp_path / "wt/.git").write_text("gitdir: x\n", encoding="utf-8")
    env.key = tmp_path / "wt/keys/key.json"
    env.sheet = tmp_path / "wt/send/a.csv"
    monkeypatch.setattr(cli, "GIT", GIT_MISSING)
    refuse(cli, capsys, build_args(env))
    assert not (tmp_path / "wt/keys").exists() and not (tmp_path / "wt/send").exists()


def test_dot_git_folder_two_levels_above_existing_folder_with_git_missing_is_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "wt/.git").mkdir(parents=True)
    (tmp_path / "wt/x/y").mkdir(parents=True)
    env.key = tmp_path / "wt/x/y/keys/key.json"
    env.sheet = tmp_path / "wt/x/y/send/a.csv"
    monkeypatch.setattr(cli, "GIT", GIT_MISSING)
    refuse(cli, capsys, build_args(env))
    assert not (tmp_path / "wt/x/y/keys").exists() and not (tmp_path / "wt/x/y/send").exists()
