#!/usr/bin/env python3
"""Human blind A/B labels: private key and annotation CSV, key-free check, locked label export.

build-key  (key holder, once) draws 60 devtest + 40 diagnostic items from the council's paired file into the
           blank template's slots and writes the unblinding key and the annotator's CSV (both outside git or
           git-ignored).
check      (annotator) runs every key-free check on the filled CSV; --received also compares it with the CSV
           as sent. Writes nothing.
export     (key holder) checks the filled CSV against the key and the paired file, then writes the human labels
           and their sha256 lock.
reconstruct (no key) recovers each slot's item and A/B orientation by exact text match of its two candidates with
           the two prediction files their run manifests name, refuses any row that does not match exactly one item,
           then writes the human labels, their sha256 lock and an audit report (hashes and counts, no text).

Every refusal is one `ERROR:` line and exit 2; output never shows candidate text, item ids, hashes or which
system a slot holds.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, NoReturn, Sequence, TypeVar

from ch2tr.evaluation.human_blind import (
    DELIMITERS,
    DEVTEST_GROUP,
    DIAG_GROUP,
    MATCH_STATUSES,
    POSITIONAL_VERDICTS,
    PREDICTION_SYSTEMS,
    HumanBlindError,
    SlotMatch,
    annotation_csv,
    build_key,
    check_identical_fluency,
    check_mapping,
    check_paired,
    check_prediction_ids,
    check_prediction_systems,
    check_verdicts,
    compare_received,
    draw_pools,
    draw_slots,
    export_records,
    fluency_scores,
    formula_like_slots,
    index_paired,
    index_predictions,
    parse_csv,
    reconstruct_mapping,
    reconstructed_records,
    reconstruction_report,
    reconstruction_summary,
    sheet_rows,
    template_rows,
    withheld_notes,
)
from ch2tr.judging.kappa import LABELS as VERDICT_SYSTEMS
from ch2tr.utils.hashing import read_jsonl, sha256_file
from ch2tr.utils.logging import die

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "evals/human_blind_template.csv"
DEFAULT_KEY_IN_HOME = Path("ch2tr_private/human_blind_key.json")
GIT = "git"
GIT_TIMEOUT_SECONDS = 60
GIT_NOT_A_REPO_EXIT = 128
GIT_NOT_IGNORED_EXIT = 1  # git check-ignore: the path is not ignored
BANNER = "Key holder only. Send ONLY the annotation CSV to the annotator. Never send, upload or commit the key."
MANIFEST_DIR = {
    "direct": "outputs/translations/nllb_direct/test_300/beam4",
    "pivot": "outputs/translations/nllb_pivot/test_300/beam4",
}
T = TypeVar("T")


def _shown(path: Path) -> str:
    return ascii(str(path))


def _read_problem(exc: OSError, path: Path, role: str) -> str:
    if isinstance(exc, FileNotFoundError):
        return f"{role} not found: {_shown(path)}"
    if isinstance(exc, IsADirectoryError) or os.path.isdir(path):  # Windows reports a folder as PermissionError
        return f"the {role} path is a folder, not a file: {_shown(path)}"
    if isinstance(exc, PermissionError):
        return f"no permission to read the {role}: {_shown(path)}"
    return f"cannot read the {role}: {_shown(path)}"


def _read(path: Path, role: str, reader: Callable[[Path], T]) -> T:
    try:
        return reader(path)
    except OSError as exc:
        die(_read_problem(exc, path, role))


def _read_jsonl(path: Path, role: str) -> list[dict[str, Any]]:
    try:
        return _read(path, role, read_jsonl)
    except (ValueError, RecursionError):  # bad or absurdly nested JSON, a non-object line, non-UTF-8 bytes
        die(f"the {role} is not UTF-8 JSONL with one object per line: {_shown(path)}")


def _load_json(path: Path, role: str) -> Any:
    try:
        return json.loads(_read(path, role, Path.read_bytes).decode("utf-8"))
    except (ValueError, RecursionError):  # not UTF-8, not JSON, or absurdly nested JSON
        die(f"the {role} is not UTF-8 JSON: {_shown(path)}")


def _key_path(given: Path | None) -> Path:
    if given is not None:
        return given
    try:
        return Path.home() / DEFAULT_KEY_IN_HOME
    except RuntimeError:  # no home folder can be found
        die("cannot find the home folder for the default key path; pass the key path explicitly")


def _template(path: Path) -> list[dict[str, str]]:
    try:
        return template_rows(parse_csv(_read(path, "template", Path.read_bytes)))
    except HumanBlindError as exc:
        die(f"template {_shown(path)}: {exc}")


def _sheet(path: Path, role: str, template: list[dict[str, str]]) -> list[dict[str, str]]:
    try:
        return sheet_rows(parse_csv(_read(path, role, Path.read_bytes)), template)
    except HumanBlindError as exc:
        die(f"{role}: {exc}")


def _git(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in `folder` with English messages. OSError means git cannot be run."""
    try:
        return subprocess.run(
            [GIT, "-C", str(folder), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=GIT_TIMEOUT_SECONDS,
            env={**os.environ, "LC_ALL": "C"},
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise HumanBlindError("git did not answer in time; refusing to write private files") from None


def _has_git_marker(folder: Path) -> bool:
    try:
        os.lstat(folder / ".git")
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True  # cannot tell: fail closed
    return True


def guard_private_path(path: Path) -> None:
    """Refuse an absolute output path git could pick up: inside a git work tree it must be git-ignored; when git
    cannot be run, any `.git` above it refuses (fail closed)."""
    refusal = f"{_shown(path)} is inside a git work tree and not git-ignored; refusing to write a private file there"
    anchor = next((p for p in path.parents if os.path.isdir(p)), None)
    if anchor is None:
        raise HumanBlindError(f"no existing folder above {_shown(path)}")
    try:
        top = _git(anchor, "rev-parse", "--show-toplevel")
    except OSError:
        if any(_has_git_marker(p) for p in (anchor, *anchor.parents)):
            raise HumanBlindError(f"git cannot be run and {_shown(path)} is under a .git folder; refusing") from None
        return
    if top.returncode == GIT_NOT_A_REPO_EXIT and "not a git repository" in top.stderr:
        return
    if top.returncode != 0:
        raise _cannot_inspect(anchor, top.returncode)
    work_tree = Path(top.stdout.rstrip("\r\n")).resolve()
    try:
        relative = path.relative_to(work_tree)
        ignored = _git(work_tree, "check-ignore", "-q", "--", relative.as_posix())
    except (ValueError, OSError):  # not inside the work tree git named, or git stopped running
        raise _cannot_inspect(anchor, None) from None
    if ignored.returncode == GIT_NOT_IGNORED_EXIT:
        raise HumanBlindError(refusal)
    if ignored.returncode != 0:
        raise _cannot_inspect(anchor, ignored.returncode)


def _cannot_inspect(folder: Path, exit_code: int | None) -> HumanBlindError:
    code = "" if exit_code is None else f" (exit {exit_code})"
    return HumanBlindError(f"git could not inspect {_shown(folder)}{code}; refusing to write a private file there")


def _create(path: Path, data: bytes) -> None:
    """Exclusive create; a failed write leaves no partial file."""
    handle = path.open("xb")
    try:
        with handle:
            handle.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def _write_problem(path: Path, exc: OSError) -> str:
    if isinstance(exc, FileExistsError) or os.path.lexists(path):  # Windows reports a folder as PermissionError
        return f"{_shown(path)} already exists; refusing to overwrite it"
    if isinstance(exc, FileNotFoundError):
        return f"the folder for {_shown(path)} does not exist"
    if isinstance(exc, PermissionError):
        return f"no permission to write {_shown(path)}"
    return f"cannot write {_shown(path)}"


def _create_files(files: Sequence[tuple[Path, Callable[[], bytes]]]) -> None:
    """Create new files in order, each file's bytes made after the files before it exist; if one cannot be created
    the files made before it are removed, so a rerun starts clean."""
    made: list[Path] = []
    for path, data in files:
        try:
            _create(path, data())
        except OSError as exc:
            die(_removed(_write_problem(path, exc), made))
        made.append(path)


def _removed(problem: str, made: list[Path]) -> str:
    if not made:
        return problem
    shown = ", ".join(_shown(path) for path in made)
    try:
        for path in made:
            path.unlink()
    except OSError:
        return f"{problem}; could not remove the new {shown}"
    return f"{problem}; removed the new {shown}"


def _label_bytes(records: list[dict[str, str]], what: str) -> bytes:
    return _utf8("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records), what)


def _write_labels(args: argparse.Namespace, labels: bytes, *after: tuple[Path, Callable[[], bytes]]) -> None:
    """Create the labels, then their sha256 lock, then any files `after`."""
    lock = (args.lock_out, lambda: (sha256_file(args.labels_out) + "\n").encode())
    _create_files([(args.labels_out, lambda: labels), lock, *after])


def _utf8(text: str, what: str) -> bytes:
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        die(f"{what} cannot be written as UTF-8")


def _same_file(first: Path, second: Path) -> bool:
    try:
        return os.path.samefile(first, second)
    except OSError:
        die(f"cannot compare {_shown(first)} with {_shown(second)}")


def _user_path(text: str) -> Path:
    """A path option with `~` expanded (PowerShell 5.1 passes it literally)."""
    try:
        return Path(text).expanduser()
    except RuntimeError:  # no home folder can be found
        raise argparse.ArgumentTypeError(f"cannot find the home folder for {ascii(text)}") from None


def _group_counts(rows: list[dict[str, str]]) -> str:
    counts = Counter(row["split_group"] for row in rows)
    return f"{counts[DEVTEST_GROUP]} {DEVTEST_GROUP}, {counts[DIAG_GROUP]} {DIAG_GROUP}"


def _tally(values: list[str], labels: Sequence[str]) -> str:
    counts = Counter(values)
    return " ".join(f"{label}={counts[label]}" for label in labels)


def _build_key(args: argparse.Namespace) -> None:
    key_out, sheet_out = _key_path(args.key_out).resolve(), args.annotation_out.resolve()
    key_dir, sheet_dir = key_out.parent, sheet_out.parent
    if key_dir == sheet_dir or key_dir in sheet_dir.parents or sheet_dir in key_dir.parents:
        raise HumanBlindError("the key and the annotation CSV need separate folders, neither inside the other")
    guard_private_path(key_out)
    guard_private_path(sheet_out)
    paired = index_paired(_read_jsonl(args.paired, "paired file"))
    template = _template(args.template)
    devtest, diag = draw_pools(
        _read_jsonl(args.test_ids, "test ids file"), paired, _read_jsonl(args.diagnostics, "diagnostics file")
    )
    key = build_key(
        draw_slots(template, devtest, diag, secrets.SystemRandom()),
        paired,
        created_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        template_sha256=_read(args.template, "template", sha256_file),
        paired_sha256=_read(args.paired, "paired file", sha256_file),
        delimiter=args.delimiter,
    )
    for path in (key_out, sheet_out):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            die(f"cannot create the folder for {_shown(path)}")
    key_bytes = (json.dumps(key, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    sheet_bytes = annotation_csv(key, paired)
    _create_files([(key_out, lambda: key_bytes), (sheet_out, lambda: sheet_bytes)])
    identical = sum(slot["identical"] for slot in key["slots"])
    print(f"build-key OK: {len(key['slots'])} slots ({_group_counts(key['slots'])}); {identical} with identical candidates")
    print(f"formula-like candidates (start with = + - @): {formula_like_slots(key, paired)} slots")
    print(BANNER)


def _check(args: argparse.Namespace) -> None:
    template = _template(TEMPLATE)
    rows = _sheet(args.annotations, "annotations", template)
    verdicts = check_verdicts(rows)
    received = ""
    if args.received is not None:
        _compare_with_received(args, rows, template)
        received = "; unchanged cells match the received file"
    print(f"check OK: {len(rows)} slots ({_group_counts(rows)}); verdicts {_tally(verdicts, POSITIONAL_VERDICTS)}{received}")


def _export(args: argparse.Namespace) -> None:
    template = _template(TEMPLATE)
    rows = _sheet(args.annotations, "annotations", template)
    verdicts = check_verdicts(rows)
    key = _load_json(_key_path(args.key), "key file")
    paired_sha256 = _read(args.paired, "paired file", sha256_file)
    paired = index_paired(_read_jsonl(args.paired, "paired file"))
    records = export_records(rows, verdicts, key, paired, paired_sha256=paired_sha256, annotator=args.annotator)
    _write_labels(args, _label_bytes(records, "the annotator name or an item id of the key"))
    systems = _tally([record["verdict_system"] for record in records], VERDICT_SYSTEMS)
    print(f"export OK: {len(records)} labels ({_group_counts(rows)}); verdict_system {systems}")


def _repo_path(path: Path) -> str:
    """A path as the report records it: repo-relative POSIX inside the repo, else absolute POSIX."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _compare_with_received(args: argparse.Namespace, rows: list[dict[str, str]], template: list[dict[str, str]]) -> None:
    received = _sheet(args.received, "received file", template)  # reports a missing or unreadable file
    if _same_file(args.annotations, args.received):
        raise HumanBlindError("--received is the same file as --annotations; pass the untouched CSV as sent")
    compare_received(rows, received)


def _sheet_inputs(args: argparse.Namespace) -> tuple[list[dict[str, str]], list[str], list[tuple[int, int]]]:
    """The filled sheet's rows, verdicts and fluency scores, after comparing it with the CSV as sent."""
    template = _template(TEMPLATE)
    rows = _sheet(args.annotations, "annotations", template)
    _compare_with_received(args, rows, template)
    return rows, check_verdicts(rows), fluency_scores(rows)


def _prediction_rows(args: argparse.Namespace, side: str) -> tuple[list[dict[str, Any]], str]:
    """One system's prediction rows and file sha256."""
    path, role = getattr(args, f"{side}_predictions"), f"{side} predictions file"
    return _read_jsonl(path, role), _read(path, role, sha256_file)


def _check_manifest(args: argparse.Namespace, side: str, digest: str) -> None:
    manifest = _load_json(getattr(args, f"{side}_manifest"), f"{side} run manifest")
    if not isinstance(manifest, dict) or manifest.get("predictions_sha256") != digest:
        raise HumanBlindError(f"the {side} predictions file is not the one its run manifest names")


def _paired_inputs(path: Path | None, direct: dict[str, str], pivot: dict[str, str]) -> tuple[str | None, int | None]:
    if path is None:
        return None, None
    digest = _read(path, "paired file", sha256_file)
    return digest, check_paired(index_paired(_read_jsonl(path, "paired file")), direct, pivot)


def _prediction_inputs(args: argparse.Namespace) -> tuple[dict[str, str], dict[str, str], dict[str, Any]]:
    """Both systems' hypotheses and the report's input record (hashes and manifest paths)."""
    files = {side: _prediction_rows(args, side) for side in MANIFEST_DIR}
    for side, (rows, _) in files.items():
        check_prediction_systems(rows, PREDICTION_SYSTEMS[side.upper()], side)
    direct, pivot = (index_predictions(files[side][0], side) for side in MANIFEST_DIR)
    check_prediction_ids(direct, pivot)
    for side, (_, digest) in files.items():
        _check_manifest(args, side, digest)
    paired_sha256, paired_equal_items = _paired_inputs(args.paired, direct, pivot)
    inputs = {
        "annotations_sha256": _read(args.annotations, "annotations", sha256_file),
        "received_sha256": _read(args.received, "received file", sha256_file),
        "direct_predictions_sha256": files["direct"][1],
        "pivot_predictions_sha256": files["pivot"][1],
        "direct_manifest": _repo_path(args.direct_manifest),
        "pivot_manifest": _repo_path(args.pivot_manifest),
        "paired_sha256": paired_sha256,
        "paired_equal_items": paired_equal_items,
    }
    return direct, pivot, inputs


def _reconstruct(args: argparse.Namespace) -> None:
    rows, verdicts, fluency = _sheet_inputs(args)
    direct, pivot, inputs = _prediction_inputs(args)
    matches: list[SlotMatch] = reconstruct_mapping(rows, direct, pivot)
    check_mapping(matches, args.accept_identical_ties)
    records = reconstructed_records(verdicts, matches, args.annotator)
    labels = _label_bytes(records, "the annotator name or an item id")
    check_identical_fluency(matches, fluency)
    systems = [record["verdict_system"] for record in records]
    summary = reconstruction_summary(matches, verdicts, systems, fluency)
    report = reconstruction_report(
        inputs=inputs,
        matches=matches,
        summary=summary,
        labels_sha256=hashlib.sha256(labels).hexdigest(),
        notes_withheld=withheld_notes(rows),
        annotator=args.annotator,
    )
    report_bytes = _utf8(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", "a report path")
    _write_labels(args, labels, (args.report_out, lambda: report_bytes))
    print(f"reconstruct OK: {len(rows)} rows ({_group_counts(rows)}); match {_tally([m.status for m in matches], MATCH_STATUSES)}")
    print(f"verdict_system {_tally(systems, VERDICT_SYSTEMS)}")
    print(f"wrote {_shown(args.labels_out)}, {_shown(args.lock_out)}, {_shown(args.report_out)}")


class _Parser(argparse.ArgumentParser):
    """Usage errors are refusals too: one ASCII ERROR line, exit 2."""

    def error(self, message: str) -> NoReturn:
        die(message.encode("ascii", "backslashreplace").decode("ascii"))


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(description="Human blind A/B labels: build-key, check, export, reconstruct.")
    commands = parser.add_subparsers(dest="command", required=True)

    build = commands.add_parser("build-key", help="key holder: draw the slots, write the key and the annotation CSV")
    build.add_argument("--paired", type=_user_path, required=True, help="the judge council's paired JSONL")
    build.add_argument("--template", type=_user_path, default=TEMPLATE)
    build.add_argument("--test-ids", type=_user_path, default=ROOT / "data/splits/test_300.ids.jsonl")
    build.add_argument("--diagnostics", type=_user_path, default=ROOT / "data/diagnostics/zh_tr_diagnostics.jsonl")
    build.add_argument("--key-out", type=_user_path, default=None, help="default: ~/ch2tr_private/human_blind_key.json")
    build.add_argument("--annotation-out", type=_user_path, default=ROOT / "private/human_blind_annotation.csv")
    build.add_argument("--delimiter", choices=DELIMITERS, default=DELIMITERS[0])
    build.set_defaults(run=_build_key)

    check = commands.add_parser("check", help="annotator: key-free checks of the filled CSV; writes nothing")
    check.add_argument("--annotations", type=_user_path, required=True, help="the filled CSV")
    check.add_argument("--received", type=_user_path, default=None, help="the CSV as it was sent, untouched")
    check.set_defaults(run=_check)

    export = commands.add_parser("export", help="key holder: write the human labels and their sha256 lock")
    export.add_argument("--annotations", type=_user_path, required=True, help="the filled CSV")
    export.add_argument("--key", type=_user_path, default=None, help="default: ~/ch2tr_private/human_blind_key.json")
    export.add_argument("--paired", type=_user_path, required=True, help="the paired JSONL build-key used")
    export.add_argument("--annotator", default="Rxd3")
    export.add_argument("--labels-out", type=_user_path, default=ROOT / "evals/human_blind_labels.jsonl")
    export.add_argument("--lock-out", type=_user_path, default=ROOT / "results/human_blind_labels.sha256")
    export.set_defaults(run=_export)

    reconstruct = commands.add_parser(
        "reconstruct", help="no key: recover the slots by exact text match with the predictions, write labels and report"
    )
    reconstruct.add_argument("--annotations", type=_user_path, required=True, help="the filled CSV")
    reconstruct.add_argument("--received", type=_user_path, required=True, help="the CSV as it was sent, untouched")
    for side in ("direct", "pivot"):
        reconstruct.add_argument(f"--{side}-predictions", type=_user_path, required=True, help=f"NLLB {side} predictions JSONL")
        reconstruct.add_argument(f"--{side}-manifest", type=_user_path, default=ROOT / MANIFEST_DIR[side] / "run-manifest.json")
    reconstruct.add_argument("--paired", type=_user_path, default=None, help="optional: paired JSONL checked against them")
    reconstruct.add_argument("--accept-identical-ties", action="store_true", help="keep TIE/REVIEW on identical candidates")
    reconstruct.add_argument("--annotator", default="Rxd3")
    reconstruct.add_argument("--labels-out", type=_user_path, default=ROOT / "evals/human_blind_labels.jsonl")
    reconstruct.add_argument("--lock-out", type=_user_path, default=ROOT / "results/human_blind_labels.sha256")
    reconstruct.add_argument("--report-out", type=_user_path, default=ROOT / "results/human_blind_reconstruction.json")
    reconstruct.set_defaults(run=_reconstruct)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        args.run(args)
    except HumanBlindError as exc:
        die(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
