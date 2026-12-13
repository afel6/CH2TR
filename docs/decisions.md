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
- **Rationale:** LoRA on NLLB-600M fits on a T4 GPU, but parallel-data curation would eliminate schedule margin before the 14 December 2026 presentation; the decision rests on that time cost alone. (We found no published LoRA BLEU gain for `zh → tr` in our search; that is an absence, not evidence. Review L13.) FLORES+ strictly forbids training on its splits.

### 2026-12-08 — JAG Abstention Judge: UNVERIFIED (Not Scheduled)
- **Decision:** Do not schedule JAG abstention-judge integration.
- **Evidence:** Primary-source search across Hugging Face, arXiv, and GitHub found no LLM-as-a-Judge abstention model named "JAG" (`xyzzzh/Jag` is a visual-grounding bounding-box model). Follow up with the professor for an exact repository URL if desired as post-project work.

### 2026-12-08 — FLORES+ Simplified Chinese Code: `cmn_Hans` (NOT `zho_Hans`)
- **Decision:** Enforce `cmn_Hans` in all `openlanguagedata/flores_plus` dataset-loading code, `zho_Hans` only in NLLB model/tokenizer contexts. (A `flores200` tokenizer clause was removed 2026-12-08; see the facts entry below.)
- **Evidence:** Verified against `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, gated): `load_dataset('openlanguagedata/flores_plus', 'zho_Hans')` fails; `cmn_Hans` and `tur_Latn` are the valid configs (997 dev / 1,012 devtest).

### 2026-12-08 — No Direct OPUS-MT Model for `zh ↔ tr`
- **Decision:** Use OPUS-MT strictly as a two-hop English pivot (`Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr`; reverse `Helsinki-NLP/opus-mt-tc-big-tr-en` → `Helsinki-NLP/opus-mt-en-zh`).
- **Evidence:** Verified on Hugging Face Hub: `Helsinki-NLP/opus-mt-zh-tr` and `opus-mt-tr-zh` do not exist. All four pivot models verified live on 2026-12-08.
- **Scope (review):** this holds for *bilingual* OPUS-MT models. The multilingual `Helsinki-NLP/opus-mt-tc-bible-big-mul-mul` (Apache-2.0, target token `>>tur<<`) lists `cmn` as a source and `tur` as a target: an optional same-family direct baseline, not added (time).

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
- **Decided (Raouf, 2026-12-08):** no billed Gemini project; see the Gemini entry below. **Still open (BLOCKED.md item 3, Raouf):** NVIDIA NIM trial data-use terms; until `nim_judge.data_use_decision` is recorded, `scripts/05_run_judges.py` refuses NIM live runs.

### 2026-12-08 — English-original confound; headline uses devtest only; diagnostics are a separate stratum (review H3, H4)
- **Decision:** Headline results use FLORES+ devtest items only: the 250 devtest items of `test_300` for council verdicts and every κ, and devtest items only for automatic metrics. The 50 `diag_*` (and 10 `rev_*`) items are a separate `diagnostic` stratum, never pooled into a headline number, and scored only after the outside native check: `scripts/04_eval_metrics.py` drops them unless `--score-diagnostics` is passed (then a separate `stratum=diagnostic` row), the paired bootstrap uses devtest items only, and `results/kappa_report.json` carries them under `diagnostics_stratum`. Human-vs-LLM κ follows the same split (the 60 devtest slots of the blind template feed the headline, the 40 diagnostic slots the diagnostic stratum) and reports a 95% CI. Category `gender_neutral` is renamed `gender_loss`: the Chinese side marks gender (她/他) and Turkish `o` loses it.
- **Evidence:** The FLORES+ dataset card says its translations are primarily from English; NTREX-128's only source file is `newstest2019-src.eng.txt`. The Chinese source and the Turkish reference are therefore both translations of the same English text, which structurally favours the English pivot. The diagnostics are the only Chinese-original items.
- **Consequence:** A pivot advantage on devtest may partly reflect the shared English original; every headline result carries this caveat (README Honest Limitations, slide 11). Diagnostic results were to be reported per category after the native check; amended 2026-12-12: they are not reported in this submission (see that entry). The model that drafted the 40 + 10 agent-drafted items was not logged, so a self-preference check against the Gemini judge is not possible (`data/README.md`). Protocol v1.1 (`experiments/PROTOCOL.md` §7).

### 2026-12-08 — Facts checked on 2026-12-08; a contradicting live check means stop and report (review H1, M4)
- **Decision:** Model IDs, SDK behaviour and dataset facts in this repo were checked on 2026-12-08 against the linked primary sources (provider model lists and docs, the Hugging Face Hub, the installed SDK signatures, dataset cards). They are not frozen truths: if a live check contradicts one, **stop and report it** (`BLOCKED.md` or the PR description) instead of working around it or "correcting" the check. Do-not-use judge IDs are listed in the K2 entry above, not in `configs/`.
- **Corrections applied:** sacreBLEU 2.6.0's `flores200` tokenizer is one SentencePiece model with no language-code input (`sacrebleu/tokenizers/tokenizer_spm.py`), and CH2TR never uses it, so the "keys on `zho_Hans`" claim was removed from `configs/evaluation/metrics.json` (frozen config bumped to `protocol_version` 1.1; no metric setting changed), `configs/datasets/flores_zh_tr.json`, README, `docs/dataset.md`, `docs/evaluation.md` and `docs/reproducibility.md`. README's "verified against Hugging Face Hub" sentence now covers only the translation and metric models. The NIM slug is no longer described as "verified live" (M3).

### 2026-12-08 — Dependency pins: numpy 1.26.4; the committed full set was unsatisfiable (review pins, H7)
- **Decision:** Apply the review's resolved pins (`datasets==5.0.1`, `numpy==1.26.4`, `protobuf==4.25.9`, `pytorch-lightning==2.6.6`, `anthropic>=2.18,<3`; the others were already pinned). Move `scipy` 1.18.1 → 1.17.1 and `pandas` 3.1.2 → 3.0.6, the newest releases that accept numpy 1.26. `requirements/dev.txt` uses the same numbers for shared packages.
- **Evidence:** `uv pip compile` (Python 3.12, win_amd64, 2026-12-08) on the scaffold's `requirements.txt`: "unbabel-comet==2.2.7 depends on numpy>=1.20.0,<2.0.0 and scipy==1.18.1 depends on numpy>=2.0.0,<2.8 … your requirements are unsatisfiable." CI installs only `requirements/dev.txt`, so this was never caught. With the new pins, `requirements.txt` and `requirements/gpu.txt` resolve on 3.12/Windows and `requirements/dev.txt` on 3.11/3.12 × Linux/Windows.
- **Not yet proven:** an actual install and GPU run on the 5070 Ti (`BLOCKED.md` item 9 runs it there). **Superseded:** Phase 3 ran on Omar Alzyod's RTX 3060 with the same `torch==2.14.1+cu130` build, as each committed run manifest records (`environment`).

### 2026-12-08 — Leakage pairs, stratification seed, one seed per diagnostic record (review M6, M7, M11, M13, L9, L12)
- **Leakage (M6):** the audit hashes NFC-normalised text and checks dev ∩ devtest and diagnostics (primary + reverse) ∩ (dev ∪ devtest), exact SHA-256 + character 5-gram Jaccard ≥ 0.85. There is no tuning set (beam=4 fixed a priori; greedy vs beam=4 reported only), so the review's third pair is empty by design. The committed `data/leakage_audit.json` said `ZERO_OVERLAP_VERIFIED` after comparing no FLORES+ text (`train_or_val: 0`); it was reset to `PENDING`. **Update 2026-12-10:** the audit ran with FLORES+ access (PR #5), and the committed file now reads `ZERO_OVERLAP_VERIFIED` (audit v1.1, 0 overlaps). `verify_submission.py --stage final` needs `ZERO_OVERLAP_VERIFIED` with dev texts compared, plus `results/handoff_manifest.json` (L12); the default `--stage scaffold` accepts `PENDING`.
- **Stratification (M7):** `random.Random(20261214)` (was 42), proportional largest-remainder allocation over FLORES+ `domain` × source-length tercile; terciles are cut on the 1,012 devtest `source_zh` lengths (were fixed 30/65-character cuts). Seed, cut points and per-stratum counts go into `data/splits/split_manifest.json`. No sample had been drawn (no FLORES+ access yet), so nothing is redrawn.
- **Seeds (M13):** `diag_11` held two seed sentences joined by " / ". It keeps the first (医生进了病房，她微笑着安慰病人。); the second (他在会议上发言，但我不知道他是谁。 / Toplantıda konuştu ama kim olduğunu bilmiyorum.) moved to the reverse file as `rev_04`, replacing the drafted, unchecked former `rev_04` (a senior-nurse sentence; dropped). Counts stay 50 + 10.
- **OpenSubtitles (M11):** dropped. `Helsinki-NLP/open_subtitles` is a loading script, which `datasets` ≥ 4 no longer runs (`datasets==5.0.1` is pinned). Subtitles are checked through the OPUS API only; an API error now records availability as unknown (`null`), not absent.
- **Reverse-file fields (L9):** keys not renamed (one schema, one loader); the swapped roles are documented in `docs/contracts/data.md` and `data/README.md`.

### 2026-12-08 — Metric caveats: exact-match METEOR, Python 3.12 scoring, one CI method (review M5, M10, M12, L1, L3, L14)
- **METEOR (M12):** NLTK 3.10.4's `meteor_score` defaults to an English Porter stemmer and English WordNet; without a `nltk.download('wordnet')` it raised `LookupError: Resource 'wordnet' not found` here. CH2TR now passes an identity stemmer and no synonyms: exact-match METEOR, reported as a diagnostic only.
- **Python (M10):** every scoring run uses Python 3.12; `04_eval_metrics.py` exits 2 on any other version. `pyproject.toml` keeps `>=3.11,<3.13` so CI can run 3.11 unit tests.
- **COMET (L1, L14):** the out-of-distribution caveat is marked unverified (neither card lists training pairs) and covers COMETKiwi too. The method supports the same paired bootstrap for COMET as for chrF++ (segment scores, `--paired-bs-n 3000`, `--with-comet`), but it was not run for this submission (see 2026-12-12); `04_eval_metrics.py` stops if systems were scored on different devtest items.
- **Card scores (M5, L3):** every OPUS-MT card score names its test set; card chrF is 0–1, sacreBLEU's is 0–100; card scores never enter a results table. The unreproduced "one-character change 80.91" figure was dropped (no input sentence was recorded).

### 2026-12-08 — Gemini never sees FLORES+; no billed Gemini (Raouf's decision; closes BLOCKED.md item 1)
- **Decision (Raouf):** no billed or paid Gemini project; make the pipeline as free as possible. FLORES+ source and reference text is never sent to Gemini, on any tier. The Gemini judge runs on the free tier and sees only the team's own diagnostics (`diag_*`/`rev_*` ids whose source text is in `data/diagnostics/`).
- **Enforced in code and config:** `LiveGeminiJudge.flores_allowed = False` (a class constant, not a config switch); `items_for_judge` in `src/ch2tr/judging/council.py` hands such a judge diagnostics only and stops the run if a diagnostic id carries text that is not in `data/diagnostics/`; `configs/judges.yaml` records the decision and `items: team_diagnostics_only`, and live runs refuse if that value changes. Tests: `tests/test_gemini_flores_guard.py`, which also checks that README, slide and doc examples quote only team diagnostics.
- **Consequence:** on FLORES+ devtest items the council is NIM + Claude; with two judges both must agree, and a 1–1 split escalates to `REVIEW` (`aggregate_council_round` previously returned an arbitrary label for a two-vote split). Headline pairwise and Fleiss' κ cover those two judges; Gemini appears in the diagnostics stratum only. PROTOCOL v1.1 §6/§7.
- **Outside the code:** FLORES+ files in `data/raw/` and `outputs/` must not be opened with a Gemini-backed coding assistant (for example Antigravity on a Gemini model); no check in this repo can enforce that (CONTRIBUTING §5).

### 2026-12-08 — Hugging Face gated access belongs to the data owners (Raouf's correction to review K3)
- **Decision (Raouf):** the dataset is not Raouf's part, so the Hugging Face login and gated-terms acceptance are not his either. Almutesim (Almutesim Alakili, `Sam-Ali23`, Data) accepts the FLORES+ terms and runs `hf auth login` on his own account; Abdullah (Abdullah Gamal, `abdu3061`, Metrics) does the same for COMETKiwi. Never an agent, never Raouf.
- **Applied:** `BLOCKED.md` (items 4a/4b, owner column, stop rule), `BLOCKERS.md`, `CONTRIBUTING.md` §7, `TEAM_TASKS.md` Phases 2 and 4, `SUBMISSION.md`, README, `docs/dataset.md`, `docs/reproducibility.md`, and the error messages in `env.py`, `flores.py` and `metrics.py` (one owner table, `GATED_REPO_OWNERS`).
- **Decided (BLOCKED.md item 10):** Phase 3 was planned on Raouf's 5070 Ti; it ran on Omar Alzyod's RTX 3060 (run manifests), and the METEOR, COMETKiwi and COMET-DA scoring was Abdullah Gamal's run.

### 2026-12-10 — Human blind sheet: draw, blinding and export (implemented in PR #8, merged 2026-12-13)
- **Annotator (team decision, 2026-12-12):** Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, is the blind annotator; he is a team member, not an independent external annotator. The blinding rules below apply to him.
- **Selection rule:** 60 devtest items drawn at random from the `test_300` devtest ids present in the council's paired file (`outputs/judgments/paired_test_300.jsonl`); 40 diagnostics stratified by category, 4 per category; the items go into the slots in random order. Building the sheet from the paired file makes the human A/B pair the same outputs the council judges.
- **No seed:** the draw uses OS randomness (`secrets.SystemRandom`) and has no seed option. A committed seed would let anyone recompute the key.
- **Balanced A/B:** half of each stratum has A = DIRECT (30/30 devtest, 20/20 diagnostics), shuffled.
- **Hidden from the annotator:** `item_id`, `diagnostic_category` and `intermediate_en` stay blank in the annotator's copy. The pivot's intermediate English next to the candidates would reveal which one is PIVOT; the item id and category would let him look the item up.
- **Hop-2 check deferred:** it needs `intermediate_en`, which unblinds PIVOT, so it is proposed as a separate pass after the labels lock. Fluency, `target_lang_ok` and hop-2 values are not exported in this version.
- **Export:** only `scripts/human_blind_labels.py export` writes `evals/human_blind_labels.jsonl` and the lock; the key stays with Mohamed and is never committed. Amended 2026-12-13: `reconstruct` also writes them when the key file is missing (see that entry).

### 2026-12-10 — Judge engineering hardening (Mohamed, `mokamaleldin`; builds on PR #6)
- **Decision (implemented, no protocol change):** reply parsing rejects duplicate keys, cut-off replies and
  refusals; failures carry safe codes only (no reply or provider text, no keys). Runs write an atomic
  `run_manifest.json`, checkpoint rows and can resume only with identical input, config, prompts and judges.
  Council rows carry review-reason codes and a reference-aware-change flag; missing or duplicate votes are technical
  errors, not `REVIEW`. Kappa is reported as `null` ("undefined") when expected agreement is 1 (previously 1.0 or
  0.0), with Wilson, asymptotic and bootstrap 95% CIs and explicit per-vote / per-item rate bases. Mock runs cannot
  be written under `results/` or `figures/`. `outputs/judgments/` is gitignored.
- **Decision (fail-closed gates, need Raouf's records before live runs):** FLORES+ text goes only to a judge whose
  class allows it **and** whose config records a dated `data_use_decision` and an `access_tier` in {paid,
  trial_terms_reviewed, institutional}; Claude also needs `access_arrangement` (a subscription is not API credit).
  A team diagnostic is trusted only when id, source and reference match the committed record for that id, no field
  hashes to a FLORES+ split record, and (live Gemini) both candidates come from verified diagnostics translation runs.
  Full live runs need between 50 and 100 locked labels (amended the same day, see below); the lock hash is stored in the
  run manifest and 06 compares humans with judges only if it still matches. BLOCKED.md items 3, 11, 13, 14.
- **Proposed (needs Raouf's approval):** prompt version v2 = PROTOCOL v1.2 amendment (direction-specific zh→tr and
  tr→zh rubrics, nonce-bounded untrusted-data blocks, closed error-code and conflict-type lists, no quoting). v1 text
  is unchanged and stays selectable; live v2 runs refuse until `prompt_v2_approval` is recorded. No live judge has run,
  so no result changes.
- **Jev (TypeSafe AI):** optional, disabled; no endpoint or model is recorded because no official contract reached
  the team. Spend is capped by a worst-case ledger at the $5 credit; results would be supplementary only
  (BLOCKED.md item 12).
- **Evidence:** `docs/judging.md`, tests `tests/test_judge_parsing_prompts.py`, `tests/test_judge_security_resume.py`,
  `tests/test_judge_statistics.py` (318 passed, 1 skipped on 2026-12-10).

### 2026-12-10 (evening) — Judge integration: label threshold, judge input, readiness (Mohamed)
- **Human-label threshold:** PR #10 first required exactly 100 locked labels. Raouf's rule is a minimum of 50 before a
  full judge run, target 100 (PR #6 `MIN_HUMAN_LABELS = 50`, `TEAM_TASKS.md` Phases 4–5, `BLOCKED.md` item 6, and his
  team update). The gate now checks 50 ≤ n ≤ 100 plus contract, unique ids, run membership and the lock; reports
  state minimum, target, completed, decided vs REVIEW, coverage per stratum and the limitations. No label is created.
- **Judge pair not chosen in code:** the frozen protocol lists five systems but does not name the pair the judges
  compare. `configs/judges.yaml` `judge_pair` stays empty until Raouf records it (`BLOCKED.md` item 15);
  `scripts/build_judge_pairs.py` refuses other systems.
- **Readiness:** `scripts/check_judge_readiness.py` lists every remaining prerequisite offline (no calls, no secrets,
  no restricted text); the live procedure is `docs/JUDGE_RUNBOOK.md`.

### 2026-12-12: Reporting scope at submission (team decisions)
- **Diagnostic suites:** results on the 50 primary and 10 reverse diagnostics are not reported in this submission, because their references still await a native-speaker review. The suites stay in the repository as a built, unscored resource. This amends the 2026-12-08 consequence that diagnostic results are reported per category.
- **Human evaluation:** Raşit Isaoglu labels all 100 pairs of the blind sheet; the 60 FLORES+ devtest pairs are the headline set and the 40 diagnostic pairs are not reported. Amended 2026-12-13: the labels are exported and locked, and the report gives the devtest verdicts and fluency means; the human-vs-LLM kappa stays pending until the live judge run (see that entry).
- **Judge council:** the live dry run happens only after the human labels are locked. No live verdicts are reported.
- **Beam width:** beam 4 stays the official setting, fixed before any run (PROTOCOL §4). The beam-8 runs are an exploratory sweep beyond the greedy vs beam-4 ablation; none of the five beam-8 vs beam-4 comparisons is significant (smallest p = 0.467). The sweep describes the effect of beam width and does not select a beam.
- **Confidence intervals:** paired bootstrap CIs are reported for sentence-level chrF++ only. The COMET bootstrap (`--with-comet`, PROTOCOL §5) was not run, because the per-segment COMET scores are not committed; METEOR, COMETKiwi and COMET-DA differences are point estimates.

### 2026-12-13: Second test set, speed, analysis templates and repository clean-up
- **NTREX-128 and Turkish→Chinese, exploratory:** PR #9 (`results/ntrex128/`) is reported as an exploratory second test set after its provisional diagnostic scores were removed, in line with the 2026-12-12 decision: five systems Chinese→Turkish at beam 4, an NLLB beam sweep, NLLB Turkish→Chinese and COMET without CIs. The reverse direction was not run on FLORES+ (the 2026-12-08 language-pair entry planned it); Turkish→Chinese is reported on NTREX-128 only, with NLLB only.
- **Speed (recorded deviation from PROTOCOL §4):** §4 asks for per-sentence wall-clock latency in the ablation, but the run manifests record batch-amortised time (batch size 8). The report gives these batch-amortised times from the `test_300` beam-4 manifests, says so, and leaves out the NLLB direct devtest time, which GPU memory pressure confounded (`docs/MEMBER3_TRANSLATION_RESULTS.md` §14).
- **MQM table and contrast cases:** `analysis/mqm_error_table.md`, `analysis/six_contrast_cases.md` and `docs/error_analysis.md` stay as the taxonomy and templates, labelled "Template only: not populated in this submission".
- **METEOR, COMETKiwi and COMET-DA on FLORES+:** the results file is not committed, so the report keeps these values with that caveat.
- **PR #7 (facts graph):** not merged into this submission. It also holds provisional diagnostic scores, which are not reported (2026-12-12).
- **Process files removed from the tree:** `docs/REVIEW-FIXES.md`, `BLOCKERS.md` and `docs/registration_payloads.md`. Git history keeps them (for example `git show c509223:docs/REVIEW-FIXES.md`), and `scripts/verify_submission.py` no longer requires them.

### 2026-12-13 — Human labels exported by exact-match reconstruction; judge κ pending
- **Decision (Raouf):** the unblinding key file that `build-key` wrote on Mohamed's machine (RTX 5070 Ti) could not be found on the integration laptop, its worktrees or the team Drive. On Raouf's instruction, after labelling had closed, the slot → item and A/B mapping was rebuilt deterministically by exact text match with a new subcommand, `scripts/human_blind_labels.py reconstruct`, instead of the key path (`export`, which stays the normal route). Each row's stripped `candidate_A_tr`/`candidate_B_tr` pair is matched, in both orientations, against the stripped hypothesis pairs of the NLLB `test_300` beam-4 direct and pivot prediction files, within the row's split (`flores_devtest_*` or `diag_*`). One diagnostic row has byte-identical candidates (direct output = pivot output), so its orientation cannot be known; it is recorded as undetermined. The annotator gave it `TIE` with equal fluency, so its system-level label is `TIE` whatever the orientation. Raouf approved this treatment; nothing was guessed. The reconstruction was run by the integration lead's agent (Claude) under Raouf; Mohamed remains the key holder of record and never annotated, and Raşit saw neither the key nor the mapping.
- **Evidence:** Raşit Isaoglu (`Rxd3`) completed all 100 rows blind (his copy had `item_id`, `diagnostic_category` and `intermediate_en` blank). The copy used is the team's muse.ai copy of the completed CSV (hive could not be reached from the integration laptop), SHA-256 `f9af178ea6db0c09a4fbfa5cdf219b4e93ad2ef85c462aa7056ce8055e723896`; `check` gives 100 slots, A 34, B 37, TIE 29, REVIEW 0. Its 7 never-edited columns equal the sheet as sent (SHA-256 `411b2f11226070bac01437993f509c50364b0607c7f9fd8f77981fa9c3851d78`) in 700 of 700 cells, and `hop2_en_to_tr_verdict` equals `overall_blind_verdict` in 100 of 100 rows. The prediction files are the ones whose SHA-256 equals `predictions_sha256` in `outputs/translations/nllb_direct/test_300/beam4/run-manifest.json` (`d04fba06…cabcada`) and `outputs/translations/nllb_pivot/test_300/beam4/run-manifest.json` (`7f671323…479b87`); the council's paired file `paired_test_300.jsonl` (SHA-256 `1655a002…8d60`) equals them on 300 of 300 items. Matching: 99 rows unique, 0 unmatched, 0 ambiguous, 1 identical-candidate row; devtest 30 A = DIRECT and 30 A = PIVOT (the balanced design), diagnostics 20 A = DIRECT, 19 A = PIVOT, 1 undetermined.
- **Consequence:** `evals/human_blind_labels.jsonl` (100 records, contract fields `id`, `annotator`, `scope`, `verdict_system`, `notes`), its lock `results/human_blind_labels.sha256` and the text-free `results/human_blind_reconstruction.json` (method, input hashes, match and orientation counts, summaries; no text, no item ids) are committed and added to `results/handoff_manifest.json`, which grows from 38 to 41 files. The 20 free-text notes are withheld (`notes` is empty in every record) because some quote candidate text. The scope string stays the contract value `hop2_en_to_tr_and_monolingual_tr`; this entry is its dated note: the separate hop-2 pass was not run, so the verdicts are monolingual Turkish judgements. The report gives the 60 devtest pairs only (NLLB pivot preferred 28, direct 18, tie 14; exact two-sided sign test on the 46 decisive pairs p = 0.18, not significant; fluency means pivot 3.17, direct 2.85) with the English-original caveat (2026-12-08). The diagnostic and all-100 by-system summaries in the record are data only and are not reported (2026-12-08, 2026-12-12).
- **Judge κ pending:** no live judge run exists (`outputs/judgments/` holds no verdicts). The protocol requires the labels to be locked before the judges run; with the lock in the repository, the live council run (API keys, run by Raouf) and `scripts/06_compute_kappa.py` follow after submission. No human-vs-LLM κ or agreement is reported.
