"""Human blind label tool: pure draw, key and annotation sheet, CSV rules, export (synthetic data only)."""

from __future__ import annotations

import csv
import io
import json
import os
import secrets
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest
from human_blind_data import (
    BOM,
    EXPECTED_COLUMNS,
    HAS_GIT,
    ROOT,
    SYSTEM_FIELD,
    TEXT_MARKERS,
    Env,
    all_ids,
    build_args,
    diag_rows,
    export_args,
    hostile_paired,
    id_rows,
    make_env,
    ok,
    paired_row,
    read_csv,
    refuse,
    template_rows,
    write_csv,
    write_lines,
)

from ch2tr.judging.council import human_label_lock_problem
from ch2tr.utils.hashing import sha256_file, sha256_text

BANNER = "Key holder only. Send ONLY the annotation CSV to the annotator. Never send, upload or commit the key."
SCOPE = "hop2_en_to_tr_and_monolingual_tr"


# ---------------------------------------------------------------- command helpers


def build(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, *extra: str) -> dict[str, object]:
    ok(cli, capsys, build_args(env, *extra))
    return json.loads(env.key.read_text("utf-8"))


CYCLE = ("A", "B", "TIE", "REVIEW")


def default_verdict(i: int, row: dict[str, str]) -> str:
    same = row["candidate_A_tr"].strip() == row["candidate_B_tr"].strip()
    return "TIE" if same else CYCLE[i % 4]


def fill(
    src: Path, dst: Path, verdict: Callable[[int, dict[str, str]], str] = default_verdict,
    delimiter: str = ";", bom: bool = True, notes: Callable[[int], str] = lambda i: "",
) -> Path:
    header, rows, _ = read_csv(src)
    out = [dict(r, overall_blind_verdict=verdict(i, r), notes=notes(i)) for i, r in enumerate(rows)]
    write_csv(dst, header, out, delimiter, bom)
    return dst


def filled(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, **kw: object) -> Path:
    build(cli, capsys, env)
    return fill(env.sheet, env.root / "filled.csv", **kw)  # type: ignore[arg-type]


def mutate(path: Path, fn: Callable[[list[str], list[dict[str, str]]], tuple[list[str], list[dict[str, str]]]]) -> None:
    header, rows, delimiter = read_csv(path)
    header, rows = fn(header, rows)
    write_csv(path, header, rows, delimiter)


def set_cell(i: int, column: str, value: str) -> Callable[..., tuple[list[str], list[dict[str, str]]]]:
    def apply(header: list[str], rows: list[dict[str, str]]) -> tuple[list[str], list[dict[str, str]]]:
        return header, [dict(r, **{column: value}) if n == i else r for n, r in enumerate(rows)]

    return apply


def sha_of(env: Env, item_id: str, system: str) -> str:
    return sha256_text(env.paired_by_id[item_id][SYSTEM_FIELD[system]].strip())


def set_item(env: Env, key: dict[str, object], sheet: Path, i: int, item_id: str) -> None:
    """Point slot i at another item, keeping key hashes and CSV candidates consistent."""
    slot = key["slots"][i]  # type: ignore[index]
    slot["item_id"] = item_id
    header, rows, _ = read_csv(sheet)
    for side in ("A", "B"):
        text = env.paired_by_id[item_id][SYSTEM_FIELD[slot[side]]].strip()
        slot[f"candidate_{side}_sha256"] = sha256_text(text)
        rows[i][f"candidate_{side}_tr"] = text
    mutate(sheet, lambda h, r: (h, rows))
    env.key.write_text(json.dumps(key), encoding="utf-8")


# ---------------------------------------------------------------- build-key


