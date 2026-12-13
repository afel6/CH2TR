"""reconstruct: recover the blind A/B mapping by exact text match with the prediction files (synthetic data only)."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

import pytest
from human_blind_data import (
    EXPECTED_COLUMNS,
    ID_RE,
    ROOT,
    TEXT_MARKERS,
    all_ids,
    ok,
    paired_row,
    read_csv,
    refuse,
    template_rows,
    write_csv,
    write_lines,
)

from ch2tr.evaluation.human_blind import (
    HumanBlindError,
    SlotMatch,
    reconstruct_mapping,
    reconstructed_records,
    sign_test_p,
)
from ch2tr.judging.calibration import label_problems
from ch2tr.utils.hashing import sha256_file

SLOTS = [row["slot_id"] for row in template_rows()]
GROUP_INDEXES = {
    "devtest_60": range(60),
    "diagnostic_40": range(60, 100),
    "all_100": range(100),
}
CYCLE = ("A", "B", "TIE", "REVIEW")
SYSTEM_LABELS = ("DIRECT", "PIVOT", "TIE", "REVIEW")
FLUENCY_A, FLUENCY_B = "monolingual_tr_fluency_A_1to5", "monolingual_tr_fluency_B_1to5"
SCOPE = "hop2_en_to_tr_and_monolingual_tr"
SYSTEMS = {"direct": "nllb_direct", "pivot": "nllb_pivot"}
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
REPORT_KEYS = {
    "schema_version", "method", "inputs", "rows", "match", "identical_slots", "orientation", "labels_sha256",
    "notes_withheld", "annotator", "summary",
}


# ---------------------------------------------------------------- synthetic case


def slot_item(i: int) -> str:
    """A fixed, non-identity slot -> item draw: 60 distinct devtest items, then 40 distinct diagnostics."""
    return f"flores_devtest_{(7 * i + 3) % 250:04d}" if i < 60 else f"diag_{(3 * (i - 60)) % 50 + 1:02d}"


def default_hyps() -> dict[str, tuple[str, str]]:
    """Raw (direct, pivot) hypotheses; both carry surrounding whitespace the match must strip."""
    return {i: (paired_row(i)["direct_tr"], paired_row(i)["pivot_tr"]) for i in all_ids()}


def at(values: tuple, i: int, value: object) -> tuple:
    return values[:i] + (value,) + values[i + 1:]


@dataclass(frozen=True)
class Case:
    root: Path
    hyps: dict[str, tuple[str, str]] = field(default_factory=default_hyps)
    items: tuple[str, ...] = tuple(slot_item(i) for i in range(100))
    a_direct: tuple[bool, ...] = tuple(i % 3 != 1 for i in range(100))
    verdicts: tuple[str, ...] = tuple(CYCLE[i % 4] for i in range(100))
    fluency: tuple[tuple[str, str], ...] = tuple((str(i % 5 + 1), str(5 if i % 3 == 1 else 1 + i % 2)) for i in range(100))
    notes: tuple[str, ...] = ("",) * 100
    cells: dict[int, dict[str, str]] = field(default_factory=dict)  # sent-cell overrides, in both CSVs

    def path(self, name: str) -> Path:
        return self.root / "in" / name


def candidates(case: Case, i: int) -> tuple[str, str]:
    direct, pivot = (text.strip() for text in case.hyps[case.items[i]])
    return (direct, pivot) if case.a_direct[i] else (pivot, direct)


def sent_rows(case: Case) -> list[dict[str, str]]:
    rows = []
    for i, row in enumerate(template_rows()):
        a, b = candidates(case, i)
        if i == 5:  # surrounding whitespace in the sheet cell is stripped before matching
            a = f"  {a} "
        rows.append(row | {"candidate_A_tr": a, "candidate_B_tr": b} | case.cells.get(i, {}))
    return rows


def filled_rows(case: Case) -> list[dict[str, str]]:
    return [
        row | {"overall_blind_verdict": case.verdicts[i], FLUENCY_A: case.fluency[i][0], FLUENCY_B: case.fluency[i][1],
               "notes": case.notes[i]}
        for i, row in enumerate(sent_rows(case))
    ]


def write_manifest(case: Case, side: str, sha: str | None = None) -> None:
    digest = sha256_file(case.path(f"{side}.jsonl")) if sha is None else sha
    manifest = {"system": SYSTEMS[side], "predictions_sha256": digest, "num_outputs": 300}
    case.path(f"{side}-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def write_predictions(case: Case, side: str, rows: list[dict[str, object]] | None = None) -> None:
    k = 0 if side == "direct" else 1
    default = [{"id": item, "system": SYSTEMS[side], "hypothesis": pair[k], "latency_ms": 1} for item, pair in case.hyps.items()]
    write_lines(case.path(f"{side}.jsonl"), default if rows is None else rows)
    write_manifest(case, side)


def prediction_rows(case: Case, side: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in case.path(f"{side}.jsonl").read_text("utf-8").splitlines()]


def make(tmp_path: Path, **over: object) -> Case:
    case = Case(root=tmp_path / "w", **over)  # type: ignore[arg-type]
    for side in SYSTEMS:
        write_predictions(case, side)
    write_csv(case.path("received.csv"), EXPECTED_COLUMNS, sent_rows(case))
    write_csv(case.path("filled.csv"), EXPECTED_COLUMNS, filled_rows(case))
    return case


def identical_case(tmp_path: Path, slot: int, fluency: tuple[str, str] = ("3", "3")) -> Case:
    """The slot's item has the same direct and pivot hypothesis once stripped."""
    base = Case(root=tmp_path)
    hyps = default_hyps() | {base.items[slot]: ("  ortak ceviri x ", "ortak ceviri x\n")}
    return make(tmp_path, hyps=hyps, fluency=at(base.fluency, slot, fluency))


