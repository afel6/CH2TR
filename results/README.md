# Results

| Path | What it holds |
|---|---|
| `final/report.md` | Final report: headline results, decoding ablation, human evaluation, limitations and the source of every number |
| `handoff_manifest.json` | SHA-256 of the 43 hashed result files: 38 under `outputs/translations/`, the 3 human-label files and the 2 judge files (`kappa_report.json`, `judgments_safe/run_20261213T192551Z.json`); `scripts/verify_submission.py --stage final` checks them |
| `comet_meteor/` | Supplementary METEOR, COMETKiwi and COMET-DA scores (Abdullah Gamal, PR #18), scored outside the run pipeline, not reproducible from this repository, not in the handoff manifest and without CIs (`comet_meteor/README.md`) |
| `exploratory_judges/` | Exploratory second judge (chosen post hoc), NVIDIA NIM `minimaxai/minimax-m3.1-flash` (all three rounds): its κ report and round-1 κ against kimi and the blinded Claude judge; not the headline, not in the handoff manifest (`exploratory_judges/README.md`) |
| `human_blind_labels.sha256` | Lock of `evals/human_blind_labels.jsonl`: the SHA-256 of the labels file, checked by the judge runner and `scripts/06_compute_kappa.py` |
| `human_blind_reconstruction.json` | Text-free record of how the blind labels were unblinded by exact text match (`evals/README.md`): method, input hashes, match and orientation counts, verdict, fluency and sign-test summaries; no text, no item ids |
| `judge_run_status_2026-12-13.md` | Live judge run status: run ids, prompt versions, times, call and retry counts, label counts; counts only |
| `judgments_safe/` | Text-free safe export of run `run_20261213T192551Z`: the run manifest and per-item labels, with no text and no rationales |
| `kappa_inter_judge_exploratory.json` | Exploratory (chosen post hoc): round-1 Cohen's κ from `scripts/06c_inter_judge_kappa.py` for the NIM judge and a blinded Claude judge (`claude-opus-5-5` as Claude Code subagents, the same model family as the coding assistant used to build the pipeline), each against the human labels and against each other; FLORES+ devtest n = 60 reported, diagnostics computed, not reported; ids-free and text-free; not in the handoff manifest; method and limits in `third_judge_exploratory.md` |
| `kappa_rounds_partial.json` | Per-round κ from `scripts/06b_round_kappa.py`, now with all three rounds; its `construct_note` field is the script's fixed text, written for a round-1-only run; it records no SHA-256 of the round files it was computed from, and its diagnostics stratum value is written with `reported: false` and not interpreted (team decision 2026-12-12); rounds 1 and 3 showed every pair as A = DIRECT, B = PIVOT and round 2 swapped, so a single round's κ mixes preference with position |
| `kappa_report.json` | κ report of that run from `scripts/06_compute_kappa.py`: human-vs-LLM κ, swap κ, rates and confusion matrices; headline stratum FLORES+ devtest; diagnostics computed, not reported; council Fleiss' κ is `null` (one judge) |
| `review_queue.csv` | Items of the single-judge run that need human review, from `scripts/06_compute_kappa.py`: id, direction, stratum, final and round-3 labels and review reasons; no text |
| `ntrex128/` | NTREX-128 second test set (exploratory): metrics, COMET scores, bootstrap files, run manifest and report (`ntrex128/README.md`) |
| `third_judge_exploratory.md` | Exploratory blinded third judge, round 1 (14 December 2026): method, blinding, checkpoint, audit, data-use basis, limits (same model family as the coding assistant, one Turkish-only annotator, n = 60), the other free NIM models tried, and how to reproduce; also the second exploratory judge (minimax, all three rounds) beside the kimi numbers; it changes no council κ and no system comparison |

The FLORES+ metric CSVs and bootstrap JSONs stay in `outputs/translations/` (`outputs/README.md`), because their
paths are hashed in `handoff_manifest.json`. `kappa_report.json` and the files beside it come from the single-judge NIM run that finished at 00:13:44 TST on 14 December 2026 (`docs/decisions.md`, 2026-12-14).