@pytest.mark.parametrize("delimiter", [None, ";", ","])
def test_build_key_writes_key_and_sheet(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, delimiter: str | None
) -> None:
    extra = ["--delimiter", delimiter] if delimiter else []
    out = ok(cli, capsys, build_args(env, *extra))
    assert BANNER in out.splitlines()
    key = json.loads(env.key.read_text("utf-8"))
    expected_delim = delimiter or ";"
    assert set(key) == {"schema_version", "created_utc", "template_sha256", "paired_sha256", "delimiter", "slots"}
    assert key["schema_version"] == 1 and key["delimiter"] == expected_delim and isinstance(key["created_utc"], str)
    assert key["template_sha256"] == sha256_file(env.template) and key["paired_sha256"] == sha256_file(env.paired)
    raw = env.key.read_bytes().decode("utf-8")
    assert not any(m in raw for m in TEXT_MARKERS)
    header, rows, found = read_csv(env.sheet)
    assert found == expected_delim and header == EXPECTED_COLUMNS and len(rows) == len(key["slots"]) == 100
    blank = [c for c in EXPECTED_COLUMNS if c not in ("slot_id", "split_group", "candidate_A_tr", "candidate_B_tr")]
    for slot, row, tmpl in zip(key["slots"], rows, template_rows(), strict=True):
        assert set(slot) == {"slot_id", "split_group", "item_id", "A", "B", "candidate_A_sha256", "candidate_B_sha256", "identical"}
        assert (slot["slot_id"], slot["split_group"]) == (tmpl["slot_id"], tmpl["split_group"]) == (row["slot_id"], row["split_group"])
        assert {slot["A"], slot["B"]} == {"DIRECT", "PIVOT"} and slot["identical"] is False
        for side in ("A", "B"):
            text = env.paired_by_id[slot["item_id"]][SYSTEM_FIELD[slot[side]]].strip()
            assert slot[f"candidate_{side}_sha256"] == sha256_text(text)
            assert row[f"candidate_{side}_tr"] == text
        assert all(row[c] == "" for c in blank)


