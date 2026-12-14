# Dataset Card — CH2TR

## Primary Benchmark: FLORES+ (`openlanguagedata/flores_plus`)

| Property | Value |
|---|---|
| Dataset ID | `openlanguagedata/flores_plus` (v5.0, 231 varieties) |
| Dataset revision | Not pinned: `scripts/01_prepare_flores.py` loads the release on the Hub; the SHA-256 values in `data/splits/*.ids.jsonl` identify the exact text that was scored |
| License | CC-BY-SA-4.0 (see `licenses/CC-BY-SA-4.0.txt`) |
| Access | **Gated** on Hugging Face Hub (accept terms + `hf auth login` on the data owner's own account: Almutesim, `Sam-Ali23`; no automated tool handles the token; `BLOCKED.md` item 4a) |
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
- `test_300.jsonl`: **250** stratified devtest sentences (proportional largest-remainder allocation over FLORES+ `domain` × source-length tercile, terciles cut on the 1,012 devtest `source_zh` lengths, `random.Random(20261214)`; the rule is recorded in each record of the local, gitignored `data/raw/test_300.jsonl`, and the rule, seed, cut points and per-stratum counts in `data/splits/split_manifest.json`) + **50** primary diagnostic sentences (`data/diagnostics/zh_tr_diagnostics.jsonl`).
- `dev_997.jsonl`: 997 dev sentences, validation only.

## Leakage Audit

`scripts/01_prepare_flores.py` audits NFC-normalised Chinese source text for three pairs: dev ∩ devtest; diagnostics (primary and reverse) ∩ (dev ∪ devtest); and tuning data ∩ test, which is empty because nothing is tuned (beam=4 is fixed a priori; greedy vs beam=4 is reported only). Each pair uses exact SHA-256 and character 5-gram Jaccard ≥ 0.85. It writes `data/leakage_audit.json`; any overlap aborts the run (exit 2). The audit is done: the committed file reads `ZERO_OVERLAP_VERIFIED` (audit v1.1, 2026-12-10, PR #5; 997 dev, 1,012 devtest, 50 + 10 diagnostic items, 0 overlaps).

## Secondary & Reference Corpora

- **NTREX-128** (`MicrosoftTranslator/NTREX`, `NTREX-128/`; Federmann, Kocmi and Xin 2022; CC-BY-SA-4.0, `NOTICE` item 6): Verified filenames recorded in `data/splits/ntrex_filenames.json` (`newstest2019-ref.zho-CN.txt`, `newstest2019-ref.tur.txt`, `newstest2019-src.eng.txt`). The second test set (1,997 rows) is built from the Chinese and Turkish reference files by `scripts/build_ntrex_jsonl.py`. Those two files are committed unmodified in [`data/ntrex_raw/`](../data/ntrex_raw/README.md) (CC BY-SA 4.0, upstream commit `468c6b6`); the built input is committed as `data/ntrex128_zh_tr.jsonl`, and `results/ntrex128/MANIFEST.json` records the SHA-256 of both files and of the built input.
- **OPUS zh–tr placeholder**: `data/splits/opus_zh_tr.json` is unpopulated (`status: pending_live_refresh`, no corpus listed); no OPUS corpus is used.
