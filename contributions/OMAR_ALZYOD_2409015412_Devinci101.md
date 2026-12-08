# Contribution Record — Omar Alzyod

- **Role:** Translation Pipelines Engineer
- **Student ID:** 2409015412
- **GitHub Login:** `Devinci101`

## Owned Paths

- `src/ch2tr/translation/`
- `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`
- `configs/decoding/`
- `outputs/translations/*/run-manifest.json`

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| NLLB-200-distilled-600M direct (`zh→tr`) and pivot (`zh→en→tr`) runs on devtest + diagnostics | Not started | Pending PR |
| M2M100-418M direct and pivot replication runs | Not started | Pending PR |
| OPUS-MT pivot chain (`opus-mt-zh-en` → `opus-mt-tc-big-en-tr`) + reverse (`tr→zh`) runs | Not started | Pending PR |
| Greedy vs. beam=4 sweep + latency logging & run manifests | Not started | Pending PR |
