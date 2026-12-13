"""Synthetic inputs shared by the human blind label tests (synthetic data only)."""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import pytest

BOM = b"\xef\xbb\xbf"
ROOT = Path(__file__).resolve().parent.parent
CATEGORIES = [f"category{i}" for i in range(10)]
EXPECTED_COLUMNS = [
    "slot_id", "split_group", "item_id", "diagnostic_category", "intermediate_en", "candidate_A_tr",
    "candidate_B_tr", "hop2_en_to_tr_verdict", "monolingual_tr_fluency_A_1to5",
    "monolingual_tr_fluency_B_1to5", "overall_blind_verdict", "target_lang_ok_A", "target_lang_ok_B", "notes",
]
SYSTEM_FIELD = {"DIRECT": "direct_tr", "PIVOT": "pivot_tr"}
HAS_GIT = shutil.which("git") is not None
ID_RE = re.compile(r"(?<![A-Za-z0-9_])(flores_devtest_\d{4}|diag_\d{2}|rev_\d{2})(?!\d)")
HEX_RE = re.compile(r"[0-9a-f]{64}")
SYSTEM_TALLY_RE = re.compile(  # export's one line, or reconstruct's tally line
    r"(export OK: \d+ labels \(\d+ devtest_60, \d+ diagnostic_40\); )?verdict_system DIRECT=\d+ PIVOT=\d+ TIE=\d+ REVIEW=\d+"
)
TEXT_MARKERS = ("dogrudan", "pivot ceviri", "ortak ceviri", "kaynak", "referans")


def paired_row(item_id: str, same: bool = False) -> dict[str, str]:
    direct = f"  dogrudan ceviri {item_id} "
    pivot = f"pivot ceviri {item_id}\n"
    if same:
        direct = pivot = f" ortak ceviri {item_id}\n"
    return {"id": item_id, "source_zh": f"kaynak {item_id}", "reference_tr": f"referans {item_id}", "direct_tr": direct, "pivot_tr": pivot}


def all_ids() -> list[str]:
    return [f"flores_devtest_{i:04d}" for i in range(250)] + [f"diag_{i:02d}" for i in range(1, 51)]


def id_rows() -> list[dict[str, str]]:
    return [{"id": i, "split": "devtest" if i.startswith("flores") else "diagnostic"} for i in all_ids()]


def diag_rows() -> list[dict[str, str]]:
    return [{"id": f"diag_{i:02d}", "category": CATEGORIES[(i - 1) // 5]} for i in range(1, 51)]


def template_rows() -> list[dict[str, str]]:
    rows = [{c: "" for c in EXPECTED_COLUMNS} | {"slot_id": f"blind_devtest_{i:03d}", "split_group": "devtest_60"} for i in range(1, 61)]
    rows += [{c: "" for c in EXPECTED_COLUMNS} | {"slot_id": f"blind_diag_{i:03d}", "split_group": "diagnostic_40"} for i in range(1, 41)]
    return rows


def write_lines(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("".join(json.dumps(r) + "\n" for r in rows).encode("utf-8"))


def write_csv(path: Path, header: list[str], rows: list[dict[str, str]], delimiter: str = ";", bom: bool = True) -> None:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=header, delimiter=delimiter, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((BOM if bom else b"") + buf.getvalue().encode("utf-8"))


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    text = path.read_bytes().decode("utf-8-sig")
    delimiter = ";" if text.split("\n", 1)[0].count(";") > 3 else ","
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    rows = list(reader)
    return list(reader.fieldnames or []), rows, delimiter


@dataclass
class Env:
    root: Path
    paired: Path
    template: Path
    ids: Path
    diags: Path
    key: Path
    sheet: Path
    labels: Path
    lock: Path
    paired_by_id: dict[str, dict[str, str]]


def make_env(tmp_path: Path, same: bool = False) -> Env:
    work = tmp_path / "w"
    rows = [paired_row(i, same) for i in all_ids()]
    env = Env(
        root=work, paired=work / "in/paired.jsonl", template=work / "in/template.csv", ids=work / "in/ids.jsonl",
        diags=work / "in/diag.jsonl", key=work / "keyhold/k/key.json", sheet=work / "send/s/annotation.csv",
        labels=work / "export/l/labels.jsonl", lock=work / "export/s/labels.sha256", paired_by_id={r["id"]: r for r in rows},
    )
    write_lines(env.paired, list(rows))
    write_lines(env.ids, list(id_rows()))
    write_lines(env.diags, list(diag_rows()))
    write_csv(env.template, EXPECTED_COLUMNS, template_rows(), ",", bom=False)
    env.labels.parent.mkdir(parents=True)  # export creates no folders
    env.lock.parent.mkdir(parents=True)
    return env


def hostile_paired(env: Env) -> None:
    """Rewrite the paired file with CSV-hostile candidates (delimiters, quotes, newlines, leading = + - @)."""
    directs = ['=SUM(1;2), "q" {}', "-1,5; x {}", "dogrudan; a,b \"c\"\nikinci satir {}", "@h {}", "+1 ; {}"]
    rows = []
    for n, item in enumerate(all_ids()):
        row = paired_row(item)
        row["direct_tr"] = directs[n % len(directs)].format(item)
        if n % 2:
            row["pivot_tr"] = f'"tirnak"; a,b\nikinci {item}'
        rows.append(row)
    write_lines(env.paired, list(rows))
    env.paired_by_id.clear()
    env.paired_by_id.update({r["id"]: r for r in rows})


def build_args(env: Env, *extra: str) -> list[str]:
    return [
        "build-key", "--paired", str(env.paired), "--template", str(env.template), "--test-ids", str(env.ids),
        "--diagnostics", str(env.diags), "--key-out", str(env.key), "--annotation-out", str(env.sheet), *extra,
    ]


def export_args(env: Env, annotations: Path, **over: Path) -> list[str]:
    paths = {"key": env.key, "paired": env.paired, "labels": env.labels, "lock": env.lock} | over
    return [
        "export", "--annotations", str(annotations), "--key", str(paths["key"]), "--paired", str(paths["paired"]),
        "--labels-out", str(paths["labels"]), "--lock-out", str(paths["lock"]),
    ]


def assert_clean(text: str, allow_systems: bool = False) -> None:
    assert text.isascii()
    assert not ID_RE.search(text), "item id leaked"
    assert not HEX_RE.search(text), "hash leaked"
    for marker in TEXT_MARKERS:
        assert marker not in text
    if allow_systems:  # export, reconstruct: system names only as per-verdict_system count labels
        for line in text.splitlines():
            if "DIRECT" in line or "PIVOT" in line:
                assert SYSTEM_TALLY_RE.fullmatch(line), "system name outside the tally line"
    else:
        assert "DIRECT" not in text and "PIVOT" not in text


def ok(cli: ModuleType, capsys: pytest.CaptureFixture[str], args: list[str], allow_systems: bool = False) -> str:
    capsys.readouterr()
    assert cli.main(args) == 0
    out, err = capsys.readouterr()
    assert err == ""
    assert_clean(out, allow_systems)
    return out


def refuse(cli: ModuleType, capsys: pytest.CaptureFixture[str], args: list[str]) -> str:
    capsys.readouterr()
    with pytest.raises(SystemExit) as info:
        cli.main(args)
    out, err = capsys.readouterr()
    assert out == ""
    assert info.value.code == 2
    assert err.count("\n") == 1 and err.endswith("\n"), err
    assert err.startswith("ERROR:")
    assert "Traceback" not in err
    assert_clean(err)
    return err
