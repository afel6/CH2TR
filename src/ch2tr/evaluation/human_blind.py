"""Human blind A/B sheet: draw the slots, build the private key and the annotation CSV, turn a filled CSV into labels,
or recover the slot mapping without the key by exact text match with the two prediction files.

Pure logic: callers read and write the files, and randomness comes in as an ``rng``. Every refusal raises
HumanBlindError with an ASCII message that names only slot ids, column names and file roles, never item ids,
candidate text, hashes or which system a slot holds.
"""

from __future__ import annotations

import csv
import io
import json
import math
import random
import re
from collections import Counter
from typing import Any, NamedTuple

from ch2tr.judging.council import remap_verdict_to_system
from ch2tr.judging.kappa import LABELS as VERDICT_SYSTEMS
from ch2tr.schemas.validators import VALID_VERDICTS
from ch2tr.utils.hashing import sha256_text

TEMPLATE_COLUMNS = (
    "slot_id",
    "split_group",
    "item_id",
    "diagnostic_category",
    "intermediate_en",
    "candidate_A_tr",
    "candidate_B_tr",
    "hop2_en_to_tr_verdict",
    "monolingual_tr_fluency_A_1to5",
    "monolingual_tr_fluency_B_1to5",
    "overall_blind_verdict",
    "target_lang_ok_A",
    "target_lang_ok_B",
    "notes",
)
RECEIVED_COLUMNS = TEMPLATE_COLUMNS[:7]  # cells the annotator never edits
ANNOTATION_COLUMNS = TEMPLATE_COLUMNS[7:]  # blank in the CSV as sent
DEVTEST_GROUP, DIAG_GROUP = "devtest_60", "diagnostic_40"
SLOTS_PER_GROUP = {DEVTEST_GROUP: 60, DIAG_GROUP: 40}
SLOT_COUNT = sum(SLOTS_PER_GROUP.values())
SCOPE = "hop2_en_to_tr_and_monolingual_tr"
SYSTEM_FIELDS = {"DIRECT": "direct_tr", "PIVOT": "pivot_tr"}
OTHER_SYSTEM = {"DIRECT": "PIVOT", "PIVOT": "DIRECT"}
KEY_SCHEMA_VERSION = 1
KEY_SLOT_FIELDS = ("slot_id", "split_group", "item_id", "A", "B", "candidate_A_sha256", "candidate_B_sha256")
DELIMITERS = (";", ",")
FORMULA_STARTS = ("=", "+", "-", "@")  # Excel may read such a cell as a formula
NO_PREFERENCE = ("TIE", "REVIEW")
DEVTEST_ID = re.compile(r"flores_devtest_\d{4}", re.ASCII)
DIAG_ID = re.compile(r"diag_\d{2}", re.ASCII)
ID_PREFIX = {DEVTEST_GROUP: "flores_devtest_", DIAG_GROUP: "diag_"}
TURKISH_DOTTED_I = str.maketrans({"\u0130": "I", "\u0131": "i"})
UTF8_BOM = "\ufeff"
POSITIONAL_VERDICTS = ("A", "B", "TIE", "REVIEW")
PREDICTION_SYSTEMS = {"DIRECT": "nllb_direct", "PIVOT": "nllb_pivot"}
FLUENCY_COLUMNS = {"A": "monolingual_tr_fluency_A_1to5", "B": "monolingual_tr_fluency_B_1to5"}
FLUENCY_MIN, FLUENCY_MAX = 1, 5
MEAN_DECIMALS = 4
RECONSTRUCT_SCHEMA_VERSION = 1
ALL_GROUP = "all_100"
A_DIRECT, A_PIVOT = "A=DIRECT", "A=PIVOT"
UNDETERMINED = "undetermined_identical_candidates"
MATCH_UNIQUE, MATCH_IDENTICAL, MATCH_AMBIGUOUS, MATCH_UNMATCHED = "unique", "identical_candidates", "ambiguous", "unmatched"
MATCH_STATUSES = (MATCH_UNIQUE, MATCH_IDENTICAL, MATCH_AMBIGUOUS, MATCH_UNMATCHED)
RECONSTRUCT_METHOD = (
    "Each sheet row's candidate_A_tr and candidate_B_tr, stripped of surrounding whitespace, are compared for exact "
    "equality with the stripped (direct, pivot) and (pivot, direct) hypothesis pairs of every item of the row's split "
    "in the two prediction files; a row is used only when exactly one item and one orientation match, or, when "
    "identical candidates are accepted, exactly one item whose two hypotheses are identical (its orientation stays "
    "undetermined)."
)


