"""Human blind label tool, pure logic: template columns, paired index, pools and slot draw (synthetic data only)."""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Callable

import pytest
from human_blind_data import (
    CATEGORIES,
    EXPECTED_COLUMNS,
    ROOT,
    all_ids,
    diag_rows,
    id_rows,
    paired_row,
    template_rows,
)

from ch2tr.evaluation.human_blind import (
    TEMPLATE_COLUMNS,
    HumanBlindError,
    draw_pools,
    draw_slots,
    index_paired,
)


def test_template_columns_are_the_fourteen_in_order() -> None:
    assert list(TEMPLATE_COLUMNS) == EXPECTED_COLUMNS
    header = (ROOT / "evals/human_blind_template.csv").read_text("utf-8").splitlines()[0]
    assert header.split(",") == EXPECTED_COLUMNS


def test_index_paired_returns_rows_by_id() -> None:
    rows = [paired_row("a"), paired_row("b")]
    assert index_paired(rows) == {"a": rows[0], "b": rows[1]}


@pytest.mark.parametrize(
    "bad",
    [
        [paired_row("a"), paired_row("a")],
        [paired_row("a") | {"direct_tr": ""}],
        [paired_row("a") | {"pivot_tr": ""}],
        [paired_row("a") | {"direct_tr": None}],
        [paired_row("a") | {"pivot_tr": 5}],
        [paired_row("a") | {"direct_tr": "\ud800 x"}],  # lone surrogate: not UTF-8 encodable
        [{k: v for k, v in paired_row("a").items() if k != "pivot_tr"}],
    ],
)
def test_index_paired_refuses(bad: list[dict[str, object]]) -> None:
    with pytest.raises(HumanBlindError):
        index_paired(bad)  # type: ignore[arg-type]


def pools_inputs(extra_ids: list[dict[str, str]], extra_paired: list[str], extra_diags: list[dict[str, str]]):
    ids = id_rows() + extra_ids
    paired = {i: paired_row(i) for i in all_ids() + extra_paired}
    return ids, paired, diag_rows() + extra_diags


def test_pools_exclude_everything_outside_the_rules() -> None:
    extra_ids = [
        {"id": "flores_devtest_0300", "split": "devtest"},  # not in paired
        {"id": "flores_devtest_0302", "split": "dev"},  # wrong split
        {"id": "flores_devtest_12345", "split": "devtest"},  # id shape
        {"id": "flores_devtest_0303x", "split": "devtest"},
        {"id": "rev_01", "split": "devtest"},
        {"id": "rev_02", "split": "diagnostic"},
        {"id": "diag_51", "split": "diagnostic"},  # not in the diagnostics file
        {"id": "diag_100", "split": "diagnostic"},  # id shape
        {"id": "diag_52", "split": "diagnostic"},  # not in paired
    ]
    extra_paired = ["flores_devtest_0301", "flores_devtest_0302", "flores_devtest_12345", "flores_devtest_0303x", "rev_01", "rev_02", "diag_51", "diag_100"]
    extra_diags = [{"id": "diag_52", "category": "category0"}, {"id": "diag_100", "category": "category0"}]
    devtest, diag = draw_pools(*pools_inputs(extra_ids, extra_paired, extra_diags))
    assert sorted(devtest) == [f"flores_devtest_{i:04d}" for i in range(250)]
    assert diag == {r["id"]: r["category"] for r in diag_rows()}


@pytest.mark.parametrize("drop", ["devtest", "diag"])
def test_pools_refuse_when_too_small(drop: str) -> None:
    ids, paired, diags = pools_inputs([], [], [])
    if drop == "devtest":  # 59 usable devtest ids
        ids = [r for r in ids if not r["id"].startswith("flores_devtest_") or int(r["id"][-4:]) < 59]
    else:  # 39 usable diagnostic ids
        diags = diags[:39]
    with pytest.raises(HumanBlindError):
        draw_pools(ids, paired, diags)


def test_pools_accept_exactly_sixty_and_forty() -> None:
    ids, paired, diags = pools_inputs([], [], [])
    ids = [r for r in ids if not r["id"].startswith("flores_devtest_") or int(r["id"][-4:]) < 60]
    devtest, diag = draw_pools(ids, paired, diags[:40])
    assert len(devtest) == 60 and len(diag) == 40


def drawn(seed: int = 0, devtest: list[str] | None = None, diag: dict[str, str] | None = None) -> list[dict[str, str]]:
    devtest = devtest if devtest is not None else [f"flores_devtest_{i:04d}" for i in range(250)]
    diag = diag if diag is not None else {r["id"]: r["category"] for r in diag_rows()}
    return draw_slots(template_rows(), devtest, diag, random.Random(seed))


def split(slots: list[dict[str, str]], group: str) -> list[dict[str, str]]:
    return [s for s in slots if s["split_group"] == group]


