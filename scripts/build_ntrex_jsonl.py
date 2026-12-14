#!/usr/bin/env python3
"""Build data/ntrex128_zh_tr.jsonl, the NTREX-128 run input, from the raw files in data/ntrex_raw/.

Row i pairs line i of newstest2019-ref.zho-CN.txt with line i of newstest2019-ref.tur.txt, unchanged,
as {"id": "ntrex_0001", "source_zh": ..., "reference_tr": ...}. Standard library only. The output's SHA-256
must equal data_sha256["data/ntrex128_zh_tr.jsonl"] in results/ntrex128/MANIFEST.json (137051a8...).
`--check` rebuilds in memory and compares with the committed file and the manifest, writing nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "ntrex_raw"
OUT = ROOT / "data" / "ntrex128_zh_tr.jsonl"
MANIFEST = ROOT / "results" / "ntrex128" / "MANIFEST.json"
N_ROWS = 1997


def read_lines(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()  # upstream files are CRLF
    if len(lines) != N_ROWS:
        sys.exit(f"{path.name}: {len(lines)} lines, expected {N_ROWS}")
    return lines


def build() -> bytes:
    zh = read_lines(RAW / "newstest2019-ref.zho-CN.txt")
    tr = read_lines(RAW / "newstest2019-ref.tur.txt")
    rows = (
        json.dumps({"id": f"ntrex_{i:04d}", "source_zh": z, "reference_tr": t}, ensure_ascii=False) + "\n"
        for i, (z, t) in enumerate(zip(zh, tr), start=1)
    )
    return "".join(rows).encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with the committed file; write nothing")
    args = parser.parse_args()
    data = build()
    digest = hashlib.sha256(data).hexdigest()
    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))["data_sha256"]["data/ntrex128_zh_tr.jsonl"]
    print(f"rows={N_ROWS} sha256={digest} manifest_match={digest == expected}")
    if digest != expected:
        sys.exit(1)
    if args.check:
        if OUT.read_bytes() != data:
            sys.exit(f"{OUT.relative_to(ROOT)} differs from the rebuild")
        print("committed file matches the rebuild")
    else:
        OUT.write_bytes(data)
        print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
