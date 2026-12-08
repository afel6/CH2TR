# Decision Log — CH2TR

All major scope, dataset, modeling, and evaluation decisions are recorded here with date and primary-source evidence. Frozen protocol or split changes require a new dated entry here rather than editing frozen files in place.

---

### 2026-12-08 — Language Pair: Simplified Chinese (`zh`) → Turkish (`tr`)
- **Decision:** Evaluate direct (`zh → tr`) vs. English-pivot (`zh → en → tr`), plus reverse (`tr → zh`) while GPU is warm. English is never source or final target.
- **Rationale:** Maximally tests pivot loss across typologically distant families (isolating SVO Chinese, agglutinative SOV Turkish, analytic SVO English pivot).

### 2026-12-08 — Judge & Diagnostic Evaluation Subset Size: `N = 300`
- **Decision:** Build `test_300.jsonl` = 250 stratified FLORES+ devtest sentences + 50 primary diagnostic sentences (10 categories × 5). Full devtest (1,012) is still translated and scored with automatic metrics.
- **Rationale:** Keeps 3-judge × 3-round council evaluation within free-tier/budget limits while preserving statistical power and targeted linguistic coverage.

### 2026-12-08 — No LoRA / Fine-Tuning on the Critical Path
- **Decision:** Do not fine-tune NLLB-600M (or any other model) on the critical path.
- **Rationale:** Although LoRA on NLLB-600M fits on a T4 GPU, no published benchmark establishes a reliable LoRA BLEU gain for `zh → tr`, and parallel-data curation would eliminate schedule margin before the 14 December 2026 presentation. FLORES+ strictly forbids training on its splits.

### 2026-12-08 — JAG Abstention Judge: UNVERIFIED (Not Scheduled)
- **Decision:** Do not schedule JAG abstention-judge integration.
- **Evidence:** Primary-source search across Hugging Face, arXiv, and GitHub found no LLM-as-a-Judge abstention model named "JAG" (`xyzzzh/Jag` is a visual-grounding bounding-box model). Follow up with the professor for an exact repository URL if desired as post-project work.

### 2026-12-08 — FLORES+ Simplified Chinese Code: `cmn_Hans` (NOT `zho_Hans`)
- **Decision:** Enforce `cmn_Hans` in all `openlanguagedata/flores_plus` dataset-loading code, `zho_Hans` only in NLLB model/tokenizer contexts and the sacreBLEU `flores200` tokenizer context.
- **Evidence:** Verified against `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, gated): `load_dataset('openlanguagedata/flores_plus', 'zho_Hans')` fails; `cmn_Hans` and `tur_Latn` are the valid configs (997 dev / 1,012 devtest).

### 2026-12-08 — No Direct OPUS-MT Model for `zh ↔ tr`
- **Decision:** Use OPUS-MT strictly as a two-hop English pivot (`Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr`; reverse `Helsinki-NLP/opus-mt-tc-big-tr-en` → `Helsinki-NLP/opus-mt-en-zh`).
- **Evidence:** Verified on Hugging Face Hub: `Helsinki-NLP/opus-mt-zh-tr` and `opus-mt-tr-zh` do not exist. All four pivot models verified live on 2026-12-08.

### 2026-12-08 — `transformers` Pinned Below v5 (`>=4.44,<5.0.0`)
- **Decision:** Pin `transformers==4.57.6` (`>=4.44,<5.0.0`) and `huggingface-hub==0.36.2` (`<1.0`).
- **Evidence:** `transformers` v5 removed the translation pipeline API; `transformers==4.57.6` is the latest v4 release and requires `huggingface-hub>=0.34.0,<1.0`.