def paired_rows(case: Case) -> list[dict[str, str]]:
    return [paired_row(item) | {"direct_tr": d, "pivot_tr": p} for item, (d, p) in case.hyps.items()]


def write_paired(case: Case, rows: list[dict[str, str]] | None = None) -> Path:
    path = case.path("paired.jsonl")
    write_lines(path, paired_rows(case) if rows is None else rows)  # type: ignore[arg-type]
    return path


def args(case: Case, out: Path, *extra: str) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    return [
        "reconstruct", "--annotations", str(case.path("filled.csv")), "--received", str(case.path("received.csv")),
        "--direct-predictions", str(case.path("direct.jsonl")), "--pivot-predictions", str(case.path("pivot.jsonl")),
        "--direct-manifest", str(case.path("direct-manifest.json")),
        "--pivot-manifest", str(case.path("pivot-manifest.json")),
        "--labels-out", str(out / "labels.jsonl"), "--lock-out", str(out / "labels.sha256"),
        "--report-out", str(out / "report.json"), *extra,
    ]


def run_ok(cli: ModuleType, capsys: pytest.CaptureFixture[str], argv: list[str]) -> str:
    return ok(cli, capsys, argv, allow_systems=True)


def refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], case: Case, out: Path, *extra: str) -> str:
    err = refuse(cli, capsys, args(case, out, *extra))
    assert not any(out.iterdir()), "a refusal wrote a file"
    return err


def labels_of(out: Path) -> list[dict[str, str]]:
    return [json.loads(line) for line in (out / "labels.jsonl").read_text("utf-8").splitlines()]


def report_of(out: Path) -> dict[str, object]:
    return json.loads((out / "report.json").read_bytes().decode("utf-8"))


# ---------------------------------------------------------------- independent oracle (from the spec)


def expected_system(verdict: str, a_direct: bool) -> str:
    if verdict in ("TIE", "REVIEW"):
        return verdict
    a_system, b_system = ("DIRECT", "PIVOT") if a_direct else ("PIVOT", "DIRECT")
    return a_system if verdict == "A" else b_system


