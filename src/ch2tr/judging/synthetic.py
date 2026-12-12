"""Synthetic judge input for the offline end-to-end mock benchmark. SYNTHETIC: never experimental data.

Devtest-stratum stand-ins get ids `synth_NNNN` and template sentences written for this module (no FLORES+ text).
Diagnostics-stratum items reuse the committed team diagnostics (public, team-authored) with synthetic candidates:
the reference itself and a deliberately damaged variant, so the restricted-judge routing is exercised for real.

    python -m ch2tr.judging.synthetic --direction zh-tr --out outputs/judgments/synthetic_zh-tr.jsonl
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path
from typing import Any

from ch2tr.utils.hashing import read_jsonl, write_jsonl

SEED = 20261214
_ZH = [("小明", "Xiaoming"), ("李华", "Li Hua"), ("王芳", "Wang Fang"), ("张伟", "Zhang Wei")]
_OBJ = [("三本书", "üç kitap", "3 kitap"), ("两张票", "iki bilet", "2 bilet"), ("五个苹果", "beş elma", "5 elma")]
_PLACE = [("图书馆", "kütüphane", "kütüphanede", "kütüphaneden"), ("商店", "mağaza", "mağazada", "mağazadan")]


def _zh_tr_item(i: int, rng: random.Random) -> dict[str, Any]:
    (zh_name, tr_name), (zh_obj, tr_obj, tr_obj_num), (zh_place, _tr_place, tr_loc, tr_abl) = (
        rng.choice(_ZH), rng.choice(_OBJ), rng.choice(_PLACE))
    neg = rng.random() < 0.3
    source = f"{zh_name}{'没有' if neg else ''}在{zh_place}买{'' if neg else '了'}{zh_obj}。"
    verb = "almadı" if neg else "aldı"
    reference = f"{tr_name} {tr_loc} {tr_obj} {verb}."
    good = f"{tr_name} {tr_loc} {tr_obj_num} {verb}."
    flawed = rng.choice([
        f"{tr_name} {tr_abl} {tr_obj} {'aldı' if neg else 'almadı'}.",  # case + negation error
        f"{tr_name} {tr_obj} {verb}.",  # omission of the place
        f"{tr_loc} {tr_obj} {verb}.",  # dropped subject
    ])
    direct, pivot = (good, flawed) if rng.random() < 0.5 else (flawed, good)
    if rng.random() < 0.1:
        pivot = direct  # identical candidates: a TIE case
    return {"id": f"synth_{i:04d}", "source_zh": source, "reference_tr": reference, "direct_tr": direct,
            "pivot_tr": pivot}


def _tr_zh_item(i: int, rng: random.Random) -> dict[str, Any]:
    (zh_name, tr_name), (zh_obj, tr_obj, _), (zh_place, _tp, tr_loc, _ta) = (
        rng.choice(_ZH), rng.choice(_OBJ), rng.choice(_PLACE))
    source = f"{tr_name} {tr_loc} {tr_obj} aldı."
    reference = f"{zh_name}在{zh_place}买了{zh_obj}。"
    flawed = rng.choice([f"{zh_name}买了{zh_obj}。", f"{zh_place}在{zh_name}买了{zh_obj}。"])
    direct, pivot = (reference, flawed) if rng.random() < 0.5 else (flawed, reference)
    return {"id": f"synth_{i:04d}", "source_tr": source, "reference_zh": reference, "direct_zh": direct,
            "pivot_zh": pivot}


def make_synthetic_items(direction: str, n_synthetic: int, diagnostics_files: list[str | Path],
                         n_diagnostics: int) -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    make = _zh_tr_item if direction == "zh-tr" else _tr_zh_item
    items = [make(i, rng) for i in range(1, n_synthetic + 1)]
    prefix = "diag_" if direction == "zh-tr" else "rev_"
    diags = [r for f in diagnostics_files for r in read_jsonl(f) if str(r["id"]).startswith(prefix)][:n_diagnostics]
    for rec in diags:
        if direction == "zh-tr":
            src, ref = rec["source_zh"], rec["reference_tr"]
            keys = ("source_zh", "reference_tr", "direct_tr", "pivot_tr")
        else:
            src, ref = rec["reference_tr"], rec["source_zh"]  # reverse file: roles swapped (docs/contracts/data.md)
            keys = ("source_tr", "reference_zh", "direct_zh", "pivot_zh")
        damaged = ref[: max(1, len(ref) // 2)]
        a, b = (ref, damaged) if rng.random() < 0.5 else (damaged, ref)
        items.append({"id": rec["id"], keys[0]: src, keys[1]: ref, keys[2]: a, keys[3]: b})
    return items


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Write SYNTHETIC judge input for the offline mock benchmark.")
    parser.add_argument("--direction", choices=("zh-tr", "tr-zh"), default="zh-tr")
    parser.add_argument("--n-synthetic", type=int, default=40)
    parser.add_argument("--n-diagnostics", type=int, default=10)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    files = [root / "data/diagnostics/zh_tr_diagnostics.jsonl", root / "data/diagnostics/zh_tr_diagnostics_reverse.jsonl"]
    n = write_jsonl(args.out, make_synthetic_items(args.direction, args.n_synthetic, files, args.n_diagnostics))
    print(f"Wrote {n} SYNTHETIC items to {args.out}")


if __name__ == "__main__":
    main()
