# CH2TR — Direct vs. English-Pivot Chinese-to-Turkish Machine Translation

Comparing **direct translation** (Simplified Chinese `zh → tr`) against **English-pivot translation** (`zh → en → tr`) on translation quality, meaning preservation, linguistic error types, and latency — English is never source or final target.

- **Submission & Fresh-Clone Verification:** [SUBMISSION.md](SUBMISSION.md)
- **Presentation (Monday 14 December 2026):** [presentation/SLIDE_OUTLINE.md](presentation/SLIDE_OUTLINE.md) | [presentation/SPEAKER_SCRIPT.md](presentation/SPEAKER_SCRIPT.md)
- **Frozen Experiment Protocol:** [experiments/PROTOCOL.md](experiments/PROTOCOL.md)
- **Registration Payloads (`zh → tr` primary / `ar → tr` fallback):** [docs/registration_payloads.md](docs/registration_payloads.md)
- **Lead / Integration Blockers:** [BLOCKERS.md](BLOCKERS.md)

## Story Skeleton — Why Direct vs. English Pivot Matters

1. **The Typological Hook:** Simplified Chinese and Turkish sit across a deep typological divide (isolating SVO vs. agglutinative SOV), yet they share pragmatic and grammatical distinctions that **English does not encode**: fine-grained kinship (`dayı` / `amca` vs. `舅舅` / `叔叔`), formal vs. informal second-person register (`您` ↔ `siz` vs. English `you`), hearsay/inferential evidentiality (`听说` ↔ Turkish `-miş` vs. English simple past), and honorific classifiers (`一位`).
2. **The Pivot-Loss Hypothesis:** Routing Chinese through an English pivot (`zh → en → tr`) risks silently erasing these distinctions in hop 1 before Turkish ever sees the sentence — which we trace directly by saving every pivot system's `intermediate_en`.
3. **Why Surface Metrics Can Lie:** Standard `13a` BLEU over-penalizes Turkish agglutinative morphology and fails outright on unspaced Chinese characters (measured with sacreBLEU `2.6.0`: identical Chinese scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**). We pair `chrF++` (`word_order=2`) and reference-free `COMETKiwi` with a PoLL-inspired judge council (NIM + Claude on every item, Gemini on team diagnostics only; stateless Rounds 1–3, A/B swap remapping) and a blinded human evaluation (`evals/README.md`): the annotator labels all 100 template pairs, and only the 60 FLORES+ devtest pairs will be reported.
4. **Headline Results (FLORES+ devtest final; remaining rows pending teammates):**
   - *Direct vs. Pivot on FLORES+ devtest (1,012):* the OPUS-MT English pivot leads on all five metrics (BLEU **14.04**, chrF++ **43.26**); pivoting helps NLLB and hurts M2M100. See [Results](#results-flores-devtest-1012-sentences-beam-4).
   - *Diagnostic suites (50 primary + 10 reverse):* results are not reported in this submission; the suites' references still await a native-speaker check.
   - *Judge Council & Human-vs-LLM Kappa:* `[TBD — Mohamed / Raouf]`
   - *MQM errors & 6 contrast cases:* `[TBD — Raşit]`

## Results (FLORES+ devtest, 1,012 sentences, beam 4)

| System | BLEU | chrF++ | METEOR | COMETKiwi | COMET-DA |
|---|---|---|---|---|---|
| OPUS pivot (zh→en→tr) | **14.04** | **43.26** | **0.3086** | **0.7800** | **0.8212** |
| NLLB pivot | 11.69 | 40.78 | 0.2756 | 0.7736 | 0.8149 |
| M2M100 direct | 10.95 | 40.04 | 0.2633 | 0.7765 | 0.8028 |
| NLLB direct | 10.36 | 38.83 | 0.2509 | 0.7633 | 0.7972 |
| M2M100 pivot | 10.22 | 38.97 | 0.2523 | 0.7499 | 0.7855 |

OPUS pivot leads on all five metrics; its chrF++ lead over every other system is significant (paired bootstrap on sentence-level chrF++, 3,000 resamples, p < 0.001 in all four comparisons; BLEU was not bootstrapped). Pivoting helped NLLB and hurt M2M100. Beam 8 gave no significant chrF++ gain over beam 4 (exploratory sweep on the 250 FLORES+ items of `test_300`: five same-system comparisons in a 105-pair bootstrap, smallest p = 0.467). METEOR, COMETKiwi and COMET-DA have no confidence intervals yet, so differences on them are point estimates. Prediction files are not committed (FLORES+ terms). The BLEU/chrF++ CSVs, bootstrap JSONs and the FLORES+ entries of the run manifests with hashes (`outputs/translations/*/runs_index.json`, which also hold the diagnostic runs) are on `main` since PR #11 was merged on 12 December 2026, hashed in `results/handoff_manifest.json`; METEOR, COMETKiwi and COMET-DA come from Abdullah Gamal's run, checked against Omar's BLEU/chrF++ on 2026-12-12. Full write-up: [results/final/report.md](results/final/report.md).

## Dataset & Leakage Controls

> **Critical `cmn_Hans` Trap:** In `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, **gated**), Simplified Chinese is **`cmn_Hans`**, **NOT** `zho_Hans`. Calling `load_dataset('openlanguagedata/flores_plus', 'zho_Hans')` **fails**. Keep the two code systems separate: FLORES+ dataset loads use `cmn_Hans` / `tur_Latn`, and NLLB model codes use `zho_Hans` / `tur_Latn`. (sacreBLEU's `flores200` tokenizer takes no language code and is not used: BLEU uses `13a` for Turkish targets and `zh` for Chinese targets.)

| Split / Suite | Source | Size | Role | Cleaning & Leakage Policy |
|---|---|---:|---|---|
| FLORES+ `dev` | `openlanguagedata/flores_plus` (`cmn_Hans`, `tur_Latn`, `eng_Latn`) | 997 | Validation only | Never train on FLORES+; raw text excluded from Git |
| FLORES+ `devtest` | `openlanguagedata/flores_plus` (`cmn_Hans`, `tur_Latn`, `eng_Latn`) | 1,012 | Frozen held-out test | Verified ID alignment; NFC SHA-256 + character 5-gram leakage audit done: `ZERO_OVERLAP_VERIFIED` (`data/leakage_audit.json`, audit v1.1) |
| `test_300.jsonl` | 250 stratified `devtest` + 50 primary diagnostics | 300 | Judge council & decoding sweep | Proportional across FLORES+ domain × devtest length terciles (`random.Random(20261214)`) |
| Primary diagnostics | `data/diagnostics/zh_tr_diagnostics.jsonl` | 50 | 10 categories × 5 | 10 fixed seeds + 40 agent-drafted marked `unchecked` pending spot check |
| Reverse diagnostics | `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | 10 | `tr → zh` stress test | Gender × 4, kinship reverse × 3, politeness reverse × 3 (unchecked) |

See [docs/dataset.md](docs/dataset.md) for NTREX-128 verified filenames (`data/splits/ntrex_filenames.json`) and OPUS inventory (`data/splits/opus_zh_tr.json`).

## Automatic Metrics & Why We Use Them

| Metric | Setting | Why We Use It & Caveats |
|---|---|---|
| **sacreBLEU** (`2.6.0`) | `13a` (`tr` target); **`--tokenize zh` mandatory** (`zh` target) | Standard lexical baseline. **Measured trap (sacreBLEU 2.6.0):** identical Chinese scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**. Scoring runs use Python 3.12 only (`04_eval_metrics.py` refuses others; CPython 3.12 changed float `sum()` via Neumaier summation); CI also runs 3.11 for unit tests. |
| **chrF++** | `word_order=2` | Gives partial credit for Turkish agglutinative suffixes where word-level BLEU over-penalizes valid inflections. |
| **COMETKiwi** | `Unbabel/wmt22-cometkiwi-da` (CC-BY-NC-SA, **gated**) | **Primary neural metric** (reference-free quality estimation). **Caveat (unverified):** its card does not list training pairs, so `zh → tr` is treated as likely out-of-distribution. |
| **COMET-da** | `Unbabel/wmt22-comet-da` (Apache-2.0) | Secondary reference-based neural metric. **Caveat (unverified):** its card does not list training pairs (only that it builds on XLM-R), so `zh → tr` is reported as likely pair-OOD. |
| **METEOR** | `nltk` | Supplementary **exact-match-only** diagnostic: NLTK's stemmer and WordNet are English-only, so no stemming or synonyms (Chinese targets use character tokens). Not a quality metric. |
| **Paired Bootstrap** | `--paired-bs-n 3000`, 95% CI | Paired bootstrap over segment scores (chrF++; COMET-da and COMETKiwi with `--with-comet`), every system on the same devtest items: Direct vs. Pivot and greedy vs. beam=4. |

See [docs/evaluation.md](docs/evaluation.md) and [configs/evaluation/metrics.json](configs/evaluation/metrics.json).

## Systems & Verified Baselines

The translation and metric model IDs below were checked against the Hugging Face Hub on 2026-12-08; judge IDs are provider API IDs (see the judge row and `configs/judges.yaml`). If a live check contradicts one, stop and report it. No direct OPUS-MT model exists for `zh ↔ tr`.

| System | Exact Model ID(s) | Pipeline | Published Reference / License |
|---|---|---|---|
| `nllb_direct` | `facebook/nllb-200-distilled-600M` | Direct (`zho_Hans → tur_Latn`) | 200 langs, max 512 tokens; CC-BY-NC-4.0 |
| `nllb_pivot` | `facebook/nllb-200-distilled-600M` | Pivot (`zho_Hans → eng_Latn → tur_Latn`) | Same weights as direct; intermediate English saved |
| `m2m100_direct` | `facebook/m2m100_418M` | Direct (`zh → tr`) | MIT license |
| `m2m100_pivot` | `facebook/m2m100_418M` | Pivot (`zh → en → tr`) | Same weights as direct; intermediate English saved |
| `opus_pivot` | `Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr` | Pivot (`zh → en → tr`) | Model cards: `zh-en` BLEU **36.1** / chrF2 **0.548** (Tatoeba-test.zho.eng); `tc-big-en-tr` BLEU **42.3** (Tatoeba; 31.4 Flores-101) / chrF2 **0.68726** |
| `opus_pivot_reverse` | `Helsinki-NLP/opus-mt-tc-big-tr-en` → `Helsinki-NLP/opus-mt-en-zh` | Reverse pivot (`tr → en → zh`) | Model cards: `tc-big-tr-en` BLEU **37.6** (Flores-101 devtest); `en-zh` BLEU **31.4** / chrF2 **0.268** (Tatoeba-test.eng.zho) |
| Judge Council (PoLL, arXiv:2404.18796) | NVIDIA NIM (slug chosen live from `/v1/models`, see `configs/judges.yaml`) + `claude-haiku-5-5` on every item; `gemini-3.5-flash-lite` (free tier) on the team's diagnostics only, never FLORES+ (judge IDs checked against provider endpoints, not the HF Hub) | Stateless Rounds 1–3; temp 0 for NIM only, Claude/Gemini at default sampling (consistency = R1↔R2 swap); strict JSON | FLORES+ devtest: NIM and Claude must agree; diagnostics: 2-of-3 majority. REVIEW on any split, 2+ REVIEW, or R1↔R2 flip |

Model-card scores come from each card's own test set (Tatoeba or Flores-101) and give chrF on a 0–1 scale (sacreBLEU prints 0–100). They are not comparable with each other or with our FLORES+ `zh → tr` results and never enter a results table. `opus-mt-zh-en` has no FLORES score on its card.

## Reproduce (TURAS Standard)

### Hardware Note
`facebook/nllb-200-distilled-600M` is slow on laptop CPUs. Phase 3 translation ran on Omar Alzyod's **RTX 3060** (12 GB, FP32, batch size 8; see [docs/MEMBER3_TRANSLATION_RESULTS.md](docs/MEMBER3_TRANSLATION_RESULTS.md)); METEOR, COMETKiwi and COMET-DA scoring was Abdullah Gamal's run. For an RTX 5070 Ti (`sm_120`), `requirements/gpu.txt` pins `torch==2.14.1+cu130`. Fallback: a free **Google Colab or Kaggle T4 GPU (15.6–16 GB VRAM)** with its preinstalled CUDA torch plus `requirements.txt`. All scripts accept `--device` and `--batch-size`; `--device cuda` stops with an error instead of falling back to CPU.

### Quick Verification (Fresh Clone)

```powershell
# 1. Clean Python 3.12 virtual environment + lean dev dependencies + editable package
py -3.12 -m venv .venv
# Linux/macOS: python3.12 -m venv .venv, then .venv/bin/python wherever .venv\Scripts\python appears
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python -m pip install --no-deps -e .

# 2. Standalone stdlib-only verifier
.venv\Scripts\python scripts\verify_submission.py

# 3. Offline unit test suite (tests needing absent optional packages skip cleanly)
.venv\Scripts\python -m pytest -q

# 4. Environment / GPU / Hugging Face status check
.venv\Scripts\python scripts\check_env.py
```

### Full GPU Setup & First Three Commands

```powershell
# 1. Clean Python 3.12 env + pinned CUDA torch and full pins (transformers below v5; see requirements/gpu.txt)
py -3.12 -m venv .venv
# Linux/macOS: python3.12 -m venv .venv, then .venv/bin/python wherever .venv\Scripts\python appears
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements\gpu.txt   # pinned CUDA torch (5070 Ti) + full pins
.venv\Scripts\python -m pip install --no-deps -e .
.venv\Scripts\python scripts\check_env.py --device cuda   # exits non-zero unless torch can run on this GPU

# 2. Hugging Face login, by the data owner on their own account (never an agent, never Raouf), AFTER accepting
#    that repo's gated terms: Almutesim (Sam-Ali23) for openlanguagedata/flores_plus, Abdullah (abdu3061) for
#    Unbabel/wmt22-cometkiwi-da (BLOCKED.md item 4)
.venv\Scripts\hf auth login

# 3. Verify OPUS corpora + FLORES+ alignment.
#    FLORES+ Simplified Chinese is cmn_Hans, NOT zho_Hans — zho_Hans FAILS here.
.venv\Scripts\python -c "import urllib.request, json; from datasets import load_dataset; print('OPUS zh-tr corpora:', len(json.loads(urllib.request.urlopen('https://opus.nlpl.eu/opusapi/?source=zh&target=tr').read())['corpora'])); zh=load_dataset('openlanguagedata/flores_plus','cmn_Hans',split='devtest'); tr=load_dataset('openlanguagedata/flores_plus','tur_Latn',split='devtest'); print('FLORES+ devtest aligned:', len(zh), len(tr), zh[0]['id']==tr[0]['id'])"
```

See [docs/reproducibility.md](docs/reproducibility.md) for exact pinned versions and full pipeline commands.

## Repository Map

| Path | Contents |
|---|---|
| `configs/` | Verified model IDs (`models.yaml`), judge council prompts & rules (`judges.yaml`), dataset & frozen evaluation configs |
| `src/ch2tr/` | Core Python package (`data`, `translation`, `evaluation`, `judging`, `schemas`, `utils`) |
| `scripts/` | Thin CLI wrappers (`01`–`07`, `check_env.py`) + standalone stdlib-only `verify_submission.py` |
| `data/` | Diagnostic JSONLs (`diagnostics/`), frozen split metadata (`splits/`), `leakage_audit.json` (raw FLORES+ gitignored) |
| `outputs/` | Run manifests (`translations/`, `judgments/`); bulk JSONL dumps gitignored |
| `results/` | `final/report.md`; `handoff_manifest.json` (SHA-256 of the 38 committed result files). Not generated: `metrics_summary.csv`, `kappa_report.json`. Metric CSVs and bootstrap JSONs are in `outputs/translations/` |
| `analysis/` | `mqm_error_table.md`, `six_contrast_cases.md` |
| `evals/` | Blind-annotation protocol (`README.md`) and blank 100-row template (`human_blind_template.csv`); `human_blind_labels.jsonl` not yet exported |
| `figures/` | Publication plots citing source data files in captions |
| `docs/` | Dataset card, evaluation guide, error analysis, reproducibility, decision log, JSONL contracts |
| `experiments/` | Frozen `PROTOCOL.md` |
| `tests/` | Focused offline unit tests mirroring `src/ch2tr/` |
| `presentation/` | 12-slide outline and speaker script |
| `contributions/` | Per-member contribution records |
| `licenses/` | Verbatim MIT, Apache-2.0, CC-BY-4.0, CC-BY-SA-4.0, CC-BY-NC-4.0, and CC-BY-NC-SA-4.0 license texts |

## Honest Limitations

- **No Chinese speaker on the team:** Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, performs hop-2 (`en → tr`) and monolingual Turkish blind validation (`evals/human_blind_labels.jsonl`); he is a team member, not an independent external annotator. Back-translation is used for triage **only**, never as a score. An outside native-speaker spot check (20–30 items) is recruited separately to validate drafted diagnostics and contested items.
- **COMET pair-OOD (unverified):** neither `Unbabel/wmt22-comet-da` nor `Unbabel/wmt22-cometkiwi-da` lists its training pairs on its card; `zh → tr` is treated as likely out-of-distribution for both, and COMET-da is labelled pair-OOD.
- **METEOR is exact-match only:** NLTK's stemmer and WordNet are English-only, so CH2TR runs METEOR without stemming or synonyms, as a lexical diagnostic; on Chinese targets it matches characters.
- **Agent-drafted diagnostics unchecked until spot check:** The 40 non-seed records in `data/diagnostics/zh_tr_diagnostics.jsonl` and the 10 reverse items are explicitly labeled `"drafted-by-agent-pattern, unchecked"` until verified by the Linguistics lead and external native-speaker spot checker.
- **English-original test data favours the pivot:** FLORES+ is translated primarily from English and NTREX-128's source is English, so the Chinese source and the Turkish reference share an English original. Headline results use devtest items only; the 50 Chinese-original diagnostics are a separate stratum, never pooled, and their results are not reported in this submission (the outside native check is not done).
- **JAG abstention judge unverified:** No LLM-as-a-Judge abstention model named "JAG" was found on Hugging Face, arXiv, or GitHub (`xyzzzh/Jag` is a visual-grounding model); JAG is excluded from the critical path pending clarification from the instructor.
- **Headline council has two judges:** FLORES+ text never goes to Gemini (Raouf's decision, 2026-12-08), so devtest verdicts come from NIM and Claude only and any disagreement becomes `REVIEW`. Expect a higher headline REVIEW rate than a 3-judge majority would give. Gemini judges the diagnostics stratum only, whose results are not reported in this submission, so no Gemini κ is reported.

## Team & Contributions

| Role | Member | GitHub | Owned Paths |
|---|---|---|---|
| Lead, Integration & QA | Raouf (Abdalraouf Alkabir) | `afel6` | Root docs, `scripts/verify_submission.py`, `scripts/check_env.py`, `.github/`, `configs/`, `evals/README.md` and `evals/human_blind_template.csv` (blind-annotation protocol and template); judge keys, NIM slug and data-use decision, and the start of the paid judge run (`BLOCKED.md` items 2, 3, 5, 6) |
| Data Engineer | Almutesim Alakili | `Sam-Ali23` | `src/ch2tr/data/`, `scripts/01_prepare_flores.py`, `data/splits/`, `data/leakage_audit.json`, `docs/dataset.md` |
| Translation Pipelines Engineer | Omar Alzyod | `Devinci101` | `src/ch2tr/translation/`, `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`, `configs/decoding/` |
| Metrics Engineer | Abdullah Gamal | `abdu3061` | `src/ch2tr/evaluation/`, `scripts/04_eval_metrics.py`, `scripts/07_make_plots.py`, `configs/evaluation/`, `figures/` |
| Judge Engineer | Mohamed Kamaleldin Eliwa | `mokamaleldin` | `src/ch2tr/judging/`, `src/ch2tr/schemas/`, `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`, `configs/judges.yaml` |
| Linguistics & Presentation Lead | Raşit Isaoglu | `Rxd3` | `data/diagnostics/`, `analysis/`, `docs/error_analysis.md`, `presentation/`, `evals/human_blind_labels.jsonl` (blind annotator since 2026-12-12) |
