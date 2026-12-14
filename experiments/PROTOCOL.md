# CH2TR Frozen Experiment Protocol (v1.1, amended 2026-12-08)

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
- **`test_300.jsonl`:** 250 stratified `devtest` sentences (FLORES+ `domain` × devtest length tercile, proportional, `random.Random(20261214)`) + 50 primary diagnostic sentences (`data/diagnostics/zh_tr_diagnostics.jsonl`).
- **Leakage audit:** on NFC text, dev ∩ devtest and diagnostics (primary + reverse) ∩ (dev ∪ devtest): SHA-256 exact match + character 5-gram overlap must equal 0. No tuning set exists (`data/leakage_audit.json`, audit v1.1).

## 4. Decoding Settings

- Primary: **beam search** (`num_beams=4`).
- Ablation on `test_300`: **greedy** (`num_beams=1`) vs. **beam** (`num_beams=4`), logging per-sentence wall-clock latency.

## 5. Automatic Metrics

- sacreBLEU `2.6.0`: `13a` for `tr` target; `--tokenize zh` mandatory for `zh` target.
- chrF++ (`word_order=2`).
- COMETKiwi (`Unbabel/wmt22-cometkiwi-da`, gated) as primary neural metric; COMET-da (`Unbabel/wmt22-comet-da`, OOD caveat) as secondary; exact-match METEOR as a supplementary diagnostic.
- Paired bootstrap 95% CIs (`--paired-bs-n 3000`) over segment scores, for chrF++ and both COMET models, every system on the same devtest items. Scoring runs use Python 3.12.

## 6. LLM-as-a-Judge Council & Kappa

- **Panel (PoLL-inspired, arXiv:2404.18796):** 3 judges (`configs/judges.yaml`; Gemini judges the team diagnostics only, so FLORES+ items get NIM and Claude, §7 v1.1) — NVIDIA NIM (slug chosen live from `GET /v1/models` with the team key; slug and date recorded in `configs/judges.yaml`), Claude (`claude-haiku-5-5`, fallback `claude-haiku-4-5-20251001`), Gemini (`gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`). Temperature `0` for the NIM judge only: Claude (`anthropic>=2.18,<3`, API 2026-10-21) rejects sampling parameters and Gemini 3.x ignores them, so both run at default sampling and judge consistency is measured by the Round 1↔2 swap. Strict JSON (schema-constrained structured outputs for Claude and Gemini; schema validation for all), zero dropped rows. Judgment rows store a prompt SHA-256, never the prompt text.
- **Rounds on `test_300` (stateless):**
  - **Round 1:** Blind, reference-free (A = Direct, B = Pivot).
  - **Round 2:** Fresh session, identical prompt with A/B swapped (A = Pivot, B = Direct).
  - **Round 3:** Reference-aware + source/reference conflict flagging.
- **Aggregation:** 2-of-3 majority vote per round on diagnostics; on FLORES+ devtest items, where Gemini does not judge (§7 v1.1), NIM and Claude must agree. Auto-escalate to `REVIEW` on any split (3-way, or 1–1 with two judges), 2+ `REVIEW` votes, or a Round 1↔2 majority flip.
- **Kappa definitions:** Map positional labels back to system identities **before** computing swap consistency. Report swap-remapped Cohen's κ, pairwise κ per judge pair, council Fleiss' κ (`statsmodels`), 4×4 confusion matrices, REVIEW + conflict rates, and human-vs-LLM κ (`evals/human_blind_labels.jsonl`). Interpret with McHugh (2012) bands (0.60–0.80 substantial, >0.80 near-perfect, <0.60 warning) explicitly labeled as rules of thumb.

## 7. Amendments

v1 text: `git show b8f195d:experiments/PROTOCOL.md`. Each amendment has a dated entry in `docs/decisions.md`; per-finding detail: `git show c509223:docs/REVIEW-FIXES.md`.

### v1.1 — 2026-12-08 (review-fix round)
- §6 judges: Claude `claude-haiku-5-5` at default sampling with structured outputs; Gemini `gemini-3.5-flash-lite` at default sampling; temperature `0` applies to the NIM judge only; consistency measured by the Round 1↔2 swap. NIM slug and Gemini/NIM data-use decisions are recorded before any live run (`scripts/05_run_judges.py` refuses otherwise).
- §5/§6 strata: headline automatic metrics, council verdicts and every κ (human-vs-LLM included, with a 95% CI) use devtest items only; the 50 diagnostics and 10 reverse items are a separate stratum, scored after the outside native check and never pooled (English-original confound, `docs/decisions.md`).
- §5 metrics: `configs/evaluation/metrics.json` v1.1 drops a false note about sacreBLEU's `flores200` tokenizer (not used); no metric setting changed (BLEU `13a` / `zh`, chrF++ `word_order=2`, bootstrap `n=3000`).
- §6 panel (Raouf's decision, 2026-12-08): no billed Gemini; FLORES+ text never goes to Gemini on any tier. Gemini judges the team diagnostics only (`LiveGeminiJudge.flores_allowed = False`); FLORES+ devtest verdicts, pairwise κ and Fleiss' κ on the headline stratum come from NIM and Claude.
- §3 splits: the leakage audit names its pairs and hashes NFC text (review M6); the 250-item devtest sample uses seed 20261214 (was 42) and devtest length terciles (were fixed 30/65-character cuts) (review M7). No sample had been drawn yet, so no result changes.
- §5 metrics: METEOR is exact-match only (review M12); scoring runs use Python 3.12 (M10); COMET gets the same paired bootstrap as chrF++ (L14); the COMET out-of-distribution caveat is marked unverified and extends to COMETKiwi (L1).

### v1.2 — PROPOSED 2026-12-10 (Mohamed; not in force until Raouf records `prompt_v2_approval`)
- §6 prompts: v2 judge prompts (`ch2tr.judging.prompts.build_prompt`, `docs/judging.md` §3): direction-specific
  rubrics for zh→tr and tr→zh, nonce-bounded untrusted-data blocks, closed `error_codes_A/B` and `conflict_types`
  replacing free-text error and conflict notes, and a no-quoting rule. The v1 text above stays byte-identical and is
  the only version a live run may use until approval.
- Note 2026-12-14 (history, rules above unchanged): the live NIM run after the deadline used the batched emergency prompt `v1-batch-terse` (5 items per call; the v1 text inside a batch wrapper), not the one-item-per-call v1 prompt; see `results/final/report.md` ("Deviations from the frozen protocol") and `docs/decisions.md`.
- §6 reporting (implemented, a correction rather than a change of method): kappa with expected agreement 1 is
  reported as undefined; CIs for every kappa and rate; Round 3 conflict and preference-change rates per vote and per
  item; the reference-free final and the Round 3 decision are reported side by side.
