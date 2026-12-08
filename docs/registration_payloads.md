# Project 4 Registration Payloads (Ready to Submit)

Both payloads below are ready for course registration. Submit **Option 1 (`zh → tr`)** as the primary choice; use **Option 2 (`ar → tr`)** only if `zh → tr` is already claimed by another team. English is never source or final target in either option.

---

## Option 1 — Primary Choice: Simplified Chinese → Turkish (`zh → tr`)

- **Project Title:** CH2TR — Direct vs. English-Pivot Machine Translation from Simplified Chinese (`zh`) to Turkish (`tr`)
- **Repository:** `afel6/CH2TR` (MIT license for team code)
- **Team (6 members):**
  1. Abdalraouf Alkabir (`2309015482`, `afel6`) — Lead, Integration & QA
  2. Almutesim Alakili (`220911336`, `Sam-Ali23`) — Data Engineer
  3. Omar Alzyod (`2409015412`, `Devinci101`) — Translation Pipelines Engineer
  4. Abdullah Gamal (`2309015819`, `abdu3061`) — Metrics Engineer
  5. Mohamed Kamaleldin Eliwa (`2309015740`, `mokamaleldin`) — Judge Engineer
  6. Raşit Isaoglu (`2309015397`, `Rxd3`) — Linguistics & Presentation Lead
- **Research Question:** How does **direct translation** (`zh → tr`) compare against **English-pivot translation** (`zh → en → tr`) on translation quality, meaning preservation, linguistic error types (kinship, politeness, evidentiality, topic-comment, idioms), and latency?
- **Benchmark & Splits:** `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, gated; `cmn_Hans` / `tur_Latn`, 997 dev validation-only / 1,012 frozen devtest) + 50 targeted linguistic diagnostics (`test_300` = 250 stratified devtest + 50 diagnostics) + reverse `tr → zh` stress test. Zero-overlap SHA-256 leakage audit; never train on FLORES+.
- **Systems (all model IDs verified on Hugging Face Hub):**
  - `facebook/nllb-200-distilled-600M` (CC-BY-NC-4.0) — Direct (`zho_Hans → tur_Latn`) vs. Pivot (`zho_Hans → eng_Latn → tur_Latn`), identical weights, intermediate English saved.
  - `facebook/m2m100_418M` (MIT) — Direct (`zh → tr`) vs. Pivot (`zh → en → tr`) replication.
  - OPUS-MT two-hop pivot (no direct `zh ↔ tr` OPUS-MT exists): `Helsinki-NLP/opus-mt-zh-en` (BLEU 36.1, chrF2 0.548 on Tatoeba-test.zho.eng) → `Helsinki-NLP/opus-mt-tc-big-en-tr` (BLEU 42.3 Tatoeba / 31.4 Flores-101, chrF2 0.68726); reverse `Helsinki-NLP/opus-mt-tc-big-tr-en` (BLEU 37.6 Flores-101) → `Helsinki-NLP/opus-mt-en-zh` (BLEU 31.4, chrF2 0.268 on Tatoeba-test.eng.zho).
- **Evaluation & Validation:** sacreBLEU `2.6.0` (`13a` for `tr`, mandatory `--tokenize zh` for reverse `zh`), chrF++ (`word_order=2`), COMETKiwi (`Unbabel/wmt22-cometkiwi-da`, primary neural, gated), COMET-da (`Unbabel/wmt22-comet-da`, reported as pair-OOD), METEOR (supplementary), paired bootstrap 95% CIs (`n=3000`); PoLL-style council (NVIDIA NIM + `claude-haiku-5-5` on all items; `gemini-3.5-flash-lite` on the team's diagnostics only, never FLORES+) across stateless Rounds 1–3 with A/B swap remapping, Cohen's κ, Fleiss' κ, and 100-item blinded human validation (hop-2 `en → tr` + monolingual Turkish fluency) plus outside native-speaker spot check.

---

## Option 2 — Fallback Choice: Arabic → Turkish (`ar → tr`)

Use only if `zh → tr` is unavailable at registration.

- **Project Title:** Direct vs. English-Pivot Machine Translation from Modern Standard Arabic (`ar`) to Turkish (`tr`)
- **Research Question:** Compare direct (`ar → tr`) vs. English-pivot (`ar → en → tr`) translation across quality, meaning preservation, morphological/pragmatic fidelity, and latency; English is never source or final target.
- **Benchmark & Splits:** `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, gated; `arb_Arab` / `tur_Latn`, 997 dev / 1,012 devtest) + 50 targeted Arabic–Turkish diagnostics (shared loanwords/false friends, VSO/SVO word order, evidentiality, gender agreement, honorifics).
- **Systems (verified model cards):**
  - `facebook/nllb-200-distilled-600M` — Direct (`arb_Arab → tur_Latn`) vs. Pivot (`arb_Arab → eng_Latn → tur_Latn`).
  - `facebook/m2m100_418M` — Direct (`ar → tr`) vs. Pivot (`ar → en → tr`).
  - OPUS-MT direct baseline exists for this backup pair: `Helsinki-NLP/opus-mt-ar-tr` (model card: BLEU **33.1**, chrF2 **0.619** on Tatoeba-test.ara.tur) and reverse `Helsinki-NLP/opus-mt-tr-ar` (BLEU **14.9**, chrF2 **0.455**; multi-target, so every input needs the sentence-initial token `>>ara<<`), enabling a direct vs. pivot OPUS-MT comparison in addition to NLLB and M2M100.
- **Evaluation & Validation:** Identical frozen protocol (sacreBLEU, chrF++, COMETKiwi, COMET-da, paired bootstrap `n=3000`, Rounds 1–3 judge council (Gemini on team diagnostics only, never FLORES+), Cohen's κ / Fleiss' κ, and direct bilingual Arabic–Turkish human validation by team members).