def test_sheet_bytes_have_bom_and_lf_only(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    build(cli, capsys, env)
    raw = env.sheet.read_bytes()
    assert raw.startswith(BOM) and b"\r" not in raw
    assert raw[len(BOM):].split(b"\n", 1)[0].decode("utf-8").count(";") == 13


def test_build_key_marks_identical_candidates(cli: ModuleType, capsys: pytest.CaptureFixture[str], env_same: Env) -> None:
    key = build(cli, capsys, env_same)
    assert all(s["identical"] is True and s["candidate_A_sha256"] == s["candidate_B_sha256"] for s in key["slots"])
    _, rows, _ = read_csv(env_same.sheet)
    assert all(r["candidate_A_tr"] == r["candidate_B_tr"] for r in rows)


def test_two_runs_draw_differently(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path) -> None:
    first = build(cli, capsys, env)
    second_env = make_env(tmp_path / "again")
    second = build(cli, capsys, second_env)
    pick = lambda k: [(s["item_id"], s["A"]) for s in k["slots"]]  # noqa: E731
    assert pick(first) != pick(second)


def test_build_key_has_no_seed_option(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    refuse(cli, capsys, build_args(env, "--seed", "1"))
    assert not env.key.exists() and not env.sheet.exists()


@pytest.mark.parametrize("bad", ["few_devtest", "few_diag", "dup_paired", "empty_direct"])
def test_build_key_refuses_bad_inputs(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, bad: str) -> None:
    if bad == "few_devtest":
        write_lines(env.ids, [r for r in id_rows() if not r["id"].startswith("flores") or int(r["id"][-4:]) < 59])
    elif bad == "few_diag":
        write_lines(env.diags, diag_rows()[:39])
    elif bad == "dup_paired":
        write_lines(env.paired, [paired_row(i) for i in all_ids()] + [paired_row("diag_01")])
    else:
        write_lines(env.paired, [paired_row(i) | ({"direct_tr": ""} if i == "diag_03" else {}) for i in all_ids()])
    refuse(cli, capsys, build_args(env))
    assert not env.key.exists() and not env.sheet.exists()


# ---------------------------------------------------------------- input failures (all commands)

FILE_FAILURES = ("missing", "directory", "bad_json", "not_utf8")


def break_file(path: Path, how: str) -> None:
    path.unlink()
    if how == "directory":
        path.mkdir()
    elif how == "bad_json":
        path.write_text('{"id": "x"}\n{not json\n', encoding="utf-8")
    elif how == "not_utf8":
        path.write_bytes(b'{"id": "caf\xe9"}\n')


@pytest.mark.parametrize("how", FILE_FAILURES)
@pytest.mark.parametrize("which", ["paired", "ids", "diags"])
def test_build_key_refuses_unreadable_jsonl(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, which: str, how: str
) -> None:
    break_file(getattr(env, which), how)
    err = refuse(cli, capsys, build_args(env))
    assert how != "directory" or "folder" in err
    assert not env.key.exists() and not env.sheet.exists()


@pytest.mark.parametrize("how", ["missing", "directory"])
def test_build_key_refuses_unreadable_template(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, how: str) -> None:
    break_file(env.template, how)
    refuse(cli, capsys, build_args(env))
    assert not env.key.exists() and not env.sheet.exists()


def test_build_key_refuses_bad_template_naming_it(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    write_csv(env.template, [*EXPECTED_COLUMNS[:-1], "other"], [], ",", bom=False)
    assert "template" in refuse(cli, capsys, build_args(env))
    env.template.write_bytes(b"slot_id,split_group\n\xff\xfe\n")
    assert "template" in refuse(cli, capsys, build_args(env))
    assert not env.key.exists() and not env.sheet.exists()


def test_build_key_refuses_lone_surrogate_in_paired_file(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    write_lines(env.paired, [paired_row(i) | ({"direct_tr": "\ud800 x"} if i == "diag_03" else {}) for i in all_ids()])
    refuse(cli, capsys, build_args(env))
    assert not env.key.exists() and not env.sheet.exists()


@pytest.mark.parametrize("args", [["build-key"], ["check"], ["export", "--paired", "p"], ["export", "--annotations", "a"]])
def test_missing_required_option_is_one_error_line(cli: ModuleType, capsys: pytest.CaptureFixture[str], args: list[str]) -> None:
    refuse(cli, capsys, args)


# ---------------------------------------------------------------- exclusive create


@pytest.mark.parametrize("target", ["key", "sheet"])
def test_build_key_never_overwrites(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, target: str) -> None:
    other = "sheet" if target == "key" else "key"
    existing: Path = getattr(env, target)
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"keep me")
    refuse(cli, capsys, build_args(env))
    assert existing.read_bytes() == b"keep me" and not getattr(env, other).exists()


@pytest.mark.parametrize("target", ["labels", "lock"])
def test_export_never_overwrites(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, target: str) -> None:
    ann = filled(cli, capsys, env)
    other = "lock" if target == "labels" else "labels"
    existing: Path = getattr(env, target)
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"keep me")
    refuse(cli, capsys, export_args(env, ann))
    assert existing.read_bytes() == b"keep me" and not getattr(env, other).exists()


# ---------------------------------------------------------------- home folder and default key path


def without_option(args: list[str], option: str) -> list[str]:
    i = args.index(option)
    return args[:i] + args[i + 2:]


def no_home(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> Path:
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setattr(Path, "home", staticmethod(boom))


def test_no_home_folder_refuses_default_key_path_only(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    ann = filled(cli, capsys, env)
    no_home(monkeypatch)
    refuse(cli, capsys, without_option(build_args(env), "--key-out"))
    refuse(cli, capsys, without_option(export_args(env, ann), "--key"))
    ok(cli, capsys, ["check", "--annotations", str(ann)])


def test_no_home_folder_in_a_real_process_is_one_error_line(tmp_path: Path) -> None:
    dropped = ("USERPROFILE", "HOMEPATH", "HOMEDRIVE", "HOME")
    child_env = {k: v for k, v in os.environ.items() if k not in dropped}
    child_env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/human_blind_labels.py"), "check", "--annotations", str(tmp_path / "missing.csv")],
        capture_output=True, text=True, encoding="utf-8", env=child_env, timeout=300, check=False,
    )
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr and proc.stderr.startswith("ERROR:") and proc.stderr.count("\n") == 1


@pytest.mark.skipif(not HAS_GIT, reason="git not installed")
def test_default_key_path_is_under_the_home_folder(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "--show-toplevel"], capture_output=True, check=False)
    if probe.returncode == 0:
        pytest.skip("temp folder is inside a git work tree")
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path / "home"))
    ok(cli, capsys, without_option(build_args(env), "--key-out"))
    assert (tmp_path / "home/ch2tr_private/human_blind_key.json").is_file() and not env.key.exists()
    ann = fill(env.sheet, env.root / "filled.csv")
    ok(cli, capsys, without_option(export_args(env, ann), "--key"), allow_systems=True)
    assert env.labels.is_file() and env.lock.is_file()


# ---------------------------------------------------------------- key-free CSV rules (check and export)


def run_keyfree(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str, ann: Path, refused: bool) -> str:
    args = ["check", "--annotations", str(ann)] if cmd == "check" else export_args(env, ann)
    return refuse(cli, capsys, args) if refused else ok(cli, capsys, args, allow_systems=True)


@pytest.mark.parametrize("cmd", ["check", "export"])
@pytest.mark.parametrize(("delimiter", "bom"), [(";", True), (";", False), (",", True), (",", False)])
def test_csv_formats_accepted(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str, delimiter: str, bom: bool
) -> None:
    build(cli, capsys, env)
    ann = fill(env.sheet, env.root / "filled.csv", delimiter=delimiter, bom=bom)
    run_keyfree(cli, capsys, env, cmd, ann, refused=False)