def exact_sign_p(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / 2**n)


def mean(values: list[int]) -> float:
    return round(sum(values) / len(values), 4)


def expected_summary(case: Case, indexes: range) -> dict[str, object]:
    verdicts = [case.verdicts[i] for i in indexes]
    systems = [expected_system(case.verdicts[i], case.a_direct[i]) for i in indexes]
    fa = [int(case.fluency[i][0]) for i in indexes]
    fb = [int(case.fluency[i][1]) for i in indexes]
    direct_f = [a if case.a_direct[i] else b for i, a, b in zip(indexes, fa, fb)]
    pivot_f = [b if case.a_direct[i] else a for i, a, b in zip(indexes, fa, fb)]
    dw, pw = systems.count("DIRECT"), systems.count("PIVOT")
    return {
        "n": len(indexes),
        "positional_verdicts": {v: verdicts.count(v) for v in CYCLE},
        "system_verdicts": {v: systems.count(v) for v in SYSTEM_LABELS},
        "fluency_positional": {"A_mean": mean(fa), "B_mean": mean(fb)},
        "fluency_by_system": {"DIRECT_mean": mean(direct_f), "PIVOT_mean": mean(pivot_f)},
        "sign_test": {"direct_wins": dw, "pivot_wins": pw, "ties_and_review_excluded": len(indexes) - dw - pw,
                      "p_two_sided": exact_sign_p(dw, pw)},
    }


def unused_devtest_item(case: Case) -> str:
    return next(i for i in all_ids() if i.startswith("flores_") and i not in case.items)


# ---------------------------------------------------------------- happy path


def test_happy_path_recovers_every_slot(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path)
    out = tmp_path / "out"
    stdout = run_ok(cli, capsys, args(case, out))
    labels = labels_of(out)
    assert [r["id"] for r in labels] == list(case.items)
    assert [r["verdict_system"] for r in labels] == [expected_system(v, d) for v, d in zip(case.verdicts, case.a_direct)]
    assert all(r == {"id": r["id"], "annotator": "Rxd3", "scope": SCOPE, "verdict_system": r["verdict_system"], "notes": ""}
               for r in labels)
    assert (out / "labels.sha256").read_bytes() == (sha256_file(out / "labels.jsonl") + "\n").encode()
    systems = [r["verdict_system"] for r in labels]
    lines = stdout.splitlines()
    assert len(lines) == 3
    assert lines[0] == ("reconstruct OK: 100 rows (60 devtest_60, 40 diagnostic_40); "
                        "match unique=100 identical_candidates=0 ambiguous=0 unmatched=0")
    assert lines[1] == "verdict_system " + " ".join(f"{s}={systems.count(s)}" for s in SYSTEM_LABELS)
    assert lines[2].startswith("wrote ")


def test_happy_path_report(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path)
    out = tmp_path / "out"
    run_ok(cli, capsys, args(case, out))
    report = report_of(out)
    assert set(report) == REPORT_KEYS
    assert report["schema_version"] == 1 and report["rows"] == 100 and report["annotator"] == "Rxd3"
    assert isinstance(report["method"], str) and report["method"]
    assert report["match"] == {"unique": 100, "identical_candidates": 0, "ambiguous": 0, "unmatched": 0}
    assert report["identical_slots"] == []
    assert report["orientation"] == {
        group: {"A=DIRECT": sum(case.a_direct[i] for i in idx), "A=PIVOT": sum(not case.a_direct[i] for i in idx)}
        for group, idx in GROUP_INDEXES.items() if group != "all_100"
    }
    assert report["labels_sha256"] == sha256_file(out / "labels.jsonl")
    assert report["notes_withheld"] == 0
    assert report["inputs"] == {
        "annotations_sha256": sha256_file(case.path("filled.csv")),
        "received_sha256": sha256_file(case.path("received.csv")),
        "direct_predictions_sha256": sha256_file(case.path("direct.jsonl")),
        "pivot_predictions_sha256": sha256_file(case.path("pivot.jsonl")),
        "direct_manifest": case.path("direct-manifest.json").resolve().as_posix(),
        "pivot_manifest": case.path("pivot-manifest.json").resolve().as_posix(),
        "paired_sha256": None,
        "paired_equal_items": None,
    }
    assert report["summary"] == {group: expected_summary(case, idx) for group, idx in GROUP_INDEXES.items()}
    devtest = report["summary"]["devtest_60"]  # the case tells a swapped orientation apart
    assert devtest["fluency_by_system"]["DIRECT_mean"] != devtest["fluency_positional"]["A_mean"]
    assert devtest["sign_test"]["ties_and_review_excluded"] == 30


