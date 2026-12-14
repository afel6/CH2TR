# Contribution Record: Almutesim Alakili

- **Role:** Data Engineer
- **Student ID:** 220911336
- **GitHub Login:** `Sam-Ali23` (commits show the author name `Almutesim Alakili`)

## Owned Paths

- `src/ch2tr/data/`
- `scripts/01_prepare_flores.py`
- `configs/datasets/`
- `data/splits/`, `data/leakage_audit.json`, `data/README.md`
- `docs/dataset.md`

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| FLORES+ gated access (`cmn_Hans` / `tur_Latn`), preparation run (`scripts/01_prepare_flores.py`) & split verification (997 / 1,012); frozen split ids and manifest committed | Done | PR #5 (`4f408ed`; merged by him as `6d0ffca`, 2026-12-10): `data/splits/dev_997.ids.jsonl` (997 ids), `data/splits/devtest_1012.ids.jsonl` (1,012 ids), `data/splits/split_manifest.json` (dev 997 / devtest 1,012 / test_300 300) |
| Stratified `test_300` split ids (250 FLORES+ devtest + 50 diagnostics) & SHA-256 leakage audit (`data/leakage_audit.json`) | Done | PR #5 (`4f408ed`: `data/splits/test_300.ids.jsonl`; `549d784`: `data/leakage_audit.json`) reads `ZERO_OVERLAP_VERIFIED` (audit v1.1, 0 overlaps) |
| Private FLORES+ handoff to Omar for the Phase 3 translation runs (outside Git; FLORES+ text is never committed) | Done: Omar verified it against the PR #5 split hashes | [`docs/MEMBER3_TRANSLATION_RESULTS.md`](../docs/MEMBER3_TRANSLATION_RESULTS.md), `BLOCKED.md` item 10 |
| FLORES+ source file for the live judge run (`data/raw/test_300.jsonl`, git-ignored, 300 rows) | Done (13 Dec 2026, 20:56 TST): it matched the committed per-row hashes on 300 of 300 rows | `docs/decisions.md` (2026-12-13, night), `docs/open-items.md` item 3 |
| NTREX-128 filename verification & OPUS zh-tr corpus inventory | Not done in this submission | NTREX-128 was run in PR #9 (`results/ntrex128/`); no OPUS corpus inventory is committed |
| Final dataset card (`docs/dataset.md`) | Written by Raouf, not by Almutesim | `git log -- docs/dataset.md` |

Credit note: the loader, the `test_300` builder and the leakage-audit code (`src/ch2tr/data/`, `scripts/01_prepare_flores.py`) are Raouf's (`8df99f3`, later fixes by `afel6`). Almutesim's commits are the split id files, the split manifest and the leakage audit result (PR #5, which he merged).
