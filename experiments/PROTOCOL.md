# CH2TR Frozen Experiment Protocol (v1)

> **FROZEN:** This protocol is frozen upon scaffold creation. Any modification requires a dated entry in `docs/decisions.md` and a new versioned protocol document. Never alter frozen evaluation artifacts in place.

## 1. Research Question

Compare **direct translation** (`zh → tr`) against **English-pivot translation** (`zh → en → tr`) across quality, meaning preservation, linguistic error types, and latency. English is never source or final target.

## 2. Systems Under Test

| System Key | Model ID(s) | Pipeline | Notes |
|---|---|---|---|
| `nllb_direct` | `facebook/nllb-200-distilled-600M` | Direct (`zho_Hans → tur_Latn`) | Same weights as `nllb_pivot` |
| `nllb_pivot` | `facebook/nllb-200-distilled-600M` | Pivot (`zho_Hans → eng_Latn → tur_Latn`) | Intermediate English saved |
| `m2m100_direct` | `facebook/m2m100_418M` | Direct (`zh → tr`) | Same weights as `m2m100_pivot` |
| `m2m100_pivot` | `facebook/m2m100_418M` | Pivot (`zh → en → tr`) | Intermediate English saved |
| `opus_pivot` | `Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr` | Pivot (`zh → en → tr`) | No direct `zh → tr` OPUS-MT exists |
| Reverse (`tr → zh`) | NLLB direct/pivot + `opus-mt-tc-big-tr-en` → `opus-mt-en-zh` | Reverse | Scored with `--tokenize zh` |

## 3. Splits & Leakage Policy

- **FLORES+ (`openlanguagedata/flores_plus`, v5.0, gated):** `cmn_Hans` (Chinese) and `tur_Latn` (Turkish), aligned on `id`.
  - `dev` = **997** sentences (validation only; never train).
  - `devtest` = **1,012** sentences (frozen held-out test set).
- **`test_300.jsonl`:** 250 stratified `devtest` sentences + 50 primary diagnostic sentences (`data/diagnostics/zh_tr_diagnostics.jsonl`).
- **Leakage audit:** SHA-256 exact match + character/n-gram overlap must equal 0 (`data/leakage_audit.json`).

## 4. Decoding Settings

- Primary: **beam search** (`num_beams=4`).
- Ablation on `test_300`: **greedy** (`num_beams=1`) vs. **beam** (`num_beams=4`), logging per-sentence wall-clock latency.

## 5. Automatic Metrics

- sacreBLEU `2.6.0`: `13a` for `tr` target; `--tokenize zh` mandatory for `zh` target.
- chrF++ (`word_order=2`).
- COMETKiwi (`Unbabel/wmt22-cometkiwi-da`, gated) as primary neural metric; COMET-da (`Unbabel/wmt22-comet-da`, OOD caveat) as secondary; METEOR as supplementary.
- Paired bootstrap 95% CIs (`--paired-bs-n 3000`).

## 6. LLM-as-a-Judge Council & Kappa

- **Panel (PoLL-inspired, arXiv:2404.18796):** 3 judges (`configs/judges.yaml`) — NVIDIA NIM (`qwen3` / `deepseek-v3.2`, slug verified live), Claude (`claude-haiku-4-5-20251001`), Gemini (`gemini-2.5-flash-lite`). Temperature `0`, strict JSON, zero dropped rows.
- **Rounds on `test_300` (stateless):**
  - **Round 1:** Blind, reference-free (A = Direct, B = Pivot).
  - **Round 2:** Fresh session, identical prompt with A/B swapped (A = Pivot, B = Direct).
  - **Round 3:** Reference-aware + source/reference conflict flagging.
- **Aggregation:** 2-of-3 majority vote per round; auto-escalate to `REVIEW` on a 3-way split, 2+ `REVIEW` votes, or a Round 1↔2 majority flip.
- **Kappa definitions:** Map positional labels back to system identities **before** computing swap consistency. Report swap-remapped Cohen's κ, pairwise κ per judge pair, council Fleiss' κ (`statsmodels`), 4×4 confusion matrices, REVIEW + conflict rates, and human-vs-LLM κ (`evals/human_blind_labels.jsonl`). Interpret with McHugh (2012) bands (0.60–0.80 substantial, >0.80 near-perfect, <0.60 warning) explicitly labeled as rules of thumb.
