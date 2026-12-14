# NTREX-128 raw data (Chinese and Turkish)

The two NTREX-128 files used for the second test set (`results/ntrex128/`), committed unmodified.

| File | Lines | SHA-256 |
|---|---|---|
| `newstest2019-ref.zho-CN.txt` | 1,997 | `8bcd6f0868d33f26c8da12f55a82f66088a7b60a5f7b0b1a99dcec51daa8054a` |
| `newstest2019-ref.tur.txt` | 1,997 | `bd0c3978cb7d283ee5f8834d90a32fe2ffd0c71e4b133c677cff259d07a70ea9` |

- **Source:** [`MicrosoftTranslator/NTREX`](https://github.com/MicrosoftTranslator/NTREX), `NTREX-128/` directory, commit `468c6b69c7f6a75d31d4743d9daba2af566cc18d`. The filenames are recorded in [`data/splits/ntrex_filenames.json`](../splits/ntrex_filenames.json).
- **Check:** both hashes equal the `data_sha256` entries for `data/ntrex_raw/` in [`results/ntrex128/MANIFEST.json`](../../results/ntrex128/MANIFEST.json), so these are the exact files the NTREX-128 runs read. Line ending: CRLF, as upstream; `.gitattributes` keeps the bytes unchanged.
- **Line pairing:** line *i* of the Chinese file and line *i* of the Turkish file translate the same English news sentence (NTREX-128 is English-original).
- **Cleaned run input:** [`data/ntrex128_zh_tr.jsonl`](../ntrex128_zh_tr.jsonl) (1,997 rows: `id`, `source_zh`, `reference_tr`) is the file the runs read; its SHA-256 `137051a8…` matches `MANIFEST.json`. Row *i* is line *i* of each raw file, unchanged. `python scripts/build_ntrex_jsonl.py` rebuilds it byte for byte from these two files (`--check` compares without writing).
- **Licence:** CC BY-SA 4.0 ([`licenses/CC-BY-SA-4.0.txt`](../../licenses/CC-BY-SA-4.0.txt), [NOTICE](../../NOTICE) item 6). The files are unchanged.
- **Citation:** Christian Federmann, Tom Kocmi and Ying Xin. 2022. "NTREX-128 – News Test References for MT Evaluation of 128 Languages." In *Proceedings of the First Workshop on Scaling Up Multilingual Evaluation (SUMEval)*.