VERDICT_SPELLINGS = [
    ("a", "A"), ("b", "B"), ("Tie", "TIE"), (" review ", "REVIEW"),
    ("TİE", "TIE"), ("tİe", "TIE"), ("REVİEW", "REVIEW"), (" revİew ", "REVIEW"),
]  # the dotted capital I needs the Turkish table; Python's upper() alone leaves it


@pytest.mark.parametrize("cmd", ["check", "export"])
@pytest.mark.parametrize(("cell", "expected"), VERDICT_SPELLINGS)
def test_verdict_spellings_accepted(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str, cell: str, expected: str
) -> None:
    key = build(cli, capsys, env)
    ann = fill(env.sheet, env.root / "filled.csv", verdict=lambda i, r: cell)
    run_keyfree(cli, capsys, env, cmd, ann, refused=False)
    if cmd == "export":
        labels = [json.loads(line) for line in env.labels.read_text("utf-8").splitlines()]
        want = [s[expected] if expected in ("A", "B") else expected for s in key["slots"]]  # type: ignore[attr-defined]
        assert [r["verdict_system"] for r in labels] == want


# ---------------------------------------------------------------- short, long and trailing records (Excel re-saves)


def rewrite(path: Path, fn: Callable[[list[list[str]]], list[list[str]]], delimiter: str = ";", eol: str = "\r\n", bom: bool = True) -> None:
    text = path.read_bytes().decode("utf-8-sig")
    records = list(csv.reader(io.StringIO(text, newline=""), delimiter=read_csv(path)[2]))
    buf = io.StringIO(newline="")
    csv.writer(buf, delimiter=delimiter, lineterminator=eol).writerows(fn(records))
    path.write_bytes((BOM if bom else b"") + buf.getvalue().encode("utf-8"))


def trim_cells(record: list[str]) -> list[str]:
    cells = list(record)
    while cells and cells[-1] == "":
        cells.pop()
    return cells


SHEET_SHAPES: dict[str, Callable[[list[list[str]]], list[list[str]]]] = {
    "excel_trimmed_rows": lambda r: [r[0], *(trim_cells(x) for x in r[1:])],
    "blank_15th_cell_on_every_line": lambda r: [[*x, ""] for x in r],
    "trailing_blank_lines": lambda r: [*r, [], []],
    "trailing_all_delimiter_lines": lambda r: [*r, [""] * 14, [""] * 15, [" "] * 3],
}


@pytest.mark.parametrize("cmd", ["check", "export"])
@pytest.mark.parametrize("shape", sorted(SHEET_SHAPES))
def test_short_long_and_trailing_records_accepted(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str, shape: str
) -> None:
    ann = filled(cli, capsys, env)
    rewrite(ann, SHEET_SHAPES[shape])
    if shape == "excel_trimmed_rows":
        assert min(len(x) for x in csv.reader(io.StringIO(ann.read_bytes().decode("utf-8-sig"), newline=""), delimiter=";")) < 14
    run_keyfree(cli, capsys, env, cmd, ann, refused=False)


@pytest.mark.parametrize("cmd", ["check", "export"])
def test_non_blank_cell_beyond_the_14th_refused_naming_the_slot(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str
) -> None:
    ann = filled(cli, capsys, env)
    rewrite(ann, lambda r: [*r[:3], [*r[3], "LEAKYCELL"], *r[4:]])
    err = refuse(cli, capsys, ["check", "--annotations", str(ann)] if cmd == "check" else export_args(env, ann))
    assert "blind_devtest_003" in err and "LEAKYCELL" not in err
    assert not env.labels.exists() and not env.lock.exists()


@pytest.mark.parametrize("cmd", ["check", "export"])
def test_non_blank_cell_beyond_the_14th_in_header_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str
) -> None:
    ann = filled(cli, capsys, env)
    rewrite(ann, lambda r: [[*r[0], "LEAKYCELL"], *r[1:]])
    err = refuse(cli, capsys, ["check", "--annotations", str(ann)] if cmd == "check" else export_args(env, ann))
    assert "header" in err and "LEAKYCELL" not in err