def test_diag_pool_requires_membership_in_test_ids() -> None:
    extra = [{"id": "diag_53", "category": "category0"}]
    devtest, diag = draw_pools(*pools_inputs([], ["diag_53"], extra))
    assert diag == {r["id"]: r["category"] for r in diag_rows()} and "diag_53" not in diag
    assert len(devtest) == 250


def test_draw_follows_the_template_and_uses_distinct_items() -> None:
    slots = drawn()
    assert [(s["slot_id"], s["split_group"]) for s in slots] == [(t["slot_id"], t["split_group"]) for t in template_rows()]
    dev, diag = split(slots, "devtest_60"), split(slots, "diagnostic_40")
    assert len({s["item_id"] for s in dev}) == 60 and all(re.fullmatch(r"flores_devtest_\d{4}", s["item_id"]) for s in dev)
    assert len({s["item_id"] for s in diag}) == 40 and all(re.fullmatch(r"diag_\d{2}", s["item_id"]) for s in diag)


def test_draw_takes_four_per_category() -> None:
    categories = {r["id"]: r["category"] for r in diag_rows()}
    counts = Counter(categories[s["item_id"]] for s in split(drawn(), "diagnostic_40"))
    assert counts == Counter({c: 4 for c in CATEGORIES})


@pytest.mark.parametrize(
    ("layout", "check"),
    [
        ([7] * 7, lambda c: sorted(c.values())[0] >= 5 and max(c.values()) <= 6 and len(c) == 7),
        ([2] + [10] * 5, lambda c: c["c0"] == 2 and all(c[f"c{i}"] in (7, 8) for i in range(1, 6))),
    ],
)
def test_uneven_pools_stay_as_even_as_possible(layout: list[int], check: Callable[[Counter[str]], bool]) -> None:
    diag = {f"diag_{n:02d}": f"c{c}" for n, c in enumerate((c for c, size in enumerate(layout) for _ in range(size)), start=1)}
    slots = drawn(diag=diag)
    counts = Counter(diag[s["item_id"]] for s in split(slots, "diagnostic_40"))
    assert sum(counts.values()) == 40 and check(counts)


def test_assignment_is_balanced_per_split() -> None:
    slots = drawn()
    for group, direct_first in (("devtest_60", 30), ("diagnostic_40", 20)):
        part = split(slots, group)
        assert sum(s["A"] == "DIRECT" for s in part) == direct_first
        assert all({s["A"], s["B"]} == {"DIRECT", "PIVOT"} for s in part)


def test_slot_order_is_not_sorted_by_id() -> None:
    slots = drawn()
    dev = [s["item_id"] for s in split(slots, "devtest_60")]
    diag = split(slots, "diagnostic_40")
    categories = {r["id"]: r["category"] for r in diag_rows()}
    assert dev != sorted(dev)
    assert [s["item_id"] for s in diag] != sorted(s["item_id"] for s in diag)
    assert [categories[s["item_id"]] for s in diag] != sorted(categories[s["item_id"]] for s in diag)


def test_draw_depends_on_the_rng() -> None:
    assert drawn(0) == drawn(0)
    assert drawn(0) != drawn(1)



def side_pattern(slots: list[dict[str, str]], group: str) -> tuple[bool, ...]:
    return tuple(s["A"] == "DIRECT" for s in split(slots, group))


@pytest.mark.parametrize("group", ["devtest_60", "diagnostic_40"])
def test_side_pattern_is_random_not_a_block_or_alternation(group: str) -> None:
    patterns = [side_pattern(drawn(seed), group) for seed in range(5)]
    assert len(set(patterns)) == 5
    n = len(patterns[0])
    blocks = {(True,) * (n // 2) + (False,) * (n - n // 2), (False,) * (n - n // 2) + (True,) * (n // 2)}
    alternating = {tuple(i % 2 == 0 for i in range(n)), tuple(i % 2 == 1 for i in range(n))}
    assert not set(patterns) & (blocks | alternating)


def test_selected_items_differ_across_seeds_and_cover_the_pool() -> None:
    seeds = range(20)
    runs = [drawn(seed) for seed in seeds]
    categories = {r["id"]: r["category"] for r in diag_rows()}
    for group in ("devtest_60", "diagnostic_40"):
        sets = {frozenset(s["item_id"] for s in split(slots, group)) for slots in runs[:5]}
        assert len(sets) == 5
    assert len({s["item_id"] for slots in runs for s in split(slots, "devtest_60")}) > 120
    seen: dict[str, set[str]] = {c: set() for c in CATEGORIES}
    for slots in runs:
        for s in split(slots, "diagnostic_40"):
            seen[categories[s["item_id"]]].add(s["item_id"])
    assert all(len(ids) > 4 for ids in seen.values())