def test_labels_pass_label_problems(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path)
    out = tmp_path / "out"
    run_ok(cli, capsys, args(case, out))
    assert label_problems(out / "labels.jsonl", out / "labels.sha256", 50, 100) == []


def test_report_is_deterministic_and_carries_no_text(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = make(tmp_path, notes=at(("",) * 100, 3, "aday metni"))
    first, second = tmp_path / "out1", tmp_path / "out2"
    run_ok(cli, capsys, args(case, first))
    run_ok(cli, capsys, args(case, second))
    raw = (first / "report.json").read_bytes()
    assert raw == (second / "report.json").read_bytes()
    assert raw == (json.dumps(json.loads(raw), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    for direct, pivot in case.hyps.values():
        assert direct.strip().encode() not in raw and pivot.strip().encode() not in raw
    text = raw.decode("utf-8")
    assert b"aday metni" not in raw
    assert not ID_RE.search(text)
    assert not ISO_DATE.search(text)
    for marker in TEXT_MARKERS:
        assert marker not in text


def test_fluency_with_surrounding_spaces_accepted(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    fluency = at(Case(root=tmp_path).fluency, 0, (" 4 ", "2\t"))
    case = make(tmp_path, fluency=fluency)
    out = tmp_path / "out"
    run_ok(cli, capsys, args(case, out))
    expected = Case(root=tmp_path, fluency=at(fluency, 0, ("4", "2")))
    assert report_of(out)["summary"]["devtest_60"] == expected_summary(expected, GROUP_INDEXES["devtest_60"])


# ---------------------------------------------------------------- notes


def test_notes_are_withheld_and_counted(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    base = Case(root=tmp_path)
    notes = at(at(at(base.notes, 2, candidates(base, 2)[0]), 50, "aday B daha iyi"), 70, "   ")
    case = make(tmp_path, notes=notes)
    out = tmp_path / "out"
    run_ok(cli, capsys, args(case, out))
    assert all(r["notes"] == "" for r in labels_of(out))
    assert candidates(base, 2)[0].encode() not in (out / "labels.jsonl").read_bytes()
    assert report_of(out)["notes_withheld"] == 3  # a whitespace-only note is non-empty too


# ---------------------------------------------------------------- identical candidates


@pytest.mark.parametrize("slot", [30, 31])  # verdicts TIE and REVIEW
def test_identical_candidates_refused_without_flag(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, slot: int
) -> None:
    err = refused(cli, capsys, identical_case(tmp_path, slot), tmp_path / "out")
    assert SLOTS[slot] in err and "--accept-identical-ties" in err


@pytest.mark.parametrize("slot", [30, 31])
def test_identical_candidates_accepted_with_flag(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, slot: int
) -> None:
    case = identical_case(tmp_path, slot)
    out = tmp_path / "out"
    stdout = run_ok(cli, capsys, args(case, out, "--accept-identical-ties"))
    assert "match unique=99 identical_candidates=1 ambiguous=0 unmatched=0" in stdout
    labels = labels_of(out)
    assert labels[slot]["verdict_system"] == case.verdicts[slot] and labels[slot]["id"] == case.items[slot]
    assert set(labels[slot]) == {"id", "annotator", "scope", "verdict_system", "notes"}
    report = report_of(out)
    assert report["identical_slots"] == [SLOTS[slot]]
    assert report["match"] == {"unique": 99, "identical_candidates": 1, "ambiguous": 0, "unmatched": 0}
    devtest = report["orientation"]["devtest_60"]
    expected_direct = sum(case.a_direct[i] for i in range(60) if i != slot)
    assert devtest == {"A=DIRECT": expected_direct, "A=PIVOT": 59 - expected_direct}  # no orientation invented
    assert report["summary"]["devtest_60"]["fluency_by_system"] == expected_summary(case, range(60))["fluency_by_system"]


def test_identical_candidates_with_unequal_fluency_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = identical_case(tmp_path, 30, ("3", "4"))
    assert SLOTS[30] in refused(cli, capsys, case, tmp_path / "out", "--accept-identical-ties")


def test_labels_encoding_refused_before_identical_fluency(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = identical_case(tmp_path, 30, ("3", "4"))
    err = refused(cli, capsys, case, tmp_path / "out", "--accept-identical-ties", "--annotator", "\ud800")
    assert "UTF-8" in err and SLOTS[30] not in err


def test_identical_records_need_tie_or_review() -> None:
    match = SlotMatch("blind_devtest_001", "devtest_60", "identical_candidates", "flores_devtest_0001",
                      "undetermined_identical_candidates")
    with pytest.raises(HumanBlindError):
        reconstructed_records(["A"], [match], "Rxd3")
    assert reconstructed_records(["TIE"], [match], "Rxd3")[0]["verdict_system"] == "TIE"


# ---------------------------------------------------------------- match failures


def test_unmatched_row_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path, cells={7: {"candidate_A_tr": "baska bir metin"}})
    err = refused(cli, capsys, case, tmp_path / "out")
    assert SLOTS[7] in err and "1 unmatched" in err and "0 ambiguous" in err
    assert "baska" not in err


def test_row_matching_only_another_split_is_unmatched(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    hyps = default_hyps()
    diag_d, diag_p = (t.strip() for t in hyps["diag_49"])
    case = make(tmp_path, cells={3: {"candidate_A_tr": diag_d, "candidate_B_tr": diag_p}})
    err = refused(cli, capsys, case, tmp_path / "out")
    assert SLOTS[3] in err and "1 unmatched" in err


def test_ambiguous_row_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    base = Case(root=tmp_path)
    hyps = default_hyps() | {unused_devtest_item(base): default_hyps()[base.items[10]]}
    case = make(tmp_path, hyps=hyps)
    err = refused(cli, capsys, case, tmp_path / "out")
    assert SLOTS[10] in err and "1 ambiguous" in err and "0 unmatched" in err


def test_item_matched_by_two_rows_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    base = Case(root=tmp_path)
    case = make(tmp_path, items=at(base.items, 21, base.items[20]))
    err = refused(cli, capsys, case, tmp_path / "out")
    assert SLOTS[20] in err and SLOTS[21] in err


def test_item_reuse_refused_before_unmatched_row(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    base = Case(root=tmp_path)
    case = make(tmp_path, items=at(base.items, 21, base.items[20]), cells={7: {"candidate_A_tr": "baska bir metin"}})
    err = refused(cli, capsys, case, tmp_path / "out")
    assert "match the same item" in err and SLOTS[21] in err
    assert "unmatched" not in err and SLOTS[7] not in err


def test_mapping_strips_hypotheses_and_cells() -> None:
    rows = [{"slot_id": "blind_devtest_001", "split_group": "devtest_60", "candidate_A_tr": " p1 ", "candidate_B_tr": "d1"}]
    direct = {"flores_devtest_0001": "  d1\n", "flores_devtest_0002": "d2", "diag_01": "d1"}
    pivot = {"flores_devtest_0001": "p1 ", "flores_devtest_0002": "p2", "diag_01": "p1"}
    match = reconstruct_mapping(rows, direct, pivot)[0]
    assert (match.status, match.item_id, match.orientation) == ("unique", "flores_devtest_0001", "A=PIVOT")


# ---------------------------------------------------------------- prediction files


@pytest.mark.parametrize("side", list(SYSTEMS))
def test_predictions_not_named_by_manifest_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, side: str
) -> None:
    case = make(tmp_path)
    write_manifest(case, side, sha="0" * 64)
    assert "manifest" in refused(cli, capsys, case, tmp_path / "out")


@pytest.mark.parametrize("side", list(SYSTEMS))
def test_manifest_that_is_not_json_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, side: str
) -> None:
    case = make(tmp_path)
    case.path(f"{side}-manifest.json").write_bytes(b"{not json")
    refused(cli, capsys, case, tmp_path / "out")


@pytest.mark.parametrize("side", list(SYSTEMS))
@pytest.mark.parametrize("position", [0, 150, -1])  # first, middle and last of 300 rows
def test_wrong_system_field_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, side: str, position: int
) -> None:
    case = make(tmp_path)
    other = SYSTEMS["pivot" if side == "direct" else "direct"]
    rows = prediction_rows(case, side)
    rows[position] = rows[position] | {"system": other}
    write_predictions(case, side, rows)
    assert SYSTEMS[side] in refused(cli, capsys, case, tmp_path / "out")


def test_wrong_system_refused_before_duplicate_id_and_manifest(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = make(tmp_path)
    direct = prediction_rows(case, "direct")
    write_predictions(case, "direct", [*direct, direct[-1]])
    pivot = prediction_rows(case, "pivot")
    write_predictions(case, "pivot", [*pivot[:-1], pivot[-1] | {"system": "nllb_direct"}])
    write_manifest(case, "direct", sha="0" * 64)
    err = refused(cli, capsys, case, tmp_path / "out")
    assert "nllb_pivot" in err and "duplicate" not in err and "manifest" not in err


def test_prediction_ids_refused_before_manifest(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = make(tmp_path)
    write_predictions(case, "pivot", [r for r in prediction_rows(case, "pivot") if r["id"] != "flores_devtest_0249"])
    write_manifest(case, "direct", sha="0" * 64)
    err = refused(cli, capsys, case, tmp_path / "out")
    assert "different ids" in err and "manifest" not in err


def test_default_run_manifests(cli: ModuleType) -> None:
    parsed = cli._parser().parse_args([
        "reconstruct", "--annotations", "a.csv", "--received", "b.csv",
        "--direct-predictions", "d.jsonl", "--pivot-predictions", "p.jsonl",
    ])
    assert parsed.direct_manifest == ROOT / "outputs/translations/nllb_direct/test_300/beam4/run-manifest.json"
    assert parsed.pivot_manifest == ROOT / "outputs/translations/nllb_pivot/test_300/beam4/run-manifest.json"


@pytest.mark.parametrize("side", list(SYSTEMS))
def test_prediction_id_sets_that_differ_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, side: str
) -> None:
    case = make(tmp_path)
    rows = [r for r in prediction_rows(case, side) if r["id"] != "flores_devtest_0249"]  # an id no slot uses
    write_predictions(case, side, rows)
    refused(cli, capsys, case, tmp_path / "out")


def test_duplicate_prediction_id_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path)
    rows = prediction_rows(case, "pivot")
    write_predictions(case, "pivot", [*rows, rows[-1]])
    refused(cli, capsys, case, tmp_path / "out")


# ---------------------------------------------------------------- paired file


def test_matching_paired_file_is_recorded(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path)
    paired = write_paired(case)
    out = tmp_path / "out"
    run_ok(cli, capsys, args(case, out, "--paired", str(paired)))
    inputs = report_of(out)["inputs"]
    assert inputs["paired_sha256"] == sha256_file(paired) and inputs["paired_equal_items"] == 300


def test_paired_file_differing_only_by_surrounding_whitespace_accepted(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = make(tmp_path)
    rows = [row | {"direct_tr": f" \t{row['direct_tr']}\n", "pivot_tr": f"{row['pivot_tr']}  "} for row in paired_rows(case)]
    paired = write_paired(case, rows)
    out = tmp_path / "out"
    run_ok(cli, capsys, args(case, out, "--paired", str(paired)))
    assert report_of(out)["inputs"]["paired_equal_items"] == 300


@pytest.mark.parametrize("how", ["pivot_differs", "direct_differs", "item_missing"])
def test_paired_file_that_disagrees_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, how: str
) -> None:
    case = make(tmp_path)
    rows = paired_rows(case)
    if how == "item_missing":
        rows = rows[:-1]
    else:
        rows[0] = rows[0] | {how.split("_")[0] + "_tr": "farkli ceviri"}
    paired = write_paired(case, rows)
    refused(cli, capsys, case, tmp_path / "out", "--paired", str(paired))


# ---------------------------------------------------------------- sheet checks


def test_received_file_that_differs_refused(cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    case = make(tmp_path)
    header, rows, delimiter = read_csv(case.path("received.csv"))
    rows[40] = rows[40] | {"candidate_B_tr": rows[40]["candidate_B_tr"] + " x"}
    write_csv(case.path("received.csv"), header, rows, delimiter)
    assert SLOTS[40] in refused(cli, capsys, case, tmp_path / "out")


def test_received_same_file_as_annotations_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    case = make(tmp_path)
    argv = args(case, tmp_path / "out")
    argv[argv.index("--received") + 1] = str(case.path("filled.csv"))
    refuse(cli, capsys, argv)


@pytest.mark.parametrize("column", [FLUENCY_A, FLUENCY_B])
@pytest.mark.parametrize("value", ["", "x", "3.5", "0", "6", "-1"])
def test_fluency_out_of_range_or_not_integer_refused(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, column: str, value: str
) -> None:
    base = Case(root=tmp_path)
    pair = (value, base.fluency[12][1]) if column == FLUENCY_A else (base.fluency[12][0], value)
    case = make(tmp_path, fluency=at(base.fluency, 12, pair))
    err = refused(cli, capsys, case, tmp_path / "out")
    assert SLOTS[12] in err and column in err


# ---------------------------------------------------------------- outputs


@pytest.mark.parametrize("target", ["labels.jsonl", "labels.sha256", "report.json"])
def test_never_overwrites_an_output(
    cli: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, target: str
) -> None:
    case = make(tmp_path)
    out = tmp_path / "out"
    argv = args(case, out)
    (out / target).write_bytes(b"existing\n")
    err = refuse(cli, capsys, argv)
    assert "already exists" in err and ("removed the new" in err) == (target != "labels.jsonl")
    assert (out / target).read_bytes() == b"existing\n"
    assert [p.name for p in out.iterdir()] == [target]  # nothing new is left behind


def test_missing_required_option_is_one_error_line(cli: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    refuse(cli, capsys, ["reconstruct", "--annotations", "x.csv"])


def test_manifest_path_inside_the_repo_is_repo_relative(cli: ModuleType) -> None:
    path = ROOT / "outputs/translations/nllb_direct/test_300/beam4/run-manifest.json"
    assert cli._repo_path(path) == "outputs/translations/nllb_direct/test_300/beam4/run-manifest.json"


# ---------------------------------------------------------------- sign test


@pytest.mark.parametrize(
    ("wins", "losses", "p"),
    [(10, 0, 0.001953125), (0, 10, 0.001953125), (5, 5, 1.0), (0, 0, 1.0), (7, 0, 0.015625), (8, 2, 0.109375)],
)
def test_sign_test_p(wins: int, losses: int, p: float) -> None:
    assert sign_test_p(wins, losses) == p