class HumanBlindError(ValueError):
    """A refusal; the message is safe to show to the annotator."""


def index_paired(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Check the council's paired rows (unique ids; non-empty string direct_tr and pivot_tr) and index them by id."""
    seen: set[str] = set()
    for row in rows:
        id_text = json.dumps(row.get("id"), sort_keys=True)  # any JSON value compares, none crashes
        if id_text in seen:
            raise HumanBlindError("paired file has a duplicate id")
        seen.add(id_text)
        if not all(_is_text(row.get(field)) for field in SYSTEM_FIELDS.values()):
            raise HumanBlindError("paired file: every row needs a non-empty UTF-8 string direct_tr and pivot_tr")
    return {row["id"]: row for row in rows if isinstance(row.get("id"), str)}


def _is_text(value: Any) -> bool:
    """A non-empty string that UTF-8 can carry (JSON escapes can make lone surrogates it cannot)."""
    if not isinstance(value, str) or not value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def draw_pools(
    test_ids: list[dict[str, Any]], paired: dict[str, dict[str, Any]], diagnostics: list[dict[str, Any]]
) -> tuple[list[str], dict[str, str]]:
    """Devtest pool ids and {diagnostic id: category}: test-ids ids that are in the paired file (diagnostics also in
    the diagnostics file). Refuses fewer than 60 devtest or 40 diagnostic items."""
    categories = {
        row["id"]: _category_name(row.get("category")) for row in diagnostics if isinstance(row.get("id"), str)
    }
    devtest: dict[str, None] = {}
    diag: dict[str, str] = {}
    for row in test_ids:
        item = row.get("id")
        if not isinstance(item, str) or item not in paired:
            continue
        if row.get("split") == "devtest" and DEVTEST_ID.fullmatch(item):
            devtest[item] = None
        if DIAG_ID.fullmatch(item) and item in categories:
            diag[item] = categories[item]
    if len(devtest) < SLOTS_PER_GROUP[DEVTEST_GROUP] or len(diag) < SLOTS_PER_GROUP[DIAG_GROUP]:
        raise HumanBlindError(
            f"need >= {SLOTS_PER_GROUP[DEVTEST_GROUP]} devtest and >= {SLOTS_PER_GROUP[DIAG_GROUP]} diagnostic "
            f"items in the paired file; found {len(devtest)} and {len(diag)}"
        )
    return list(devtest), diag


def _category_name(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True)


def draw_slots(
    template_rows: list[dict[str, str]], devtest_pool: list[str], diag_pool: dict[str, str], rng: random.Random
) -> list[dict[str, str]]:
    """Fill the template's slots, in template order: 60 random devtest items, 40 diagnostics spread over the
    categories as evenly as possible, items in random slot order, A=DIRECT on half the slots of each split."""
    if Counter(row["split_group"] for row in template_rows) != Counter(SLOTS_PER_GROUP):
        raise HumanBlindError("template needs exactly 60 devtest_60 and 40 diagnostic_40 slots")
    if len(devtest_pool) < SLOTS_PER_GROUP[DEVTEST_GROUP] or len(diag_pool) < SLOTS_PER_GROUP[DIAG_GROUP]:
        raise HumanBlindError("not enough items to fill the template")
    items = {
        DEVTEST_GROUP: iter(rng.sample(sorted(devtest_pool), SLOTS_PER_GROUP[DEVTEST_GROUP])),
        DIAG_GROUP: iter(_stratified(diag_pool, SLOTS_PER_GROUP[DIAG_GROUP], rng)),
    }
    sides = {group: iter(_balanced_sides(n, rng)) for group, n in SLOTS_PER_GROUP.items()}
    slots = []
    for row in template_rows:
        group = row["split_group"]
        a_system = next(sides[group])
        slots.append(
            {
                "slot_id": row["slot_id"],
                "split_group": group,
                "item_id": next(items[group]),
                "A": a_system,
                "B": OTHER_SYSTEM[a_system],
            }
        )
    return slots


def _stratified(pool: dict[str, str], total: int, rng: random.Random) -> list[str]:
    """`total` ids spread over the categories as evenly as possible (each round gives every category with items
    left one more; the last, partial round picks its categories at random), returned in random order."""
    by_category: dict[str, list[str]] = {}
    for item, category in sorted(pool.items()):
        by_category.setdefault(category, []).append(item)
    quota = dict.fromkeys(by_category, 0)
    left = total
    while left:
        open_categories = [c for c in sorted(by_category) if quota[c] < len(by_category[c])]
        step = min(left, len(open_categories))
        for category in rng.sample(open_categories, step):
            quota[category] += 1
        left -= step
    picked = [item for c in sorted(by_category) for item in rng.sample(by_category[c], quota[c])]
    rng.shuffle(picked)
    return picked


def _balanced_sides(n: int, rng: random.Random) -> list[str]:
    sides = ["DIRECT"] * (n // 2) + ["PIVOT"] * (n - n // 2)
    rng.shuffle(sides)
    return sides


def _candidate(paired: dict[str, dict[str, Any]], slot: dict[str, str], side: str) -> str:
    return paired[slot["item_id"]][SYSTEM_FIELDS[slot[side]]].strip()


def build_key(
    slots: list[dict[str, str]],
    paired: dict[str, dict[str, Any]],
    *,
    created_utc: str,
    template_sha256: str,
    paired_sha256: str,
    delimiter: str,
) -> dict[str, Any]:
    """The unblinding key: slot -> item and A/B systems, plus candidate hashes; no translation text."""
    key_slots = []
    for slot in slots:
        a_hash, b_hash = sha256_text(_candidate(paired, slot, "A")), sha256_text(_candidate(paired, slot, "B"))
        key_slots.append({**slot, "candidate_A_sha256": a_hash, "candidate_B_sha256": b_hash, "identical": a_hash == b_hash})
    return {
        "schema_version": KEY_SCHEMA_VERSION,
        "created_utc": created_utc,
        "template_sha256": template_sha256,
        "paired_sha256": paired_sha256,
        "delimiter": delimiter,
        "slots": key_slots,
    }


def annotation_csv(key: dict[str, Any], paired: dict[str, dict[str, Any]]) -> bytes:
    """The annotator's sheet: template columns and slot order, only the two candidates filled; UTF-8 with BOM, LF."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=key["delimiter"], lineterminator="\n")
    writer.writerow(TEMPLATE_COLUMNS)
    for slot in key["slots"]:
        cells = dict.fromkeys(TEMPLATE_COLUMNS, "")
        cells.update(
            slot_id=slot["slot_id"],
            split_group=slot["split_group"],
            candidate_A_tr=_candidate(paired, slot, "A"),
            candidate_B_tr=_candidate(paired, slot, "B"),
        )
        writer.writerow([cells[column] for column in TEMPLATE_COLUMNS])
    return (UTF8_BOM + out.getvalue()).encode("utf-8")


def formula_like_slots(key: dict[str, Any], paired: dict[str, dict[str, Any]]) -> int:
    """How many slots have a candidate starting with = + - or @ (Excel may turn it into a formula)."""
    return sum(
        any(_candidate(paired, slot, side).startswith(FORMULA_STARTS) for side in ("A", "B")) for slot in key["slots"]
    )


def parse_csv(data: bytes) -> list[list[str]]:
    """Data records of a sheet: UTF-8 (BOM optional), `,` or `;` chosen by the header line, which must be the 14
    template columns (names stripped; blank cells after them are ignored, a filled one is refused). Trailing empty
    or all-blank records are dropped (Excel adds them); callers fit each record to 14 cells with `_fit_cells`."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HumanBlindError("not UTF-8; save it as CSV UTF-8") from None
    for delimiter in DELIMITERS:
        try:
            records = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
        except csv.Error:
            raise HumanBlindError("the CSV cannot be parsed") from None
        if records and [name.strip() for name in _fit_cells(records[0], "header")] == list(TEMPLATE_COLUMNS):
            return _without_trailing_blank(records[1:])
    raise HumanBlindError(f"the header must be the {len(TEMPLATE_COLUMNS)} template columns, separated by ; or ,")


def _fit_cells(record: list[str], where: str) -> list[str]:
    """A record as exactly 14 cells: Excel trims trailing empty cells, so short records are padded; cells after
    the 14th must be blank."""
    width = len(TEMPLATE_COLUMNS)
    if any(cell.strip() for cell in record[width:]):
        raise HumanBlindError(f"{where}: a cell after the {width} template columns is filled")
    return (record + [""] * width)[:width]


def _without_trailing_blank(records: list[list[str]]) -> list[list[str]]:
    end = len(records)
    while end and not any(cell.strip() for cell in records[end - 1]):
        end -= 1
    return records[:end]


def template_rows(records: list[list[str]]) -> list[dict[str, str]]:
    """The template's records as {column: cell} rows."""
    return [
        dict(zip(TEMPLATE_COLUMNS, _fit_cells(record, f"template data row {number}")))
        for number, record in enumerate(records, start=1)
    ]


def sheet_rows(records: list[list[str]], template: list[dict[str, str]]) -> list[dict[str, str]]:
    """A sheet's records as rows: exactly 100, fitted to 14 cells, slot_id and split_group equal to the template's,
    in order."""
    if len(records) != SLOT_COUNT:
        raise HumanBlindError(f"expected {SLOT_COUNT} data rows, found {len(records)}")
    rows = []
    for record, expected in zip(records, template):
        slot = expected["slot_id"]
        row = dict(zip(TEMPLATE_COLUMNS, _fit_cells(record, slot)))
        if (row["slot_id"], row["split_group"]) != (slot, expected["split_group"]):
            raise HumanBlindError(f"{slot}: slot_id and split_group must be the template's, in template order")
        rows.append(row)
    return rows


def normalize_verdict(cell: str) -> str:
    return cell.translate(TURKISH_DOTTED_I).strip().upper()


def check_verdicts(rows: list[dict[str, str]]) -> list[str]:
    """Every row's overall_blind_verdict, normalised; refuses blank or unknown verdicts and A/B on identical
    candidates."""
    verdicts = []
    for row in rows:
        slot, verdict = row["slot_id"], normalize_verdict(row["overall_blind_verdict"])
        if not verdict:
            raise HumanBlindError(f"{slot}: overall_blind_verdict is blank (use REVIEW when undecidable)")
        if verdict not in VALID_VERDICTS:
            raise HumanBlindError(f"{slot}: overall_blind_verdict must be one of {', '.join(sorted(VALID_VERDICTS))}")
        if verdict not in NO_PREFERENCE and sha256_text(row["candidate_A_tr"]) == sha256_text(row["candidate_B_tr"]):
            raise HumanBlindError(
                f"{slot}: candidate_A_tr and candidate_B_tr are identical, so overall_blind_verdict must be TIE or REVIEW"
            )
        verdicts.append(verdict)
    return verdicts


def compare_received(rows: list[dict[str, str]], received: list[dict[str, str]]) -> None:
    """Refuse a received file that is not the CSV as sent (an annotation cell filled), and any change to the cells
    the annotator never edits (Excel formula, number or date mangling)."""
    for sent in received:
        for column in ANNOTATION_COLUMNS:
            if sent[column].strip():
                raise HumanBlindError(f"received file: {sent['slot_id']}: {column} is filled; pass the CSV as sent")
    for row, sent in zip(rows, received):
        for column in RECEIVED_COLUMNS:
            if row[column] != sent[column]:
                raise HumanBlindError(f"{row['slot_id']}: {column} differs from the received file")


def export_records(
    rows: list[dict[str, str]],
    verdicts: list[str],
    key: Any,
    paired: dict[str, dict[str, Any]],
    *,
    paired_sha256: str,
    annotator: str,
) -> list[dict[str, str]]:
    """Label records in slot order after the key checks: same paired file, same slots, each candidate's hash equal
    in the CSV, the key and the paired file, unique items of the right split."""
    slots = _key_slots(key)
    if key.get("paired_sha256") != paired_sha256:
        raise HumanBlindError("the paired file is not the one the key was built from")
    if [(s["slot_id"], s["split_group"]) for s in slots] != [(r["slot_id"], r["split_group"]) for r in rows]:
        raise HumanBlindError("the CSV slots are not the key's slots in the key's order")
    _check_items(slots)
    records = []
    for slot, row, verdict in zip(slots, rows, verdicts):
        _check_candidates(slot, row, paired)
        records.append(
            {
                "id": slot["item_id"],
                "annotator": annotator,
                "scope": SCOPE,
                "verdict_system": remap_verdict_to_system(verdict, {"A": slot["A"], "B": slot["B"]}),
                "notes": row["notes"].strip(),
            }
        )
    return records


def _key_slots(key: Any) -> list[dict[str, str]]:
    slots = key.get("slots") if isinstance(key, dict) else None
    if not isinstance(slots, list) or not all(
        isinstance(slot, dict) and all(isinstance(slot.get(field), str) for field in KEY_SLOT_FIELDS)
        for slot in slots
    ):
        raise HumanBlindError("the key file is malformed")
    if any({slot["A"], slot["B"]} != set(SYSTEM_FIELDS) for slot in slots):
        raise HumanBlindError("the key file is malformed: each slot needs both systems, one as A and one as B")
    return slots


def _check_items(slots: list[dict[str, str]]) -> None:
    seen: set[str] = set()
    for slot in slots:
        if slot["item_id"] in seen:
            raise HumanBlindError(f"{slot['slot_id']}: the key repeats an item")
        seen.add(slot["item_id"])
        prefix = ID_PREFIX.get(slot["split_group"])
        if prefix is None or not slot["item_id"].startswith(prefix):
            raise HumanBlindError(f"{slot['slot_id']}: the key puts an item of another split in this slot")


def _check_candidates(slot: dict[str, str], row: dict[str, str], paired: dict[str, dict[str, Any]]) -> None:
    item = paired.get(slot["item_id"])
    if item is None:
        raise HumanBlindError(f"{slot['slot_id']}: the key's item is not in the paired file")
    for side in ("A", "B"):
        column, expected = f"candidate_{side}_tr", slot[f"candidate_{side}_sha256"]
        if sha256_text(row[column].strip()) != expected:
            raise HumanBlindError(f"{slot['slot_id']}: {column} does not match the key")
        if sha256_text(item[SYSTEM_FIELDS[slot[side]]].strip()) != expected:
            raise HumanBlindError(f"{slot['slot_id']}: the key does not match the paired file for {column}")


class SlotMatch(NamedTuple):
    """How one sheet row matched the prediction files; item and orientation are None unless one item matched."""

    slot_id: str
    split_group: str
    status: str
    item_id: str | None
    orientation: str | None


def fluency_scores(rows: list[dict[str, str]]) -> list[tuple[int, int]]:
    """Each row's (A, B) fluency score: the stripped cell read as an integer from 1 to 5."""
    return [(_fluency(row, "A"), _fluency(row, "B")) for row in rows]


def _fluency(row: dict[str, str], side: str) -> int:
    column = FLUENCY_COLUMNS[side]
    try:
        score = int(row[column].strip())
    except ValueError:
        score = None
    if score is None or not FLUENCY_MIN <= score <= FLUENCY_MAX:
        raise HumanBlindError(f"{row['slot_id']}: {column} must be an integer {FLUENCY_MIN} to {FLUENCY_MAX}")
    return score


def withheld_notes(rows: list[dict[str, str]]) -> int:
    """How many rows carry a non-empty note; labels never copy notes, which may quote candidate text."""
    return sum(bool(row["notes"]) for row in rows)


def check_prediction_systems(rows: list[dict[str, Any]], system: str, role: str) -> None:
    if any(row.get("system") != system for row in rows):
        raise HumanBlindError(f"the {role} predictions file: every row needs system {system}")


def index_predictions(rows: list[dict[str, Any]], role: str) -> dict[str, str]:
    """{id: hypothesis} of one system's prediction rows; refuses a non-string id or hypothesis and a duplicate id."""
    hypotheses: dict[str, str] = {}
    for row in rows:
        item, hypothesis = row.get("id"), row.get("hypothesis")
        if not isinstance(item, str) or not isinstance(hypothesis, str):
            raise HumanBlindError(f"the {role} predictions file: every row needs a string id and hypothesis")
        if item in hypotheses:
            raise HumanBlindError(f"the {role} predictions file has a duplicate id")
        hypotheses[item] = hypothesis
    return hypotheses


def check_prediction_ids(direct: dict[str, str], pivot: dict[str, str]) -> None:
    if direct.keys() != pivot.keys():
        raise HumanBlindError("the direct and pivot predictions files have different ids")


def check_paired(paired: dict[str, dict[str, Any]], direct: dict[str, str], pivot: dict[str, str]) -> int:
    """How many prediction items the paired file carries with the same stripped direct_tr and pivot_tr; refuses an
    item it lacks or tells differently."""
    differing = sum(
        item not in paired
        or paired[item][SYSTEM_FIELDS["DIRECT"]].strip() != direct[item].strip()
        or paired[item][SYSTEM_FIELDS["PIVOT"]].strip() != pivot[item].strip()
        for item in direct
    )
    if differing:
        raise HumanBlindError(f"the paired file disagrees with the predictions on {differing} items")
    return len(direct)


def reconstruct_mapping(rows: list[dict[str, str]], direct: dict[str, str], pivot: dict[str, str]) -> list[SlotMatch]:
    """Match each row's stripped candidates exactly against the stripped (direct, pivot) and (pivot, direct)
    hypotheses of every item of the row's split; `direct` and `pivot` hold the same ids."""
    stripped = {item: (direct[item].strip(), pivot[item].strip()) for item in direct}
    return [_match_row(row, stripped) for row in rows]


def _match_row(row: dict[str, str], hypotheses: dict[str, tuple[str, str]]) -> SlotMatch:
    pair = (row["candidate_A_tr"].strip(), row["candidate_B_tr"].strip())
    prefix = ID_PREFIX[row["split_group"]]
    solutions = [
        (item, orientation)
        for item, (direct, pivot) in hypotheses.items()
        if item.startswith(prefix)
        for orientation, expected in ((A_DIRECT, (direct, pivot)), (A_PIVOT, (pivot, direct)))
        if pair == expected
    ]
    slot, group = row["slot_id"], row["split_group"]
    if not solutions:
        return SlotMatch(slot, group, MATCH_UNMATCHED, None, None)
    if len({item for item, _ in solutions}) > 1:
        return SlotMatch(slot, group, MATCH_AMBIGUOUS, None, None)
    if len(solutions) > 1:  # one item whose two hypotheses are identical: both orientations match
        return SlotMatch(slot, group, MATCH_IDENTICAL, solutions[0][0], UNDETERMINED)
    return SlotMatch(slot, group, MATCH_UNIQUE, *solutions[0])


def check_mapping(matches: list[SlotMatch], accept_identical: bool) -> None:
    """Refuse an item matched by two rows, then any row that did not match exactly one item; rows with identical
    candidates only when `accept_identical`."""
    first_slot: dict[str, str] = {}
    for match in (m for m in matches if m.item_id is not None):
        if match.item_id in first_slot:
            raise HumanBlindError(f"{first_slot[match.item_id]} and {match.slot_id} match the same item; not unblinding")
        first_slot[match.item_id] = match.slot_id
    failed = [m for m in matches if m.status in (MATCH_UNMATCHED, MATCH_AMBIGUOUS)]
    if failed:
        unmatched = sum(m.status == MATCH_UNMATCHED for m in failed)
        raise HumanBlindError(
            f"exact match failed: {unmatched} unmatched and {len(failed) - unmatched} ambiguous of {len(matches)} "
            f"rows: {', '.join(m.slot_id for m in failed)}; not unblinding"
        )
    identical = [m.slot_id for m in matches if m.status == MATCH_IDENTICAL]
    if identical and not accept_identical:
        raise HumanBlindError(
            f"{len(identical)} rows have identical candidates, so their A/B orientation cannot be recovered: "
            f"{', '.join(identical)}; pass --accept-identical-ties to keep their TIE or REVIEW verdicts"
        )


def check_identical_fluency(matches: list[SlotMatch], fluency: list[tuple[int, int]]) -> None:
    for match, (a_score, b_score) in zip(matches, fluency):
        if match.status == MATCH_IDENTICAL and a_score != b_score:
            raise HumanBlindError(f"{match.slot_id}: identical candidates need the same fluency score for A and B")


def reconstructed_records(verdicts: list[str], matches: list[SlotMatch], annotator: str) -> list[dict[str, str]]:
    """Label records in slot order; notes are always empty."""
    return [
        {
            "id": match.item_id,
            "annotator": annotator,
            "scope": SCOPE,
            "verdict_system": _system_verdict(verdict, match),
            "notes": "",
        }
        for verdict, match in zip(verdicts, matches)
    ]


def _system_verdict(verdict: str, match: SlotMatch) -> str:
    if match.status == MATCH_IDENTICAL:  # the same text on both sides: the verdict names no system
        if verdict not in NO_PREFERENCE:
            raise HumanBlindError(f"{match.slot_id}: identical candidates need TIE or REVIEW")
        return verdict
    if match.status != MATCH_UNIQUE or match.orientation not in (A_DIRECT, A_PIVOT):
        raise HumanBlindError(f"{match.slot_id}: no item and orientation were recovered")
    a_system = "DIRECT" if match.orientation == A_DIRECT else "PIVOT"
    return remap_verdict_to_system(verdict, {"A": a_system, "B": OTHER_SYSTEM[a_system]})


def sign_test_p(wins: int, losses: int) -> float:
    """Exact two-sided binomial sign test at p = 0.5 (ties left out by the caller): min(1, 2 * P[X <= min])."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / 2**n)


def reconstruction_summary(
    matches: list[SlotMatch], verdicts: list[str], system_verdicts: list[str], fluency: list[tuple[int, int]]
) -> dict[str, dict[str, Any]]:
    """Verdict counts, fluency means and the sign test for each split and for all rows."""
    groups = {
        **{group: [i for i, m in enumerate(matches) if m.split_group == group] for group in SLOTS_PER_GROUP},
        ALL_GROUP: list(range(len(matches))),
    }
    by_system = [_fluency_by_system(match, scores) for match, scores in zip(matches, fluency)]
    return {
        group: _group_summary(
            [verdicts[i] for i in rows], [system_verdicts[i] for i in rows], [fluency[i] for i in rows],
            [by_system[i] for i in rows],
        )
        for group, rows in groups.items()
    }


def _fluency_by_system(match: SlotMatch, scores: tuple[int, int]) -> tuple[int, int]:
    """(DIRECT, PIVOT) fluency of one row; identical candidates have one score, which counts for both systems."""
    a_score, b_score = scores
    return (b_score, a_score) if match.orientation == A_PIVOT else (a_score, b_score)


def _group_summary(
    verdicts: list[str], systems: list[str], fluency: list[tuple[int, int]], by_system: list[tuple[int, int]]
) -> dict[str, Any]:
    direct_wins, pivot_wins = systems.count("DIRECT"), systems.count("PIVOT")
    return {
        "n": len(verdicts),
        "positional_verdicts": {verdict: verdicts.count(verdict) for verdict in POSITIONAL_VERDICTS},
        "system_verdicts": {verdict: systems.count(verdict) for verdict in VERDICT_SYSTEMS},
        "fluency_positional": {"A_mean": _mean([a for a, _ in fluency]), "B_mean": _mean([b for _, b in fluency])},
        "fluency_by_system": {
            "DIRECT_mean": _mean([d for d, _ in by_system]),
            "PIVOT_mean": _mean([p for _, p in by_system]),
        },
        "sign_test": {
            "direct_wins": direct_wins,
            "pivot_wins": pivot_wins,
            "ties_and_review_excluded": len(systems) - direct_wins - pivot_wins,
            "p_two_sided": sign_test_p(direct_wins, pivot_wins),
        },
    }


def _mean(values: list[int]) -> float:
    return round(sum(values) / len(values), MEAN_DECIMALS)


def reconstruction_report(
    *,
    inputs: dict[str, Any],
    matches: list[SlotMatch],
    summary: dict[str, dict[str, Any]],
    labels_sha256: str,
    notes_withheld: int,
    annotator: str,
) -> dict[str, Any]:
    """The audit record of a reconstruction: file hashes, match counts, orientation counts and the summary; no
    timestamp, no text and no item ids."""
    statuses = Counter(match.status for match in matches)
    return {
        "schema_version": RECONSTRUCT_SCHEMA_VERSION,
        "method": RECONSTRUCT_METHOD,
        "inputs": inputs,
        "rows": len(matches),
        "match": {status: statuses[status] for status in MATCH_STATUSES},
        "identical_slots": [match.slot_id for match in matches if match.status == MATCH_IDENTICAL],
        "orientation": {
            group: {side: sum(m.split_group == group and m.orientation == side for m in matches) for side in (A_DIRECT, A_PIVOT)}
            for group in SLOTS_PER_GROUP
        },
        "labels_sha256": labels_sha256,
        "notes_withheld": notes_withheld,
        "annotator": annotator,
        "summary": summary,
    }
