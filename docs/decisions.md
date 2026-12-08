# Decision Log — CH2TR

All major scope, dataset, modeling, and evaluation decisions are recorded here with date and primary-source evidence. Frozen protocol or split changes require a new dated entry here rather than editing frozen files in place.

---

### 2026-12-08 — Language Pair: Simplified Chinese (`zh`) → Turkish (`tr`)
- **Decision:** Evaluate direct (`zh → tr`) vs. English-pivot (`zh → en → tr`), plus reverse (`tr → zh`) while GPU is warm. English is never source or final target.
- **Rationale:** Maximally tests pivot loss across typologically distant families (isolating SVO Chinese, agglutinative SOV Turkish, analytic SVO English pivot).

### 2026-12-08 — Judge & Diagnostic Evaluation Subset Size: `N = 300`
- **Decision:** Build `test_300.jsonl` = 250 stratified FLORES+ devtest sentences + 50 primary diagnostic sentences (10 categories × 5). Full devtest (1,012) is still translated and scored with automatic metrics.
- **Rationale:** Keeps 3-judge × 3-round council evaluation within budget limits while preserving statistical power and targeted linguistic coverage. (Amended 2026-12-08: "free-tier" removed; see the FLORES+ data-use entry below.)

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

### 2026-12-08 — Judges: Claude at default sampling with structured outputs (review K2, M1–M3)
- **Decision:** `anthropic>=2.18,<3`. Claude judge `claude-haiku-5-5` (fallback `claude-haiku-4-5-20251001`): no `temperature`/`top_p`/`top_k`, thinking disabled, strict JSON via `output_config` JSON schema; a `refusal` or `max_tokens` stop is an error, never a verdict. Gemini judge `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`): schema-constrained JSON, no sampling parameters. NIM judge: temperature `0`; slug chosen live from `GET https://integrate.api.nvidia.com/v1/models` with the team key and recorded (`slug_status: verified`, `slug_verified_on`) in `configs/judges.yaml` before any live run. All three SDK clients retry 429/5xx with backoff (`max_retries=6`).
- **Evidence (checked 2026-12-08):** `anthropic` 2.x sends API version `2026-10-21`, which returns 400 for any `temperature`/`top_p`/`top_k` on every model; installed `anthropic==2.18.0` `Messages.create` has no `temperature` parameter. Claude Haiku 5.5 also rejects non-default sampling and `budget_tokens`. Gemini API docs: on Gemini 3.5 Flash-Lite, `temperature`/`top_p`/`top_k` are deprecated and ignored. Do not use: `claude-sonnet-4-5-20250929` (retired 2026-11-30, requests 404), `gemini-2.0-flash` (shut down 2026-06-01), `gemini-2.5-flash-lite` (access needs prior Gemini 2.5 usage). The NIM "40 RPM" figure comes from forum reports and is unofficial; per-token billing is unverified.
- **Consequence:** Claude and Gemini verdicts are not deterministic. Judge self-consistency is measured by the Round 1↔2 swap (swap-remapped κ), already reported under PROTOCOL §6. Protocol updated to v1.1 (`experiments/PROTOCOL.md` §7).

### 2026-12-08 — FLORES+ data use: no re-hosting, no text in derived files, judges gated (review K1)
- **Decision:** Commit only `data/splits/*.ids.jsonl` (`{id, split, sha256_src, sha256_ref}`); FLORES+ text stays in gitignored `data/raw/`. Prediction rows hold `{id, system, direction, hypothesis, intermediate_en, …}` with no source/reference text; judgment rows store a prompt SHA-256, never the prompt. `outputs/**/*.jsonl` is gitignored at any depth. README/slide/analysis examples quote text only from `diag_*` items.
- **Evidence:** FLORES+ gate fields: "I agree not to re-host FLORES+ in places where it could be picked up by web crawlers" and "If I evaluate using FLORES+, I will ensure that its contents are not in the training data". Gemini free-tier content is used to improve Google products; NVIDIA trial data-use terms are unchecked.
- **Open (BLOCKED.md, Raouf):** billed Gemini project vs. keeping FLORES+ items away from Gemini; NVIDIA NIM trial data-use terms. Until each is recorded as `data_use_decision` in `configs/judges.yaml`, `scripts/05_run_judges.py` refuses live runs of that judge. This log does not make the billing decision.
