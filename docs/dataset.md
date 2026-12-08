# Dataset Card — CH2TR

## Primary Benchmark: FLORES+ (`openlanguagedata/flores_plus`)

| Property | Value |
|---|---|
| Dataset ID | `openlanguagedata/flores_plus` (v5.0, 231 varieties) |
| License | CC-BY-SA-4.0 (see `licenses/CC-BY-SA-4.0.txt`) |
| Access | **Gated** on Hugging Face Hub (accept terms + `hf auth login`, Raouf only — see `BLOCKED.md`) |
| Simplified Chinese config | **`cmn_Hans`** |
| Turkish config | **`tur_Latn`** |
| Validation split (`dev`) | **997** sentences per language (validation only) |
| Held-out test split (`devtest`) | **1,012** sentences per language (frozen test set) |
| Raw text in Git? | **No** — never commit raw FLORES+ text (`data/raw/` is gitignored); only `data/splits/*.ids.jsonl` (ids + hashes) are committed |
| Training allowed? | **No** — FLORES+ card forbids training on FLORES+ |

## Critical Code-System Warning: The `cmn_Hans` Trap

Two distinct language-code systems appear in CH2TR. Keep them strictly separate:

1. **FLORES+ dataset loading (`datasets.load_dataset`)**: Simplified Chinese is **`cmn_Hans`**, NOT `zho_Hans`. Calling `load_dataset('openlanguagedata/flores_plus', 'zho_Hans')` **fails**.
2. **NLLB-200 model tokenizer / forced BOS token**: Uses NLLB language codes (`zho_Hans`, `eng_Latn`, `tur_Latn`).

sacreBLEU's `flores200` tokenizer is a single SentencePiece model with no language-code input, and CH2TR does not use it (BLEU: `13a` for Turkish targets, `zh` for Chinese targets).

## Evaluation Subsets

- `devtest_1012.jsonl`: All 1,012 aligned FLORES+ devtest sentences (`zh`, `tr`, `en`, aligned on `id`).
- `test_300.jsonl`: **250** stratified devtest sentences (balanced across FLORES+ topics/domains and sentence-length buckets; stratification rule recorded in each record) + **50** primary diagnostic sentences (`data/diagnostics/zh_tr_diagnostics.jsonl`).
- `dev_997.jsonl`: 997 dev sentences, validation only.

## Leakage Audit

`scripts/01_prepare_flores.py` computes a SHA-256 exact-match and character/n-gram overlap audit across splits and writes `data/leakage_audit.json`. Any overlap aborts the run (exit 2).

## Secondary & Reference Corpora

- **NTREX-128** (`MicrosoftTranslator/NTREX`, `NTREX-128/`): Verified filenames recorded in `data/splits/ntrex_filenames.json` (`newstest2019-ref.zho-CN.txt`, `newstest2019-ref.tur.txt`, `newstest2019-src.eng.txt`).
- **OPUS zh–tr inventory**: Recorded in `data/splits/opus_zh_tr.json`.
