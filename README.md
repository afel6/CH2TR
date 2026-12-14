# CH2TR: Direct vs. English-Pivot Chinese-to-Turkish Machine Translation

CH2TR compares **direct translation** (Simplified Chinese `zh → tr`) with **English-pivot translation** (`zh → en → tr`) using pretrained models. English is never the source or the final target. The final report is [results/final/report.md](results/final/report.md). This README also covers [how to reproduce](#how-to-reproduce) the results, the [repository structure](#repository-structure), [data and licences](#data-and-licence) and the [limitations](#honest-limitations).

## Team & Contributions

| Member | Student ID | GitHub | Role | Record |
|---|---|---|---|---|
| Abdalraouf Alkabir (Raouf) | 2309015482 | `afel6` | Lead, integration and QA | [record](contributions/Abdalraouf_Alkabir_2309015482_afel6.md) |
| Almutesim Alakili | 220911336 | `Sam-Ali23` | Data engineer | [record](contributions/Almutesim_Alakili_220911336_Sam-Ali23.md) |
| Omar Alzyod | 2409015412 | `Devinci101` | Translation pipelines engineer | [record](contributions/Omar_Alzyod_2409015412_Devinci101.md) |
| Abdullah Gamal | 2309015819 | `abdu3061` | Metrics engineer | [record](contributions/Abdullah_Gamal_2309015819_abdu3061.md) |
| Mohamed Kamaleldin Eliwa | 2309015740 | `mokamaleldin` | Judge engineer | [record](contributions/Mohamed_Kamaleldin_Eliwa_2309015740_mokamaleldin.md) |
| Raşit Isaoglu | 2309015397 | `Rxd3` | Linguistics and presentation lead; blind annotator | [record](contributions/Rasit_Isaoglu_2309015397_Rxd3.md) |

Each record lists what that member delivered, with the pull requests, commits and files behind it. The team index is in [contributions/README.md](contributions/README.md), with the [commit counts per member](contributions/README.md#commit-counts); the paths assigned to each role are under [Assigned Paths](#assigned-paths).

## Project Summary

### Research Questions

1. **Does an English pivot help or hurt Simplified Chinese→Turkish translation, and does the answer depend on the model family?** It depends on the family: on FLORES+ devtest the pivot helps NLLB-200 600M (sentence-level chrF++ +1.87, 95% CI +1.32 to +2.42) and hurts M2M100 418M (−1.04, 95% CI −1.48 to −0.59). The highest-scoring system is the OPUS-MT English pivot (chrF++ 43.26), but OPUS-MT was run only as a pivot, so its lead belongs to the model as much as to the route and says nothing by itself about pivoting.
2. **Do the findings hold across metrics, decoding settings and a second test set?** Yes for the direction of the pivot effect: BLEU and chrF++ agree on it in both families (so do the supplementary METEOR, COMETKiwi and COMET-DA point estimates), and both effects keep their direction on NTREX-128. Beam 4 scored above greedy decoding for every system on BLEU and chrF++, but the chrF++ gain is significant for only 3 of 5 systems. Below OPUS-MT, the ranking depends on the metric.
3. **What does the pivot cost in decoding time?** About twice the time per sentence in both families (descriptive, one GPU); the OPUS-MT pivot is also the fastest system.

### Method

Five pretrained systems, none fine-tuned: NLLB-200 distilled 600M and M2M100 418M, each run direct and through English with the same weights, and a two-hop OPUS-MT pivot (no bilingual OPUS-MT `zh → tr` model exists; a multilingual OPUS-MT model that covers the pair, a possible same-family direct baseline, was not run: `docs/decisions.md`, 2026-12-08). They translate FLORES+ devtest (1,012 sentences) at beam 4 under a frozen protocol, with NTREX-128 (1,997 sentences) as an exploratory second test set. The results rest on BLEU and chrF++, computed by `scripts/04_eval_metrics.py` (chrF++ with paired-bootstrap 95% confidence intervals); METEOR, COMETKiwi and COMET-DA are supplementary point estimates from a scoring run outside the pipeline. One team member labelled 60 blind FLORES+ devtest pairs (NLLB direct vs. pivot), and one LLM judge was compared with those labels using Cohen's κ.

## Headline Results (FLORES+ devtest, 1,012 sentences, beam 4)

**Baselines and comparisons (pre-registered in `experiments/PROTOCOL.md` §2 and §4).** For each multilingual model, the direct system is the baseline its English pivot is compared against, with the same weights: `facebook/nllb-200-distilled-600M` direct (`zho_Hans → tur_Latn`) vs. pivot (`zho_Hans → eng_Latn → tur_Latn`), and `facebook/m2m100_418M` direct (`zh → tr`) vs. pivot (`zh → en → tr`). The OPUS-MT pivot (`Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr`) has no direct counterpart in this study, so it is compared with the other four systems; those comparisons mix model and route. For decoding, greedy search (`num_beams=1`) is the baseline for the official beam 4 (`num_beams=4`), compared on the 250 FLORES+ items of `test_300`. No system is fine-tuned.

| System | BLEU | chrF++ | METEOR (suppl.) | COMETKiwi (suppl.) | COMET-DA (suppl.) |
|---|---|---|---|---|---|
| OPUS pivot (zh→en→tr) | **14.04** | **43.26** | **0.3086** | **0.7800** | **0.8212** |
| NLLB pivot | 11.69 | 40.78 | 0.2756 | 0.7736 | 0.8149 |
| M2M100 direct | 10.95 | 40.04 | 0.2633 | 0.7765 | 0.8028 |
| NLLB direct | 10.36 | 38.83 | 0.2509 | 0.7633 | 0.7972 |
| M2M100 pivot | 10.22 | 38.97 | 0.2523 | 0.7499 | 0.7855 |

BLEU and chrF++: [`outputs/translations/metrics_m3_devtest_1012.csv`](outputs/translations/metrics_m3_devtest_1012.csv), computed by `scripts/04_eval_metrics.py` and hash-locked in `results/handoff_manifest.json`; every conclusion below rests on these two metrics. METEOR, COMETKiwi and COMET-DA are **supplementary**: [`results/comet_meteor/flores_all_systems_comet_meteor.csv`](results/comet_meteor/flores_all_systems_comet_meteor.csv) (Abdullah Gamal's run, PR #18) was scored outside the repository's run pipeline, with no committed run manifest or command log, so these values cannot be reproduced from this repository; they are not hash-locked and have no confidence intervals ([results/comet_meteor/README.md](results/comet_meteor/README.md)). The protocol named COMETKiwi the primary neural metric (§5); for these reasons it is reported here as supplementary. The file's BLEU, chrF++ and n equal the committed CSVs on all 15 rows.

- **Pivot effect (paired bootstrap on sentence-level chrF++, 3,000 resamples, 95% CI):** NLLB pivot − direct +1.87 [+1.32, +2.42]; M2M100 pivot − direct −1.04 [−1.48, −0.59]. The OPUS pivot's chrF++ lead over each of the other four systems has p < 0.001. The p-values are uncorrected; the conclusions hold under Holm correction. Source: [`outputs/translations/bootstrap_m3_devtest_1012.json`](outputs/translations/bootstrap_m3_devtest_1012.json). The Holm-adjusted values were computed in Omar Alzyod's handoff (`docs/MEMBER3_TRANSLATION_RESULTS.md` §12); no committed script computes them, and his local run drivers (PowerShell) are not in this repository. The raw `p_value` of each comparison is in the committed bootstrap JSON, written by `scripts/04_eval_metrics.py`, so every adjusted value can be recomputed by hand from it.
- **Decoding settings (the 250 FLORES+ items of `test_300`):** beam 4 beat greedy for every system on BLEU and chrF++, with a significant chrF++ gain (p < 0.05, uncorrected) for 3 of 5 systems; beam 8 gave no significant chrF++ gain over beam 4 (exploratory, smallest p = 0.467). Sources: `outputs/translations/metrics_m3_test_300_ablation.csv`, `outputs/translations/metrics_m3_test_300_cross_beam_exploratory.csv`.
- **Second test set, NTREX-128 (1,997 sentences, exploratory):** both pivot effects keep their direction (sentence-level chrF++: NLLB pivot − direct +1.50 [+1.11, +1.92], M2M100 pivot − direct −1.11 [−1.40, −0.82]), and the OPUS pivot again leads on BLEU (10.48) and chrF++ (38.88). NLLB is also scored Turkish→Chinese. Source: [`results/ntrex128/`](results/ntrex128/README.md).
- **Speed (descriptive):** batch-amortised seconds per sentence on `test_300` at beam 4, one RTX 3060: OPUS pivot 0.132; NLLB direct 0.199, pivot 0.461; M2M100 direct 0.223, pivot 0.419 (`latency_summary` in `outputs/translations/<system>/test_300/beam4/run-manifest.json`).
- **Blind human evaluation (NLLB direct vs. pivot, 60 FLORES+ devtest pairs, one annotator):** pivot preferred 28, direct 18, tie 14; exact sign test on the 46 decisive pairs p = 0.18, not significant, so directional only. Mean Turkish fluency (1–5): pivot 3.17, direct 2.85, descriptive only. Source: `results/human_blind_reconstruction.json` (`devtest_60`); labels: `evals/human_blind_labels.jsonl` (hash-locked).
- **LLM judge (one judge, three rounds; secondary statistic):** `moonshotai/kimi-k3.1-pro` on the NVIDIA NIM free tier, temperature 0, batched prompt `v1-batch-terse` (5 items per call), run `run_20261213T192551Z`, 300 of 300 records (100 human-labelled items × 3 rounds). On the 60 FLORES+ devtest pairs, human label vs. the judge's final label: Cohen's κ = 0.2749 (95% CI 0.1033 to 0.4465; observed agreement 0.4667); round 3 (reference-aware) 0.328. Swapping A and B changed 21 of 60 verdicts, 14 of them DIRECT↔PIVOT flips (swap κ 0.3633). The pre-registered council Fleiss' κ is undefined with one judge (`null`). Source: [`results/kappa_report.json`](results/kappa_report.json). Agreement with the one Turkish-only annotator is weak and position-sensitive, so no system comparison rests on the judge ([how to read this κ](#judge-human-agreement-cohens-kappa); run log: [final report](results/final/report.md#human-evaluation-llm-judges-and-error-analysis)).
- **Exploratory judges (chosen post hoc):** a blinded Claude judge on round 1: human vs. Claude κ 0.425 (95% CI 0.2405 to 0.6095) ([`results/third_judge_exploratory.md`](results/third_judge_exploratory.md)). NVIDIA NIM `minimaxai/minimax-m3.1-flash`, three rounds: less position-biased (swap κ 0.6501; 13 of 60 verdicts changed, 5 DIRECT↔PIVOT flips) but no closer to the human (final-label κ 0.2199). Late addendum, after the deadline (14 December, 10:43 TST; not in the submission tag): TypeSafe AI Jev `jev-1.14.0`, frozen prompt `v1` one item per call: final-label κ 0.2031 (95% CI 0.0268 to 0.3795; observed agreement 0.4333), swap κ 0.6141 (14 changed, 10 flips) ([`results/exploratory_judges/`](results/exploratory_judges/README.md)). The kimi κ stays the reported one.
- **REVIEW-excluded sensitivity (post-deadline addendum):** the final label is REVIEW whenever rounds 1 and 2 disagree, and REVIEW always counts as a disagreement with the human. Dropping the items a judge sent to REVIEW gives κ 0.4749 for kimi (n = 39), 0.299 for minimax (n = 47) and 0.3105 for Jev (n = 45), all still below 0.60. `python scripts/recompute_kappa.py` rebuilds the three complete κ reports above (kimi, minimax, Jev) and these values, from the committed text-free exports (`results/exploratory_judges/kappa_recompute.json`).
- **Not scored:** the team's diagnostic suites (50 Chinese-original items and 10 reverse items), because their references have not had a native-speaker check. A provisional, AI-assisted MQM review of 280 diagnostic outputs is in `analysis/`.

## Final Report

[results/final/report.md](results/final/report.md) has the full write-up: all ten pairwise comparisons, the decoding ablation, NTREX-128, speed, the human evaluation, the judge statistics, the deviations from the frozen protocol and the references. Its introduction, related work, discussion, conclusion and ethics sections were added after the deadline from the evidence already in it; the graded version is the one at tag `submission-2026-12-14`. Figures and their data files are listed in [figures/README.md](figures/README.md).

## Submission Information

- **Deadline:** Monday 14 December 2026, 09:00 Istanbul time (UTC+3).
- **Final submission:** `main` at its last merge before the deadline: `df7f1c6`, tag `submission-2026-12-14`. Later merges post-date the deadline and are not part of it: the Jev judge addendum (PR #41, merged 14 December, 11:07 TST) and the post-deadline corrections and recompute scripts (PR #42; `docs/decisions.md`, 2026-12-14 entries marked after the deadline). They change no headline number.
- **Tag `submission-2026-12-13`:** points to `215b672` (merge of PR #13, 13 December 2026, 09:59 Istanbul time), an earlier snapshot of `main`. It is kept unchanged and is not the final submission.
- **Grader guide:** [SUBMISSION.md](SUBMISSION.md) lists every deliverable with its path and status, and the fresh-clone checks.
- Commit dates and run ids (UTC, for example `run_20261213T192551Z`) are as recorded.

## How to Reproduce

### Environment

- **Python 3.11 or 3.12.** `numpy==1.26.4`, which `unbabel-comet==2.2.7` requires, has no wheels for Python 3.13 or later. Scores were computed on Python 3.12 only: `04_eval_metrics.py` refuses other versions, because CPython 3.12 changed float `sum()` (Neumaier summation).
- **Pinned packages:** `requirements/dev.txt` (lean CPU test environment), `requirements/gpu.txt` (pinned CUDA torch and full pins), `requirements.txt` (full pinned environment). [docs/reproducibility.md](docs/reproducibility.md) lists the exact versions.
- **CI:** `.github/workflows/packaging.yml` runs the verifier and the offline tests on Ubuntu and Windows with Python 3.11 and 3.12; `.github/workflows/adaptation.yml` runs a CPU smoke test.
- Verifying the submission needs no GPU, API key or gated dataset access. `scripts/verify_submission.py` uses the standard library only.

### Verify a Fresh Clone

Linux / macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/verify_submission.py --stage final   # standalone stdlib-only verifier
.venv/bin/python -m pytest                                    # offline unit tests
.venv/bin/python scripts/check_env.py                         # environment / GPU / Hugging Face status
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements/dev.txt
.venv\Scripts\python -m pip install --no-deps -e .
.venv\Scripts\python scripts/verify_submission.py --stage final
.venv\Scripts\python -m pytest
.venv\Scripts\python scripts/check_env.py
```

### Expected Output

- The verifier checks the protocol, counts, splits, leakage certificate and the SHA-256 of the 43 hash-locked files in `results/handoff_manifest.json`, plus, on `main` after the deadline, the post-deadline files in `results/addendum_manifest.json`. On `main` it ends with `CH2TR verify_submission OK (verified 43 handoff file(s); verified 10 post-deadline addendum file(s))` (at the tag: `(verified 43 handoff file(s))`) and exits 0.
- `pytest` with the lean install above (`requirements/dev.txt`, no torch or transformers), as CI runs it on Ubuntu and Windows: `919 passed, 6 skipped` on Python 3.12 and `907 passed, 18 skipped` on Python 3.11 (the extra skips need the scoring Python, 3.12). With the full environment (`requirements.txt`), `925 passed` on Python 3.12. At tag `submission-2026-12-14` the full environment gave `825 passed`. Tests that need a GPU, API keys or packages that are not installed skip instead of failing.
- `check_env.py` prints the Python, package, CUDA/GPU and gated Hugging Face access status.
- Recompute checks, CPU only, from committed files (post-deadline addendum): `python scripts/recompute_kappa.py` rebuilds the kimi, minimax and Jev κ reports from the text-free exports in `results/judgments_safe/` (not the per-round or inter-judge κ, which the script does not compute, nor the blinded Claude judge, whose run has no committed per-item export); `python scripts/recompute_ntrex_metrics.py` re-scores the committed NTREX-128 predictions of M2M100 and OPUS-MT and checks BLEU, chrF++ and the paired bootstrap against `results/ntrex128/metrics/`; `python -m ch2tr.translation.diagnostics_tools verify-runs --skip-missing-predictions` checks the run manifests (the FLORES+ prediction files are git-ignored, so without the flag a fresh clone fails on them). Each prints its values and exits 0 when everything matches.

### Hardware and Runtime

- **Verification and tests:** CPU only, no network access needed.
- **Translation:** the FLORES+ and `test_300` translations ran on Omar Alzyod's RTX 3060 (12 GB, FP32, batch size 8; [docs/MEMBER3_TRANSLATION_RESULTS.md](docs/MEMBER3_TRANSLATION_RESULTS.md)). The five FLORES+ devtest beam-4 runs took about 39 minutes in total (`latency_summary.total_sec` in each `outputs/translations/<system>/devtest_1012/beam4/run-manifest.json`: M2M100 direct 241 s, M2M100 pivot 431 s, NLLB direct 1,110 s, NLLB pivot 417 s, OPUS pivot 135 s). The NLLB direct time is inflated by GPU memory pressure, so the speed comparison uses `test_300` ([final report](results/final/report.md#speed-descriptive)). The NTREX-128 runs ran on an RTX 5070 Ti Laptop GPU; METEOR, COMETKiwi and COMET-DA were scored in Abdullah Gamal's run (`results/comet_meteor/`, PR #18).
- **Other GPUs:** for an RTX 5070 Ti (`sm_120`), `requirements/gpu.txt` pins `torch==2.14.1+cu130`. A free Google Colab or Kaggle T4 GPU (15.6–16 GB VRAM) with its preinstalled CUDA torch plus `requirements.txt` also works. `facebook/nllb-200-distilled-600M` is slow on laptop CPUs. `02_run_nllb.py` and `03_run_opus_pivot.py` accept `--device` and `--batch-size` (`check_env.py` takes `--device`, `04_eval_metrics.py` takes `--gpus`); `--device cuda` stops with an error instead of falling back to CPU.

### Full GPU Pipeline

These steps need a CUDA GPU and your own gated Hugging Face access; they are not needed to verify the submission. The commands are for Linux with a CUDA GPU (the pinned CUDA torch in `requirements/gpu.txt` has no macOS build); on Windows use `py -3.12` and `.venv\Scripts\python` (or `.venv\Scripts\hf`) instead.

```bash
# 1. Clean Python 3.12 env + pinned CUDA torch and full pins (transformers below v5; see requirements/gpu.txt)
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements/gpu.txt   # pinned CUDA torch + full pins
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/check_env.py --device cuda      # exits non-zero unless torch can run on this GPU

# 2. Hugging Face login on your own account, AFTER accepting the gated terms of
#    openlanguagedata/flores_plus and Unbabel/wmt22-cometkiwi-da
.venv/bin/hf auth login

# 3. Verify OPUS corpora + FLORES+ alignment.
#    FLORES+ Simplified Chinese is cmn_Hans, NOT zho_Hans: zho_Hans FAILS here.
.venv/bin/python -c "import urllib.request, json; from datasets import load_dataset; print('OPUS zh-tr corpora:', len(json.loads(urllib.request.urlopen('https://opus.nlpl.eu/opusapi?source=zh&target=tr').read())['corpora'])); zh=load_dataset('openlanguagedata/flores_plus','cmn_Hans',split='devtest'); tr=load_dataset('openlanguagedata/flores_plus','tur_Latn',split='devtest'); print('FLORES+ devtest aligned:', len(zh), len(tr), zh[0]['id']==tr[0]['id'])"
```

Never write new runs into `outputs/translations/`: it holds the hashed handoff files, and `scripts/02_run_nllb.py` and `scripts/03_run_opus_pivot.py` write there by default. Pass `--output-dir .cache/<name> --no-legacy-aliases`, or restore the folder with `git checkout -- outputs/translations` afterwards. [docs/reproducibility.md](docs/reproducibility.md) gives the full pipeline (scripts 01 to 07 and the figure module), the exact pinned versions and the files each step writes. The frozen protocol that fixes the test sets, decoding, metrics and judge rules is [experiments/PROTOCOL.md](experiments/PROTOCOL.md); later changes are dated entries in [docs/decisions.md](docs/decisions.md).

### Models and Pinned Revisions

Every translation run loads the model and tokenizer at a pinned Hugging Face revision, recorded in [`outputs/translations/model_revisions.json`](outputs/translations/model_revisions.json) and in each run manifest.

| Use | Model ID | Pinned revision |
|---|---|---|
| NLLB direct and pivot | `facebook/nllb-200-distilled-600M` | `f8d333a098d19b4fd9a8b18f94170487ad3f821d` |
| M2M100 direct and pivot | `facebook/m2m100_418M` | `55c2e61bbf05dfb8d7abccdc3fae6fc8512fd636` |
| OPUS pivot, hop 1 (`zh → en`) | `Helsinki-NLP/opus-mt-zh-en` | `cf109095479db38d6df799875e34039d4938aaa6` |
| OPUS pivot, hop 2 (`en → tr`) | `Helsinki-NLP/opus-mt-tc-big-en-tr` | `e539fc16a8a1a0ea5950eb339b595bfcce990e90` |
| Reverse OPUS pivot, hop 1 (`tr → en`) | `Helsinki-NLP/opus-mt-tc-big-tr-en` | `2261c8fc7b1af59caee87f8ff0ecf3fbccfe8391` |
| Reverse OPUS pivot, hop 2 (`en → zh`) | `Helsinki-NLP/opus-mt-en-zh` | `408d9bc410a388e1d9aef112a2daba955b945255` |
| COMET-DA, COMETKiwi | `Unbabel/wmt22-comet-da`, `Unbabel/wmt22-cometkiwi-da` | not pinned (`configs/evaluation/metrics.json` names the IDs only) |
| LLM judge | `moonshotai/kimi-k3.1-pro` (NVIDIA NIM API ID) | provider model, no revision; temperature 0 (`configs/judges.yaml`) |

### Seeds and Randomness

Decoding is beam search with `do_sample=False` (`configs/decoding/presets.json`), so it uses no sampling seed; exact reproduction also needs the same weights, inputs, batch composition (batch 8) and GPU kernels, which no seed controls. Seeds: `test_300` stratification `random.Random(20261214)` (`src/ch2tr/data/flores.py`); paired bootstrap seed 42 (`src/ch2tr/evaluation/metrics.py`, also in `configs/evaluation/metrics.json`); Fleiss' κ bootstrap seed 20261214 (`src/ch2tr/judging/kappa.py`; unused here, because Fleiss' κ is undefined with one judge); mock-judge data seed 20261214 (`src/ch2tr/judging/synthetic.py`). Two draws are unseeded on purpose: the blind A/B sheet uses `secrets.SystemRandom()` so the team could not predict the sides (`scripts/human_blind_labels.py`; the mapping is recorded in `results/human_blind_reconstruction.json`), and the judge client's retry back-off jitter affects timing only. The NIM judge runs at temperature 0 and takes no seed; the blinded Claude judge's sampling cannot be set. Every source of randomness, with its seed, is also listed in [docs/reproducibility.md](docs/reproducibility.md#seeds-and-determinism).

## Repository Structure

| Path | Contents |
|---|---|
| Top level | `README.md` (this file); `SUBMISSION.md` (grader guide and submission state); `LICENSE` (MIT, code); `NOTICE` (third-party data, model and metric licences); `CONTRIBUTING.md` (team workflow rules); `BLOCKED.md` (access policy for gated data, secrets and paid calls; the scripts' error messages point to it); `pyproject.toml` (package metadata); `requirements.txt` (full pinned environment); `.gitignore` (keeps FLORES+ text, predictions, judgments, weights and secrets out of Git); `.gitattributes` (marks frozen files byte-exact) |
| `.github/` | CI: `workflows/packaging.yml` (verifier and offline tests on Ubuntu and Windows, Python 3.11 and 3.12) and `workflows/adaptation.yml` (CPU smoke run); `pull_request_template.md` |
| `analysis/` | Provisional, diagnostics-only error analysis (Raşit Isaoglu, PR #14): `mqm_error_table.md` (one primary MQM tag per beam-4 output, 250 forward + 30 reverse, with hop attribution), `six_contrast_cases.md` (four cases; the two judge cases have no judge verdict recorded), `turkish_spot_check.md` (AI-assisted, 24 items), `diagnostic_reference_review.md` (24-item queue for an independent bilingual review) |
| `configs/` | Verified model IDs (`models.yaml`), judge council prompts and rules (`judges.yaml`), dataset and frozen evaluation configs, decoding presets; index in [configs/README.md](configs/README.md) |
| `contributions/` | One contribution record per member and the team index ([contributions/README.md](contributions/README.md)) |
| `data/` | Team diagnostics (`diagnostics/`), split ids with SHA-256 hashes (`splits/`) and the leakage certificate (`leakage_audit.json`); no FLORES+ text; index in [data/README.md](data/README.md) |
| `docs/` | Dataset card, evaluation guide, error analysis, reproducibility guide, decision log, translation results, judge design and runbook, JSONL contracts and `open-items.md` (open items with owners and the exact judge-run steps); index in [docs/README.md](docs/README.md) |
| `evals/` | Blind-annotation protocol (`README.md`), blank 100-row template (`human_blind_template.csv`) and the 100 exported, hash-locked blind labels (`human_blind_labels.jsonl`; free-text notes withheld) |
| `experiments/` | The frozen experiment protocol, `PROTOCOL.md` (v1.1) |
| `figures/` | `member3/`: 14 figures (PNG + SVG) from `python -m ch2tr.translation.make_m3_figures`; `judging/`: 10 PNGs from `scripts/06_compute_kappa.py`; list and data sources in [figures/README.md](figures/README.md) |
| `licenses/` | Verbatim MIT, Apache-2.0, CC-BY-4.0, CC-BY-SA-4.0, CC-BY-NC-4.0 and CC-BY-NC-SA-4.0 licence texts |
| `outputs/` | `translations/`: run manifests and `runs_index.json` per system (`<system>/<split>/<beam>/`), metric CSVs, bootstrap JSONs, text-free audits, file inventories (`*_inventory.json`), the RTX 3060 benchmark (`rtx3060_benchmark_report.json`) and pinned model revisions (`model_revisions.json`). Prediction and judgment JSONL files are gitignored. File names with `m3` / `member3` come from team role 3, the translation pipelines (Omar Alzyod); they are kept because the handoff hashes cite them. Index in [outputs/README.md](outputs/README.md) |
| `presentation/` | The final deck, [presentation/CH2TR_Presentation.pptx](presentation/CH2TR_Presentation.pptx) (five slides for the two-minute talk, with speaker notes and a native BLEU chart built from committed result files; Raşit Isaoglu, PRs #14, #15, #16 and #19; judge-status wording revised by Raouf in PRs #22, #24, #26, #27 and #30), `SLIDE_OUTLINE.md` (slide outline with the source of every number and a method appendix) and `README.md` (index) |
| `requirements/` | `dev.txt` (lean CPU test environment), `gpu.txt` (pinned CUDA torch and full pins), `judges.txt` (judge API clients) |
| `results/` | `final/report.md` (the final report); `handoff_manifest.json` (SHA-256 of the 43 hash-locked files: 38 under `outputs/translations/`, the 3 human-label files and the 2 judge files); `kappa_report.json`, `review_queue.csv`, `judgments_safe/` and `kappa_rounds_partial.json` (the single-judge run, text-free; `kappa_rounds_partial.json` holds all three complete rounds despite its name); `judge_run_status_2026-12-13.md` (run log, counts only); `kappa_inter_judge_exploratory.json` and `third_judge_exploratory.md` (exploratory blinded third judge, round 1); `exploratory_judges/` (exploratory judges: `minimax/` κ report and inter-judge files; `jev/` κ report, run metadata and per-call token log of the post-deadline Jev run; `kappa_recompute.json`, the kimi, minimax and Jev κ reports recomputed from the safe exports); `judgments_safe/` also holds the minimax and Jev exports (post-deadline); `addendum_manifest.json` (SHA-256 of the post-deadline result files); `human_blind_labels.sha256` (label lock); `human_blind_reconstruction.json` (text-free record of the label unblinding); `ntrex128/` (NTREX-128 second test set: scores, bootstrap JSONs, run manifest, `oom_diagnosis.md`, a GPU out-of-memory note, and, after the deadline, the M2M100 and OPUS-MT beam-4 predictions in `predictions/` with their re-scoring in `recompute_m2m100_opus.json`); `comet_meteor/` (Abdullah Gamal's METEOR, COMETKiwi and COMET-DA files, PR #18; not hash-locked); `README.md` (index) |
| `scripts/` | Thin CLI wrappers around `src/ch2tr/`, plus the standalone stdlib-only `verify_submission.py`; see [Scripts](#scripts) and [scripts/README.md](scripts/README.md) |
| `src/ch2tr/` | Core Python package (`data`, `translation`, `evaluation`, `judging`, `schemas`, `utils`). Module CLIs: `python -m ch2tr.translation.make_m3_figures` (figures) and `python -m ch2tr.translation.diagnostics_tools` (text-free run checks; on a fresh clone run `verify-runs --skip-missing-predictions`, because the prediction files it would hash are git-ignored); the Jev judge client is `judging/jev.py` |
| `tests/` | Offline unit tests mirroring `src/ch2tr/` (no downloads, no live API calls) |

Where to look: results in [results/final/report.md](results/final/report.md) and `results/`; figures in `figures/`; the presentation in `presentation/`.

## Data and Licence

- **Code:** MIT ([LICENSE](LICENSE)). The MIT licence covers the code only; data, models and metric checkpoints keep their own licences, listed with attribution in [NOTICE](NOTICE), with the licence texts in [licenses/](licenses/).
- **FLORES+** (`openlanguagedata/flores_plus` v5.0): CC BY-SA 4.0, gated; its gate terms forbid re-hosting the text where web crawlers can reach it. **No FLORES+ text is in this repository:** no sources, references, predictions or intermediate English. Only split ids, SHA-256 hashes of each source and reference, run settings and scores are committed, and `tests/test_no_flores_text_committed.py` checks the tracked files. How to rebuild the data with your own access: [Data Access and Preprocessing](#data-access-and-preprocessing).
- **NTREX-128** (Federmann et al. 2022): CC BY-SA 4.0. The Chinese (`zho-CN`) and Turkish raw files are committed unmodified in [`data/ntrex_raw/`](data/ntrex_raw/README.md), with the upstream commit (`468c6b6`), their SHA-256 and the licence; `results/ntrex128/` holds scores, run settings and hashes. The cleaned run input, `data/ntrex128_zh_tr.jsonl` (1,997 rows), is committed too; `python scripts/build_ntrex_jsonl.py --check` rebuilds it from the raw files and checks it against the SHA-256 in `results/ntrex128/MANIFEST.json`. After the deadline, the M2M100 and OPUS-MT beam-4 Chinese→Turkish predictions on NTREX-128 were committed under the same CC BY-SA 4.0 terms ([`results/ntrex128/predictions/`](results/ntrex128/predictions/README.md)); the NLLB predictions (a CC BY-NC 4.0 model) are not committed.
- **Models and metric checkpoints:** NLLB-200 is CC BY-NC 4.0 (non-commercial), M2M100 is MIT, COMET-DA is Apache-2.0, COMETKiwi is CC BY-NC-SA 4.0 and gated, and the OPUS-MT models follow their model cards.
- **Team-authored data** (`data/diagnostics/`, `evals/`, `analysis/`) contains no FLORES+ or NTREX-128 text.

## Honest Limitations

- **No Chinese speaker on the team:** Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, labelled all 100 blind pairs (`evals/human_blind_labels.jsonl`); he is a team member, not an independent external annotator. He saw only the Turkish candidates, so the verdicts are monolingual Turkish judgements; the separate hop-2 (`en → tr`) check against the intermediate English was not run. Back-translation is used for triage **only**, never as a score. An outside native-speaker spot check (20–30 items) was planned to validate the drafted diagnostics and contested items; it was not done.
- **English-original test data favours the pivot:** FLORES+ is translated primarily from English and NTREX-128's source is English, so the Chinese source and the Turkish reference share an English original. Headline results use devtest items only; the 50 Chinese-original diagnostics are a separate stratum, never pooled, and their results are not reported.
- **Meaning preservation is not tested directly:** no reported result tests the pivot-loss hypothesis directly. The human labels are blind monolingual Turkish preferences made without the Chinese source, the diagnostic suites are not scored, and hop 1 (`zh → en`) is saved but not scored.
- **Human evaluation is small and rebuilt from text:** one team-member annotator and 60 headline pairs; the pivot lead (28 to 18) is not significant (p = 0.18) and carries the English-original caveat above. The unblinding key file could not be found, so the A/B mapping was rebuilt after labelling by exact text match against the hashed NLLB beam-4 predictions (`results/human_blind_reconstruction.json`); one diagnostic pair has identical candidates, so its orientation is undetermined (labelled `TIE`). The annotator's free-text notes are withheld because some quote candidate text.
- **Fluency means are descriptive:** the mean Turkish fluency scores (pivot 3.17, direct 2.85) have no significance test, because per-item fluency is not exported (`docs/decisions.md`, 2026-12-10 human blind sheet entry).
- **One batched LLM judge:** only the NVIDIA NIM judge `moonshotai/kimi-k3.1-pro` (temperature 0) was run live; Claude and Gemini were not, so the pre-registered council Fleiss' κ (`experiments/PROTOCOL.md` §6) cannot be computed (`council_fleiss_kappa: null`). The free-tier rate limit forced a batched prompt (`v1-batch-terse`, 5 items per call, verdict and target-language flags only), a disclosed deviation from the one-item-per-call protocol: items in one call can influence each other. The run judged only the 100 human-labelled items (60 FLORES+ devtest + 40 diagnostics); 25 of the 60 devtest items need human review (`results/review_queue.csv`, ids and reason codes only). A round-1 κ (0.3668), reported first in PR #26, is superseded by the three-round values. The diagnostics stratum was computed but is not reported (team decision 2026-12-12). The run timeline is in the [final report](results/final/report.md#human-evaluation-llm-judges-and-error-analysis) and `results/judge_run_status_2026-12-13.md`.
- **FLORES+ text sent to judge services:** to judge them, the 60 FLORES+ devtest sources and their two candidate translations were sent to NVIDIA NIM on a free build.nvidia.com key (the kimi and minimax judges), to Claude Code subagents (the exploratory blinded judge) and, after the deadline, to TypeSafe AI (the Jev judge, on a data-use decision dated 2026-12-11 but first committed on 14 December 2026, after the deadline); the round-3 calls of kimi, minimax and Jev also sent the 60 FLORES+ Turkish references. No text from these calls is committed, only text-free per-item exports (`results/judgments_safe/`) and aggregates (corrected after the deadline, PR #43). The team did not verify whether these services retain inputs or use them for training; the NIM access tier in `configs/judges.yaml` (`trial_terms_reviewed`) was recorded on the integration lead's assertion, not on a cited terms review (`docs/decisions.md`).
- **Headline council planned with two judges; one ran:** FLORES+ text never goes to Gemini (Raouf's decision, 2026-12-08), so the planned devtest verdicts come from NIM and Claude only, and any disagreement becomes `REVIEW`. A separate blinded Claude judge (`claude-opus-5-5` through Claude Code subagents, the same model family as the coding assistant used to build this pipeline, not the configured `claude_judge`) judged round 1 as an exploratory check (chosen post hoc); it is not a council judge (`results/third_judge_exploratory.md`). Gemini would judge the diagnostics stratum only, whose results are not reported.
- **COMET pair-OOD (unverified):** neither `Unbabel/wmt22-comet-da` nor `Unbabel/wmt22-cometkiwi-da` lists its training pairs on its card; `zh → tr` is treated as likely out-of-distribution for both. Their scores, and METEOR's, are point estimates without confidence intervals, because their per-segment scores are not committed.
- **METEOR is exact-match only:** NLTK's stemmer and WordNet are English-only, so CH2TR runs METEOR without stemming or synonyms, as a lexical diagnostic; on Chinese targets it matches characters.
- **Tool-drafted diagnostics unchecked:** the 40 non-seed records in `data/diagnostics/zh_tr_diagnostics.jsonl` and 9 of the 10 reverse items (the tenth is a seed) are labelled `"drafted-by-agent-pattern, unchecked"`; no native-speaker check was done, so diagnostic-suite results are not reported.
- **JAG abstention judge not used:** no LLM-as-a-Judge abstention model named "JAG" was found on Hugging Face, arXiv or GitHub (`xyzzzh/Jag` is a visual-grounding model), so JAG is not part of this submission.
- **No model of our own:** every system is a pretrained public checkpoint; nothing was trained or fine-tuned (`docs/decisions.md`, 2026-12-08 entry "No LoRA / Fine-Tuning on the Critical Path"). The contribution is the evaluation design and its evidence, not a new translation model.
- **Pretraining overlap not audited:** the training data of NLLB-200, M2M100 and OPUS-MT were not checked against FLORES+ devtest or NTREX-128, so overlap cannot be ruled out.

## Future Work

- Run the second council judge (NIM + Claude) on FLORES+ devtest with the one-item-per-call prompt, so the pre-registered Fleiss' κ can be computed.
- Recruit at least two independent bilingual (Chinese–Turkish) annotators for per-direction Cohen's κ and a direct test of meaning preservation.
- Have a native speaker check the 49 tool-drafted diagnostics, then score the Chinese-original diagnostic stratum.
- Score hop 1 (`zh → en`) to locate pivot losses, and add per-segment COMET bootstrap CIs.
- Run the reverse direction (`tr → zh`) on FLORES+ and audit pretraining overlap.

---

The sections below give the background and reference detail behind the summary above.

## Motivation: Why Direct vs. English Pivot Matters

1. **The typological hook:** Simplified Chinese and Turkish sit across a deep typological divide (isolating SVO vs. agglutinative SOV), yet both mark distinctions that **English leaves unmarked**: fine-grained kinship (`dayı` / `amca` vs. `舅舅` / `叔叔`, all "uncle" in English) and formal vs. informal second-person address (`您` ↔ `siz` vs. English `you`). Hearsay is marked differently: Turkish grammaticalises it as the evidential suffix `-miş`, while Chinese has no evidential morphology and states it lexically (`听说`, "I heard that"); English simple past marks neither. Chinese also has an honorific classifier (`一位`) that neither Turkish nor English has, so its respect must be carried some other way in both.
2. **The pivot-loss hypothesis:** routing Chinese through an English pivot (`zh → en → tr`) risks erasing these distinctions in hop 1, before Turkish ever sees the sentence. Every pivot run saves its intermediate English, with a SHA-256 hash in its run manifest, so hop 1 can be inspected; this submission does not score hop 1.
3. **Why surface metrics can mislead:** standard `13a` BLEU over-penalises Turkish agglutinative morphology and fails outright on unspaced Chinese characters (measured with sacreBLEU `2.6.0`: identical Chinese scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**). We pair `chrF++` (`word_order=2`) and reference-free `COMETKiwi` with an LLM-judge council in the PoLL style (Verga et al. 2024, arXiv:2404.18796; NIM + Claude on every FLORES+ item, Gemini on team diagnostics only; stateless rounds 1–3, A/B swap remapping) and a blinded human evaluation protocol (`evals/README.md`) whose 60 FLORES+ devtest pairs are the headline set. The human evaluation is done and its labels are hash-locked; the council is implemented and tested offline, and one of its judges (NIM) was run live (see [Headline Results](#headline-results-flores-devtest-1012-sentences-beam-4)).

## What Is New

- **Task:** a controlled direct-vs-English-pivot comparison for Simplified Chinese→Turkish. The pivot effect is measured inside two model families that use the same weights for both routes (NLLB-200, M2M100), on FLORES+ devtest and on NTREX-128, plus NLLB Turkish→Chinese on NTREX-128.
- **Data we created:** 60 diagnostic items (50 Chinese-original in 10 categories, 10 reverse; 49 of them tool-drafted and unchecked; not scored), 100 blind A/B human preference labels (one team annotator, hash-locked) and 280 provisional, AI-assisted MQM tags with hop attribution (`analysis/`).
- **Not new:** the translation systems (pretrained, none fine-tuned), the benchmarks and the metrics.

## Beyond the Baseline

Baselines: the five pretrained systems (none fine-tuned) translating FLORES+ devtest at beam 4, scored with BLEU and chrF++, with each model's direct system as the baseline for its English pivot and greedy decoding as the baseline for beam 4 ([Baselines and comparisons](#headline-results-flores-devtest-1012-sentences-beam-4), `experiments/PROTOCOL.md`); they are the first two rows below. Every later row goes beyond the baselines. Status: **main result** = a finding in the final report; **exploratory** = reported and labelled exploratory; **protocol and tooling only** = built and tested, no result reported.

| Item | What it is | Evidence | Status |
|---|---|---|---|
| Direct vs. pivot in two model families | NLLB-600M and M2M100-418M each run direct and through English with the same weights, so the pivot effect is measured inside one model | [`metrics_m3_devtest_1012.csv`](outputs/translations/metrics_m3_devtest_1012.csv), [figure 03](figures/member3/03_direct_vs_pivot_nllb_m2m100.png) | Baseline (main result) |
| OPUS-MT pivot | Two bilingual OPUS-MT hops (`zh → en`, `en → tr`); no bilingual direct OPUS-MT `zh → tr` model exists | [`metrics_m3_devtest_1012.csv`](outputs/translations/metrics_m3_devtest_1012.csv) | Baseline (main result) |
| Decoding ablation | Greedy vs. beam 4 on the 250 FLORES+ items of `test_300` (protocol); beam 8 added as a sweep | [`metrics_m3_test_300_ablation.csv`](outputs/translations/metrics_m3_test_300_ablation.csv), [`metrics_m3_test_300_cross_beam_exploratory.csv`](outputs/translations/metrics_m3_test_300_cross_beam_exploratory.csv), [figure 13](figures/member3/13_beam8_vs_beam4_and_estimands.png) | Prespecified protocol ablation (greedy vs. beam 4, `experiments/PROTOCOL.md` §4); exploratory (beam 8) |
| Paired bootstrap | Sentence-level chrF++ mean differences with 95% CIs (3,000 resamples) and Holm correction (computed in Omar Alzyod's handoff, not by committed code; recomputable from the raw p-values) | [`bootstrap_m3_devtest_1012.json`](outputs/translations/bootstrap_m3_devtest_1012.json), [figure 12](figures/member3/12_paired_bootstrap_ci.png), [`MEMBER3_TRANSLATION_RESULTS.md`](docs/MEMBER3_TRANSLATION_RESULTS.md) §12 | Main result (chrF++ only) |
| BLEU tokenisation | `13a` for Turkish targets, `zh` for Chinese targets; a test shows `13a` scoring identical Chinese at 0.00 | [`configs/evaluation/metrics.json`](configs/evaluation/metrics.json), [`tests/test_evaluation.py`](tests/test_evaluation.py) | Protocol and tooling (used for the NTREX-128 Turkish→Chinese scores) |
| METEOR, COMETKiwi, COMET-DA | Exact-match METEOR, reference-free COMETKiwi and reference-based COMET-DA beside BLEU and chrF++ | [Headline Results](#headline-results-flores-devtest-1012-sentences-beam-4), [`flores_all_systems_comet_meteor.csv`](results/comet_meteor/flores_all_systems_comet_meteor.csv) | Supplementary (Abdullah Gamal's run, committed CSV; outside the run pipeline, not reproducible from this repository, no CIs) |
| Second test set: NTREX-128 | Five systems Chinese→Turkish at beam 4, an NLLB beam sweep, NLLB Turkish→Chinese, COMETKiwi and COMET-DA; 1,997 sentences | [`results/ntrex128/`](results/ntrex128/), [figure 11](figures/member3/11_flores_vs_ntrex128_comparison.png) | Exploratory |
| Speed | Batch-amortised seconds per sentence on one RTX 3060 | `test_300` beam-4 run manifests, [figure 06](figures/member3/06_decoding_latency.png), [figure 09](figures/member3/09_quality_vs_latency_tradeoff.png) | Exploratory (descriptive) |
| Leakage audit | NFC SHA-256 and character 5-gram check of dev, devtest and diagnostics against each other | [`data/leakage_audit.json`](data/leakage_audit.json) (`ZERO_OVERLAP_VERIFIED`) | Protocol and tooling (check passed) |
| Runaway-output audit | Text-free check of outputs that reach the token limit, confirmed by re-tokenising | [`m3_max_token_flag_analysis.json`](outputs/translations/m3_max_token_flag_analysis.json), [figure 10](figures/member3/10_max_token_flags.png) | Main result (quality check) |
| Identical rerun | A rerun of NLLB direct on devtest gave the same 1,012 hypotheses; a second GPU gave the same intermediate English for 8 pivot runs | [`m3_nllb_direct_repro_comparison.json`](outputs/translations/m3_nllb_direct_repro_comparison.json), [figure 14](figures/member3/14_nllb_direct_repro_comparison.png), [`results/ntrex128/REPORT.md`](results/ntrex128/REPORT.md) §5 | Protocol and tooling (check passed) |
| Reproducibility | Stdlib-only verifier, SHA-256 manifest of 43 result files, pinned model revisions, CI on Ubuntu and Windows with Python 3.11 and 3.12; after the deadline, CPU recompute scripts for the kimi, minimax and Jev κ reports and for the NTREX-128 M2M100 and OPUS-MT scores | [`scripts/verify_submission.py`](scripts/verify_submission.py), [`results/handoff_manifest.json`](results/handoff_manifest.json), [`model_revisions.json`](outputs/translations/model_revisions.json), [`.github/workflows/`](.github/workflows/) | Protocol and tooling |
| Blind human evaluation | NLLB direct vs. pivot on 100 blind A/B pairs (60 FLORES+ devtest pairs are the headline), labelled by one annotator, exported and hash-locked; the A/B mapping was rebuilt by exact text match against the hashed predictions | [`evals/human_blind_labels.jsonl`](evals/human_blind_labels.jsonl), [`human_blind_labels.sha256`](results/human_blind_labels.sha256), [`human_blind_reconstruction.json`](results/human_blind_reconstruction.json), [`evals/README.md`](evals/README.md) | Main result, directional only (devtest: pivot 28, direct 18, tie 14; sign test p = 0.18) |
| Judge council | PoLL-style council: three stateless rounds, A/B swap remapping, kappa statistics; Gemini never sees FLORES+ | [`src/ch2tr/judging/`](src/ch2tr/judging/), [`scripts/05_run_judges.py`](scripts/05_run_judges.py), [`docs/judging.md`](docs/judging.md) | Protocol and tooling (tested offline with mock judges). Only NIM was run live: human-vs-LLM κ 0.2749, warning band (`results/kappa_report.json`; Turkish-only labels, so a sanity check); the council Fleiss' κ cannot be computed with one judge |
| Diagnostic suites | 50 Chinese-original items in 10 categories, plus 10 reverse items | [`data/diagnostics/`](data/diagnostics/) | Protocol and tooling only (built, not scored: references have no native-speaker check) |
| MQM error analysis | One primary MQM tag per beam-4 diagnostic output (250 forward, 30 reverse), hop-1/hop-2 attribution for pivot outputs | [`analysis/mqm_error_table.md`](analysis/mqm_error_table.md), [`docs/error_analysis.md`](docs/error_analysis.md) | Exploratory (provisional; team diagnostics only; no independent bilingual check) |

## Data Access and Preprocessing

FLORES+ text is not in this repository. FLORES+ v5.0 is CC BY-SA 4.0 but gated, and its gate terms forbid re-hosting it where web crawlers can reach it. What is committed instead: the split id files with a SHA-256 hash of every source and reference (`data/splits/*.ids.jsonl`), the split manifest (`data/splits/split_manifest.json`), the leakage certificate (`data/leakage_audit.json`) and the team's own diagnostics (`data/diagnostics/`).

[`scripts/01_prepare_flores.py`](scripts/01_prepare_flores.py) does the preprocessing:

1. It loads `cmn_Hans`, `tur_Latn` and `eng_Latn` for `dev` and `devtest`, and stops unless the three languages have the same length, the counts are 997 and 1,012, and the ids align row by row.
2. It strips surrounding whitespace from every sentence. There is no other cleaning: the text is not lower-cased or rewritten.
3. It draws `test_300`: 250 devtest items stratified by FLORES+ domain × source-length tercile (`random.Random(20261214)`), plus the 50 primary diagnostics.
4. It runs the leakage audit on NFC-normalised text (exact SHA-256 and character 5-gram similarity; dev ∩ devtest, diagnostics ∩ dev ∪ devtest) and stops on any overlap. Method: [docs/dataset.md](docs/dataset.md).
5. It writes `data/raw/{dev_997,devtest_1012,test_300}.jsonl` (gitignored), the id and hash files and the split manifest.

The raw text (as downloaded) and the cleaned text (`data/raw/*.jsonl`) differ only by the stripped surrounding whitespace (`load_flores_split` in `src/ch2tr/data/flores.py`). Neither is committed, because the FLORES+ gate terms forbid re-hosting the text; `data/splits/*.ids.jsonl` holds the SHA-256 of every cleaned source and reference.

To rebuild with your own access, accept the terms on the [FLORES+ dataset page](https://huggingface.co/datasets/openlanguagedata/flores_plus), run `hf auth login`, then run the script with the audit and split files sent to the gitignored `.cache/`, so the committed copies stay as they are:

```bash
.venv/bin/python scripts/01_prepare_flores.py --leakage-audit .cache/leakage_audit.json --splits-dir .cache/splits   # Windows: .venv\Scripts\python
```

Then compare `.cache/splits/*.ids.jsonl` with `data/splits/`: matching hashes show that the rebuilt text is the text that was scored.

> **`cmn_Hans`, not `zho_Hans`:** in `openlanguagedata/flores_plus` (v5.0, CC-BY-SA-4.0, **gated**), Simplified Chinese is **`cmn_Hans`**, **not** `zho_Hans`. Calling `load_dataset('openlanguagedata/flores_plus', 'zho_Hans')` **fails**. Keep the two code systems separate: FLORES+ dataset loads use `cmn_Hans` / `tur_Latn`, and NLLB model codes use `zho_Hans` / `tur_Latn`. (sacreBLEU's `flores200` tokenizer takes no language code and is not used: BLEU uses `13a` for Turkish targets and `zh` for Chinese targets.)

| Split / Suite | Source | Size | Role | Cleaning & Leakage Policy |
|---|---|---:|---|---|
| FLORES+ `dev` | `openlanguagedata/flores_plus` (`cmn_Hans`, `tur_Latn`, `eng_Latn`) | 997 | Not used by any translation or scoring run (nothing is tuned); its id hashes serve the leakage audit and the judge runner's FLORES+ guard | Never train on FLORES+; raw text excluded from Git |
| FLORES+ `devtest` | `openlanguagedata/flores_plus` (`cmn_Hans`, `tur_Latn`, `eng_Latn`) | 1,012 | Frozen held-out test | Verified ID alignment; NFC SHA-256 + character 5-gram leakage audit done: `ZERO_OVERLAP_VERIFIED` (`data/leakage_audit.json`, audit v1.1) |
| `test_300.jsonl` | 250 stratified `devtest` + 50 primary diagnostics | 300 | Judge council & decoding sweep | Proportional across FLORES+ domain × devtest length terciles (`random.Random(20261214)`) |
| Primary diagnostics | `data/diagnostics/zh_tr_diagnostics.jsonl` | 50 | 10 categories × 5 | 10 fixed seeds + 40 tool-drafted, marked `unchecked` (not yet spot-checked) |
| Reverse diagnostics | `data/diagnostics/zh_tr_diagnostics_reverse.jsonl` | 10 | `tr → zh` stress test | Gender × 4, kinship reverse × 3, politeness reverse × 3 (unchecked) |

See [docs/dataset.md](docs/dataset.md) for NTREX-128 verified filenames (`data/splits/ntrex_filenames.json`) and the unpopulated OPUS zh–tr placeholder (`data/splits/opus_zh_tr.json`, no corpus listed; no OPUS corpus is used). The NTREX-128 runs are described in [results/ntrex128/README.md](results/ntrex128/README.md).

## Metrics and Why We Use Them

- **chrF++ is the primary lexical metric.** Turkish is agglutinative: one word carries a stem and a chain of suffixes (case, possession, tense, evidentiality), so a translation with the right stem and one different suffix gets no credit for that word from word-level BLEU but partial credit from character n-grams. chrF++ (`word_order=2`) adds word unigrams and bigrams to the character n-grams. It is also the metric we test for significance: the paired bootstrap resamples sentence-level scores, and chrF++ is stable at the sentence level, while sentence-level BLEU is not.
- **BLEU is secondary:** the standard lexical baseline, kept so the results can be compared with other work. It uses sacreBLEU 2.6.0 with the `13a` tokenizer for Turkish targets and `zh` for Chinese targets (`13a` scores identical Chinese at 0.00).
- **COMETKiwi and COMET-DA** reward meaning rather than surface overlap. The frozen protocol names COMETKiwi (reference-free) the primary neural metric and COMET-DA (reference-based) secondary. Here both come from Abdullah Gamal's run outside the run pipeline, without per-segment scores, so they are supplementary point estimates without confidence intervals, and `zh → tr` is likely out-of-distribution for both (unverified). They agree in sign with chrF++ on the pivot effect in both families.
- **METEOR** is a supplementary exact-match diagnostic, not a quality metric (no stemming or synonyms outside English).

| Metric | Setting | Why We Use It & Caveats |
|---|---|---|
| **sacreBLEU** (`2.6.0`) | `13a` (`tr` target); **`--tokenize zh` mandatory** (`zh` target) | Standard lexical baseline. **Measured trap (sacreBLEU 2.6.0):** identical Chinese scores **13a BLEU 0.00 vs. `zh` BLEU 100.0**. Scoring runs use Python 3.12 only (`04_eval_metrics.py` refuses others; CPython 3.12 changed float `sum()` via Neumaier summation); CI also runs 3.11 for unit tests. |
| **chrF++** | `word_order=2` | Primary lexical metric. Gives partial credit for Turkish agglutinative suffixes where word-level BLEU over-penalises valid inflections. |
| **COMETKiwi** | `Unbabel/wmt22-cometkiwi-da` (CC BY-NC-SA 4.0, **gated**) | Primary neural metric in the protocol (reference-free quality estimation). **Caveat (unverified):** its card does not list training pairs, so `zh → tr` is treated as likely out-of-distribution. |
| **COMET-DA** | `Unbabel/wmt22-comet-da` (Apache-2.0) | Secondary reference-based neural metric. **Caveat (unverified):** its card does not list training pairs (only that it builds on XLM-R), so `zh → tr` is reported as likely pair-OOD. |
| **METEOR** | `nltk` | Supplementary **exact-match-only** diagnostic: NLTK's stemmer and WordNet are English-only, so no stemming or synonyms (Chinese targets use character tokens). Not a quality metric. |
| **Paired Bootstrap** | `--paired-bs-n 3000`, 95% CI | Paired bootstrap over segment scores, every system on the same devtest items: direct vs. pivot and greedy vs. beam 4. Run for chrF++, which is used for significance because it is a sentence-level score; sentence-level BLEU is unstable. A COMET bootstrap is supported (`--with-comet`) but was not run for this submission. |

See [docs/evaluation.md](docs/evaluation.md) and [configs/evaluation/metrics.json](configs/evaluation/metrics.json).

### Judge-Human Agreement (Cohen's Kappa)

- **Why κ:** raw agreement overstates how well two raters agree when one label is common, so agreement is corrected for chance. Cohen's κ compares two raters: the human vs. the judge's final label, and the judge's round 1 vs. its round 2 after the A/B swap is mapped back to systems (swap κ). Fleiss' κ was pre-registered for a council of several judges.
- **How it is reported:** each κ comes with a 95% confidence interval (asymptotic standard error, `ci_method` in `results/kappa_report.json`) and its n. The headline κ uses the 60 FLORES+ devtest pairs only; the diagnostics stratum was computed but is not reported.
- **How to read it:** the pipeline labels each κ with McHugh (2012) rules of thumb, as the protocol requires (below 0.60 is a "warning"). In Landis and Koch (1977) terms, 0.2749 is "fair" agreement (0.21–0.40), and its CI (0.1033 to 0.4465) runs from "slight" to "moderate". Both sets of bands are used as vocabulary only, not as tests.
- **One annotator, not a bilingual calibration:** the human labels come from one team member, who read only the Turkish candidates; the judge reads the Chinese source. The κ is a sanity check of the judge, not a calibration against bilingual judgements.
- **Slightly different label sets:** the judge's final label is REVIEW whenever rounds 1 and 2 disagree after remapping, and it has no TIE on these pairs; the human never uses REVIEW and does use TIE. On the 60 pairs the human gave DIRECT 18, PIVOT 28, TIE 14, and the judge's final label was DIRECT 14, PIVOT 25, REVIEW 21 (`human_vs_llm_kappa.confusion_matrix` and `council_final_distribution` in `results/kappa_report.json`). Every human TIE and every judge REVIEW therefore counts as a disagreement, which lowers κ.
- **One judge:** only the NIM judge ran, so the council Fleiss' κ is `null` (`council_fleiss_kappa` in `results/kappa_report.json`).
- **One direction:** the reverse direction (`tr → zh`) was not run or judged on FLORES+, so there is no κ for it; the request for per-direction κ against independent bilingual judgements (`presentation/README.md`) is not met.

## Systems under Test

All systems are pretrained public models; none was fine-tuned. The translation and metric model IDs below were checked against the Hugging Face Hub on 2026-12-08, and their pinned revisions are under [Models and Pinned Revisions](#models-and-pinned-revisions); judge IDs are provider API IDs (see the judge row and `configs/judges.yaml`). No bilingual direct OPUS-MT model exists for `zh ↔ tr`. The controlled direct-vs-pivot pairs are NLLB and M2M100 (same weights for both pipelines); OPUS pivot is a strong pivot-only reference.

| System | Exact Model ID(s) | Architecture | Pipeline | Published Reference / License |
|---|---|---|---|---|
| `nllb_direct` | `facebook/nllb-200-distilled-600M` | Transformer encoder–decoder (multilingual seq2seq) | Direct (`zho_Hans → tur_Latn`) | 200 langs, max 512 tokens; CC-BY-NC-4.0 |
| `nllb_pivot` | `facebook/nllb-200-distilled-600M` | Transformer encoder–decoder (multilingual seq2seq) | Pivot (`zho_Hans → eng_Latn → tur_Latn`) | Same weights as direct; intermediate English saved |
| `m2m100_direct` | `facebook/m2m100_418M` | Transformer encoder–decoder (multilingual seq2seq) | Direct (`zh → tr`) | MIT license |
| `m2m100_pivot` | `facebook/m2m100_418M` | Transformer encoder–decoder (multilingual seq2seq) | Pivot (`zh → en → tr`) | Same weights as direct; intermediate English saved |
| `opus_pivot` | `Helsinki-NLP/opus-mt-zh-en` → `Helsinki-NLP/opus-mt-tc-big-en-tr` | Transformer encoder–decoder (MarianMT), one bilingual model per hop | Pivot (`zh → en → tr`) | Model cards: `zh-en` BLEU **36.1** / chrF2 **0.548** (Tatoeba-test.zho.eng); `tc-big-en-tr` BLEU **42.3** (Tatoeba; 31.4 Flores-101) / chrF2 **0.68726** |
| `opus_pivot_reverse` | `Helsinki-NLP/opus-mt-tc-big-tr-en` → `Helsinki-NLP/opus-mt-en-zh` | Transformer encoder–decoder (MarianMT), one bilingual model per hop | Reverse pivot (`tr → en → zh`) | Model cards: `tc-big-tr-en` BLEU **37.6** (Flores-101 devtest); `en-zh` BLEU **31.4** / chrF2 **0.268** (Tatoeba-test.eng.zho). Translated on the 10 reverse diagnostics only (run name `opus_pivot_tr2zh`); not reported; FLORES+ reverse not run |
| Judge Council (PoLL, arXiv:2404.18796) | NVIDIA NIM `moonshotai/kimi-k3.1-pro` (chosen from the public `/v1/models` catalogue on 2026-12-13; a keyed dry run answered live with it the same day; see `configs/judges.yaml`) + `claude-haiku-5-5` (configured, not run) on every item; `gemini-3.5-flash-lite` (free tier; configured, not run) on the team's diagnostics only, never FLORES+ (judge IDs checked against provider endpoints, not the HF Hub) | LLM judges via provider APIs (not translation systems) | Stateless rounds 1–3; temperature 0 for NIM only, Claude/Gemini at default sampling (consistency = R1↔R2 swap); strict JSON | FLORES+ devtest: NIM and Claude must agree; diagnostics: 2-of-3 majority. REVIEW on any split, 2+ REVIEW, or R1↔R2 flip. Only NIM was run live (`results/kappa_report.json`) |

Model-card scores come from each card's own test set (Tatoeba or Flores-101) and give chrF on a 0–1 scale (sacreBLEU prints 0–100). They are not comparable with each other or with our FLORES+ `zh → tr` results and never enter a results table. `opus-mt-zh-en` has no FLORES score on its card.

## Scripts

| Script | What it does |
|---|---|
| `verify_submission.py` | Standalone stdlib-only check of the protocol, counts, splits, leakage certificate and handoff SHA-256 hashes (`--stage final` for the submitted version) |
| `check_env.py` | Prints Python, CUDA/GPU, package versions and gated Hugging Face access status |
| `01_prepare_flores.py` | FLORES+ preparation, `test_300` draw and leakage audit (see [Data Access and Preprocessing](#data-access-and-preprocessing)) |
| `02_run_nllb.py` | NLLB-600M or M2M100-418M, direct and pivot, any beam width; saves intermediate English and a run manifest |
| `03_run_opus_pivot.py` | OPUS-MT two-hop pivot (`zh → en → tr`, or reverse); saves intermediate English and a run manifest |
| `04_eval_metrics.py` | sacreBLEU, chrF++, optional METEOR and COMET, and the paired bootstrap |
| `05_run_judges.py` | Judge council, three stateless rounds; `--mock` and `--dry-run` run offline; `--judges` runs a subset (one judge alone is a single-judge deviation from PROTOCOL §6), `--prompt-version v1\|v2\|v1-batch\|v1-batch-terse` overrides the config, `--batch-size` (batch prompts), `--workers` and `--max-rpm` set the call pacing |
| `06_compute_kappa.py` | Maps A/B labels back to systems, computes Cohen's and Fleiss' kappa with CIs, and writes the safe export, review queue and `figures/judging/` plots |
| `06b_round_kappa.py` | Computes per-round Cohen's kappa and round-vs-round agreement from complete rounds (a `partial_*` round file only when it holds every expected id), after checking the human-label lock (ids-free, text-free aggregates) |
| `06c_inter_judge_kappa.py` | Exploratory: Cohen's kappa of two judge runs on one round, each against the human labels and against each other (`results/kappa_inter_judge_exploratory.json`); not the council statistic |
| `06d_blind_judge_kit.py` | Exploratory blinded judge kit: `render` writes the NIM judge's `v1-batch-terse` batch prompts to git-ignored files, `collect` parses the replies into a run that `06c` reads (`results/third_judge_exploratory.md`) |
| `07_make_plots.py` | Plots `results/metrics_summary.csv` (not generated in this submission) and `results/kappa_report.json` (writes `position_bias_matrix.png`); the committed figures come from `make_m3_figures` (`figures/member3/`) and `06_compute_kappa.py` (`figures/judging/`) |
| `human_blind_labels.py` | Human blind labels: `build-key`, `check`, `export` (writes the labels and the lock from the key) and `reconstruct` (rebuilds the A/B mapping by exact text match against the hashed predictions when the key file is missing; writes the labels, the lock and a text-free record) |
| `build_judge_pairs.py` | Builds the judge input file from approved direct/pivot run manifests |
| `check_judge_readiness.py` | Offline list of every live-judge prerequisite; no network calls |
| `run_nim_judge_and_kappa.py` | One-command live NIM runner: verifies locked pairs and FLORES+ source hashes, runs `05_run_judges.py --judges nim_judge`, then runs `06_compute_kappa.py` |
| `recompute_kappa.py` | Post-deadline: recomputes the kimi, minimax and Jev κ reports from the committed safe exports and the locked human labels, checks them against the committed reports, and adds the REVIEW-excluded sensitivity values (`--write` saves `results/exploratory_judges/kappa_recompute.json`) |
| `recompute_ntrex_metrics.py` | Post-deadline: checks the committed NTREX-128 M2M100 and OPUS-MT predictions against the SHA-256 in `results/ntrex128/MANIFEST.json`, re-scores BLEU and chrF++ with the code of `04_eval_metrics.py` and compares them, and the paired bootstrap (Python 3.12), with the committed metric files |
| `make_jev_run_metadata.py` | Post-deadline: builds `results/exploratory_judges/jev/run_metadata.json` from the Jev safe export, the per-call token log and `configs/judges.yaml`; `--check` compares it byte for byte |
| Omar Alzyod's local PowerShell helpers (not in the repository) | `10_score_cross_beam_ablation.ps1`, `11_analyze_max_token_flags.ps1` and `12_optional_repro_nllb_direct.ps1` produced three committed result files: `outputs/translations/bootstrap_m3_test_300_cross_beam_exploratory.json`, `m3_max_token_flag_analysis.json` and `m3_nllb_direct_repro_comparison.json` (`docs/MEMBER3_TRANSLATION_RESULTS.md` §18) |

## Assigned Paths

Assigned paths show ownership, not authorship; what each member delivered is in their record in [`contributions/`](contributions/).

| Role | Member | GitHub | Assigned Paths |
|---|---|---|---|
| Lead, Integration & QA | Raouf (Abdalraouf Alkabir) | `afel6` | Root docs, `scripts/verify_submission.py`, `scripts/check_env.py`, `.github/`, `configs/`, `evals/README.md` and `evals/human_blind_template.csv` (blind-annotation protocol and template); LLM-judge model choice, FLORES+ data-use decision and the live judge run (free-tier NIM key) (`docs/open-items.md` items 2, 3, 5; `BLOCKED.md` item 6) |
| Data Engineer | Almutesim Alakili | `Sam-Ali23` | `src/ch2tr/data/`, `scripts/01_prepare_flores.py`, `data/splits/`, `data/leakage_audit.json`, `docs/dataset.md`, `configs/datasets/` |
| Translation Pipelines Engineer | Omar Alzyod | `Devinci101` | `src/ch2tr/translation/`, `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`, `configs/decoding/`, `figures/member3/` (generated by `src/ch2tr/translation/make_m3_figures.py`) |
| Metrics Engineer | Abdullah Gamal | `abdu3061` | `src/ch2tr/evaluation/`, `scripts/04_eval_metrics.py`, `scripts/07_make_plots.py`, `configs/evaluation/`, `figures/` |
| Judge Engineer | Mohamed Kamaleldin Eliwa | `mokamaleldin` | `src/ch2tr/judging/`, `src/ch2tr/schemas/`, `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`, `configs/judges.yaml` |
| Linguistics & Presentation Lead | Raşit Isaoglu | `Rxd3` | `data/diagnostics/`, `analysis/`, `docs/error_analysis.md`, `presentation/`, `evals/human_blind_labels.jsonl` (blind annotator since 2026-12-12) |