def test_build_key_accepts_a_template_with_trimmed_rows(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    rewrite(env.template, lambda r: [r[0], *(trim_cells(x) for x in r[1:]), []], delimiter=",", bom=False)
    key = build(cli, capsys, env)
    assert len(key["slots"]) == 100  # type: ignore[arg-type]


# ---------------------------------------------------------------- Unicode-equal candidates, formula-like candidates


def test_candidates_equal_after_nfc_are_identical(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    rows = [
        paired_row(i) | {"direct_tr": f"Gu\u0308zel ceviri {i}", "pivot_tr": f"G\u00fczel ceviri {i}"} for i in all_ids()
    ]
    write_lines(env.paired, list(rows))
    key = build(cli, capsys, env)
    assert all(s["identical"] is True for s in key["slots"])  # type: ignore[attr-defined]
    ok_sheet = fill(env.sheet, env.root / "ok.csv", verdict=lambda i, r: "TIE")
    ok(cli, capsys, ["check", "--annotations", str(ok_sheet)])


@pytest.mark.parametrize("cmd", ["check", "export"])
@pytest.mark.parametrize("verdict", ["A", "B"])
def test_a_or_b_on_nfc_equal_candidates_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str, verdict: str
) -> None:
    rows = [paired_row(i) | {"direct_tr": f"Gu\u0308zel ceviri {i}", "pivot_tr": f"G\u00fczel ceviri {i}"} for i in all_ids()]
    write_lines(env.paired, list(rows))
    build(cli, capsys, env)
    ann = fill(env.sheet, env.root / "filled.csv", verdict=lambda i, r: verdict if i == 7 else "TIE")
    run_keyfree(cli, capsys, env, cmd, ann, refused=True)


FORMULA_LEADS = ("=", "+", "-", "@")


def test_build_key_counts_formula_like_candidates(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    hostile_paired(env)
    out = ok(cli, capsys, build_args(env))
    _, rows, _ = read_csv(env.sheet)
    n = sum(r["candidate_A_tr"].startswith(FORMULA_LEADS) or r["candidate_B_tr"].startswith(FORMULA_LEADS) for r in rows)
    assert 0 < n < 100
    lines = out.splitlines()
    assert f"formula-like candidates (start with = + - @): {n} slots" in lines
    assert len(lines) == 3  # the summary, the banner and this one line


def test_build_key_counts_zero_formula_like_candidates(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    assert "formula-like candidates (start with = + - @): 0 slots" in ok(cli, capsys, build_args(env)).splitlines()


@pytest.mark.parametrize("delimiter", [";", ","])
def test_csv_hostile_candidates_survive_build_check_export(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, delimiter: str
) -> None:
    hostile_paired(env)
    key = build(cli, capsys, env, "--delimiter", delimiter)
    ann = fill(env.sheet, env.root / "filled.csv", delimiter=delimiter)
    ok(cli, capsys, ["check", "--annotations", str(ann), "--received", str(env.sheet)])
    ok(cli, capsys, export_args(env, ann), allow_systems=True)
    labels = [json.loads(line) for line in env.labels.read_text("utf-8").splitlines()]
    _, rows, _ = read_csv(ann)
    for slot, row, rec in zip(key["slots"], rows, labels, strict=True):  # type: ignore[attr-defined]
        paired = env.paired_by_id[slot["item_id"]]
        a_system = "DIRECT" if row["candidate_A_tr"] == paired["direct_tr"].strip() else "PIVOT"
        assert row["candidate_A_tr"] == paired[SYSTEM_FIELD[a_system]].strip()
        assert rec["id"] == slot["item_id"]
        verdict = row["overall_blind_verdict"]
        assert rec["verdict_system"] == {"A": a_system, "B": "PIVOT" if a_system == "DIRECT" else "DIRECT"}.get(verdict, verdict)


# ---------------------------------------------------------------- randomness source, write order


def test_build_key_draws_with_system_random(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[object] = []
    calls: list[int] = []

    class Recording(secrets.SystemRandom):
        def __init__(self) -> None:
            super().__init__()
            made.append(self)

        def getrandbits(self, k: int) -> int:
            calls.append(k)
            return super().getrandbits(k)

    monkeypatch.setattr(cli.secrets, "SystemRandom", Recording)
    build(cli, capsys, env)
    assert len(made) == 1 and calls


def record_creates(cli: ModuleType, monkeypatch: pytest.MonkeyPatch, fail_on: Path | None = None) -> list[Path]:
    seen: list[Path] = []
    real = cli._create

    def spy(path: Path, data: bytes) -> None:
        seen.append(path)
        if fail_on is not None and path == fail_on:
            raise OSError("simulated")
        real(path, data)

    monkeypatch.setattr(cli, "_create", spy)
    return seen


def test_export_creates_labels_before_lock(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    ann = filled(cli, capsys, env)
    seen = record_creates(cli, monkeypatch)
    ok(cli, capsys, export_args(env, ann), allow_systems=True)
    assert seen == [env.labels, env.lock]


def test_export_removes_labels_when_the_lock_cannot_be_created(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    ann = filled(cli, capsys, env)
    record_creates(cli, monkeypatch, fail_on=env.lock)
    refuse(cli, capsys, export_args(env, ann))
    assert not env.labels.exists() and not env.lock.exists()


def test_check_writes_nothing(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, tmp_path: Path) -> None:
    ann = filled(cli, capsys, env)
    before = sorted((p, p.stat().st_size) for p in tmp_path.rglob("*"))
    ok(cli, capsys, ["check", "--annotations", str(ann), "--received", str(env.sheet)])
    assert sorted((p, p.stat().st_size) for p in tmp_path.rglob("*")) == before


def swap_first_rows(header: list[str], rows: list[dict[str, str]]) -> tuple[list[str], list[dict[str, str]]]:
    return header, [rows[1], rows[0], *rows[2:]]


MUTATIONS: dict[str, Callable[..., tuple[list[str], list[dict[str, str]]]]] = {
    "blank_verdict": set_cell(4, "overall_blind_verdict", "  "),
    "invalid_verdict": set_cell(4, "overall_blind_verdict", "C"),
    "slot_order": swap_first_rows,
    "slot_renamed": set_cell(3, "slot_id", "blind_devtest_999"),
    "split_group_changed": set_cell(3, "split_group", "diagnostic_40"),
    "rows_99": lambda h, r: (h, r[:99]),
    "rows_101": lambda h, r: (h, [*r, r[-1]]),
    "header_renamed": lambda h, r: (["slot" if c == "slot_id" else c for c in h], [{("slot" if k == "slot_id" else k): v for k, v in row.items()} for row in r]),
    "header_missing": lambda h, r: (h[:-1], r),
    "header_reordered": lambda h, r: ([h[1], h[0], *h[2:]], r),
}


@pytest.mark.parametrize("cmd", ["check", "export"])
@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_csv_rule_violations_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str, name: str
) -> None:
    ann = filled(cli, capsys, env)
    mutate(ann, MUTATIONS[name])
    run_keyfree(cli, capsys, env, cmd, ann, refused=True)
    assert not env.labels.exists() and not env.lock.exists()


@pytest.mark.parametrize("cmd", ["check", "export"])
def test_non_utf8_csv_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, cmd: str) -> None:
    ann = filled(cli, capsys, env, notes=lambda i: "şişli")
    header, rows, delimiter = read_csv(ann)
    ann.write_bytes(ann.read_bytes().decode("utf-8-sig").encode("cp1254"))
    assert b"\xfe" in ann.read_bytes()
    assert "UTF-8" in run_keyfree(cli, capsys, env, cmd, ann, refused=True)


@pytest.mark.parametrize("cmd", ["check", "export"])
@pytest.mark.parametrize("verdict", ["A", "B"])
def test_a_or_b_on_identical_candidates_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env_same: Env, cmd: str, verdict: str
) -> None:
    build(cli, capsys, env_same)
    ann = fill(env_same.sheet, env_same.root / "filled.csv", verdict=lambda i, r: verdict if i == 7 else "TIE")
    run_keyfree(cli, capsys, env_same, cmd, ann, refused=True)


@pytest.mark.parametrize("verdict", ["TIE", "REVIEW"])
def test_tie_or_review_on_identical_candidates_accepted(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env_same: Env, verdict: str
) -> None:
    build(cli, capsys, env_same)
    ann = fill(env_same.sheet, env_same.root / "filled.csv", verdict=lambda i, r: verdict)
    ok(cli, capsys, export_args(env_same, ann), allow_systems=True)
    labels = [json.loads(line) for line in env_same.labels.read_text("utf-8").splitlines()]
    assert {r["verdict_system"] for r in labels} == {verdict}


# ---------------------------------------------------------------- check --received


def test_received_copy_passes_across_formats(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    build(cli, capsys, env)
    ann = fill(env.sheet, env.root / "filled.csv", delimiter=",", bom=False)
    ok(cli, capsys, ["check", "--annotations", str(ann), "--received", str(env.sheet)])


@pytest.mark.parametrize(
    ("column", "value"),
    [("candidate_A_tr", "=1+1"), ("candidate_B_tr", "1,5"), ("item_id", "flores_devtest_0001"), ("intermediate_en", "an english sentence"), ("diagnostic_category", "category0")],
)
def test_received_comparison_names_the_changed_column(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, column: str, value: str
) -> None:
    ann = filled(cli, capsys, env)
    mutate(ann, set_cell(2, column, value))
    err = refuse(cli, capsys, ["check", "--annotations", str(ann), "--received", str(env.sheet)])
    assert column in err


def test_received_same_file_as_annotations_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env)
    refuse(cli, capsys, ["check", "--annotations", str(ann), "--received", str(ann)])


@pytest.mark.parametrize("column", ["hop2_en_to_tr_verdict", "monolingual_tr_fluency_A_1to5", "overall_blind_verdict", "target_lang_ok_B", "notes"])
def test_received_file_with_annotations_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, column: str
) -> None:
    ann = filled(cli, capsys, env)
    received = env.root / "received_copy.csv"
    received.write_bytes(env.sheet.read_bytes())
    mutate(received, set_cell(9, column, "3"))
    refuse(cli, capsys, ["check", "--annotations", str(ann), "--received", str(received)])


# ---------------------------------------------------------------- export


def test_export_remaps_verdicts_to_systems(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    notes = ("  bir not ", "", "güzel çeviri")
    ann = filled(cli, capsys, env, notes=lambda i: notes[i % 3])
    out = ok(cli, capsys, export_args(env, ann), allow_systems=True)
    assert "100" in out
    raw = env.labels.read_bytes()
    assert not raw.startswith(BOM) and b"\r" not in raw and raw.endswith(b"\n")
    records = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    _, rows, _ = read_csv(ann)
    assert len(records) == 100
    for i, (rec, row) in enumerate(zip(records, rows, strict=True)):
        a_text = row["candidate_A_tr"]
        a_system = "DIRECT" if a_text.startswith("dogrudan ceviri ") else "PIVOT"  # read off the text, not the key
        b_system = "PIVOT" if a_system == "DIRECT" else "DIRECT"
        verdict = row["overall_blind_verdict"]
        expected = {"A": a_system, "B": b_system}.get(verdict, verdict)
        assert set(rec) == {"id", "annotator", "scope", "verdict_system", "notes"}
        assert rec["id"] == a_text.rsplit(" ", 1)[1]
        assert rec["verdict_system"] == expected, (i, verdict)
        assert rec["annotator"] == "afel6" and rec["scope"] == SCOPE and rec["notes"] == notes[i % 3].strip()
    assert Counter(r["verdict_system"] for r in records)["TIE"] == 25


def test_export_slots_follow_the_template_order(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env)
    ok(cli, capsys, export_args(env, ann), allow_systems=True)
    key = json.loads(env.key.read_text("utf-8"))
    ids = [json.loads(line)["id"] for line in env.labels.read_text("utf-8").splitlines()]
    assert ids == [s["item_id"] for s in key["slots"]]


def test_export_lock_matches_labels(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env, delimiter=",", bom=False)
    ok(cli, capsys, export_args(env, ann) + ["--annotator", "someone"], allow_systems=True)
    assert env.lock.read_text("utf-8").strip() == sha256_file(env.labels)
    assert human_label_lock_problem(env.labels, env.lock) is None
    assert {json.loads(line)["annotator"] for line in env.labels.read_text("utf-8").splitlines()} == {"someone"}


def corrupt_key(env: Env, fn: Callable[[dict[str, object]], None]) -> None:
    key = json.loads(env.key.read_text("utf-8"))
    fn(key)
    env.key.write_text(json.dumps(key), encoding="utf-8")


def swap_ab(key: dict[str, object]) -> None:
    slot = key["slots"][6]  # type: ignore[index]
    slot["A"], slot["B"] = slot["B"], slot["A"]


def swap_slot_ids(key: dict[str, object]) -> None:
    s = key["slots"]  # type: ignore[index]
    s[0]["slot_id"], s[1]["slot_id"] = s[1]["slot_id"], s[0]["slot_id"]


def other_hash(key: dict[str, object]) -> None:
    key["slots"][5]["candidate_A_sha256"] = sha256_text("something else")  # type: ignore[index]


@pytest.mark.parametrize(
    "case",
    ["paired_changed", "key_hash", "key_ab_swapped", "key_slot_order", "csv_candidate", "devtest_slot_diag_id", "diag_slot_devtest_id", "duplicate_item"],
)
def test_export_key_checks_refuse(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, case: str) -> None:
    ann = filled(cli, capsys, env)
    key = json.loads(env.key.read_text("utf-8"))
    if case == "paired_changed":
        rows = [dict(r, source_zh=r["source_zh"] + "!") if r["id"] == "diag_02" else r for r in env.paired_by_id.values()]
        write_lines(env.paired, list(rows))
    elif case == "key_hash":
        corrupt_key(env, other_hash)
    elif case == "key_ab_swapped":
        corrupt_key(env, swap_ab)
    elif case == "key_slot_order":
        corrupt_key(env, swap_slot_ids)
    elif case == "csv_candidate":
        _, rows, _ = read_csv(ann)
        mutate(ann, set_cell(7, "candidate_B_tr", rows[7]["candidate_B_tr"] + "x"))
    elif case == "devtest_slot_diag_id":
        set_item(env, key, ann, 3, "diag_01")
    elif case == "diag_slot_devtest_id":
        set_item(env, key, ann, 70, "flores_devtest_0001")
    else:
        set_item(env, key, ann, 1, key["slots"][0]["item_id"])
    refuse(cli, capsys, export_args(env, ann))
    assert not env.labels.exists() and not env.lock.exists()


def test_consistent_rewrite_helper_passes_when_valid(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    """Guards the refusal cases above: the same rewrite to an unused devtest item of the right split is accepted."""
    ann = filled(cli, capsys, env)
    key = json.loads(env.key.read_text("utf-8"))
    used = {s["item_id"] for s in key["slots"]}
    spare = next(i for i in all_ids() if i.startswith("flores") and i not in used)
    set_item(env, key, ann, 3, spare)
    ok(cli, capsys, export_args(env, ann), allow_systems=True)


@pytest.mark.parametrize("body", [None, b"not json", b"[]", b'{"schema_version": 1}', b'{"slots": [{"slot_id": "x"}]}', b"\xff\xfe"])
def test_export_refuses_missing_or_malformed_key(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, body: bytes | None
) -> None:
    ann = filled(cli, capsys, env)
    if body is None:
        env.key.unlink()
    else:
        env.key.write_bytes(body)
    refuse(cli, capsys, export_args(env, ann))
    assert not env.labels.exists() and not env.lock.exists()


def test_export_refuses_short_key(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env)
    corrupt_key(env, lambda k: k.update(slots=k["slots"][:99]))  # type: ignore[index]
    refuse(cli, capsys, export_args(env, ann))


@pytest.mark.parametrize("which", ["annotations", "paired"])
@pytest.mark.parametrize("how", ["missing", "directory"])
def test_export_and_check_refuse_unreadable_files(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env, which: str, how: str
) -> None:
    ann = filled(cli, capsys, env)
    target = ann if which == "annotations" else env.paired
    break_file(target, how)
    refuse(cli, capsys, export_args(env, ann))
    if which == "annotations":
        refuse(cli, capsys, ["check", "--annotations", str(ann)])
    assert not env.labels.exists() and not env.lock.exists()


def test_export_refuses_when_labels_parent_is_missing(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env)
    assert "does not exist" in refuse(cli, capsys, export_args(env, ann, labels=env.root / "no_such_dir/deeper/labels.jsonl"))
    assert not (env.root / "no_such_dir").exists() and not env.lock.exists()


def test_export_refuses_when_labels_out_is_a_folder(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env)
    assert "already exists" in refuse(cli, capsys, export_args(env, ann, labels=env.labels.parent))
    assert not env.lock.exists()


def test_export_refuses_lone_surrogate_annotator(cli: ModuleType, capsys: pytest.CaptureFixture[str], env: Env) -> None:
    ann = filled(cli, capsys, env)
    refuse(cli, capsys, [*export_args(env, ann), "--annotator", "\ud800"])
    assert not env.labels.exists() and not env.lock.exists()


# ---------------------------------------------------------------- real process


def test_refusal_in_a_real_process_exits_2_without_traceback(tmp_path: Path) -> None:
    pythonpath = str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/human_blind_labels.py"), "build-key", "--paired", str(tmp_path / "missing.jsonl"),
         "--key-out", str(tmp_path / "k/key.json"), "--annotation-out", str(tmp_path / "s/a.csv")],
        capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": pythonpath}, timeout=300, check=False,
    )
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr and proc.stderr.startswith("ERROR:") and proc.stderr.count("\n") == 1
