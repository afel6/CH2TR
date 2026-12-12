# Contribution Record — Almutesim Alakili

- **Role:** Data Engineer
- **Student ID:** 220911336
- **GitHub Login:** `Sam-Ali23`

## Owned Paths

- `src/ch2tr/data/`
- `scripts/01_prepare_flores.py`
- `configs/datasets/`
- `data/splits/`, `data/leakage_audit.json`, `data/README.md`
- `docs/dataset.md`

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| FLORES+ gated data loader (`cmn_Hans` / `tur_Latn`) & split verification (997 / 1,012) | Not started | Pending PR |
| Stratified `test_300.jsonl` builder & SHA-256 leakage audit (`data/leakage_audit.json`) | Done | PR #5 (merged 2026-12-10): `data/splits/test_300.ids.jsonl`; `data/leakage_audit.json` reads `ZERO_OVERLAP_VERIFIED` (audit v1.1, 0 overlaps) |
| NTREX-128 filename verification & OPUS zh-tr corpus inventory | Not started | Pending PR |
| Final dataset card (`docs/dataset.md`) | Not started | Pending PR |
