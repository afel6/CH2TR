# Contribution Record: Abdalraouf Alkabir

- **Role:** Lead, Integration & QA
- **Student ID:** 2309015482
- **GitHub Login:** `afel6` (some commits show the author name `Raouf`)

## Owned Paths

- `README.md`, `SUBMISSION.md`, `TEAM_TASKS.md` (removed from the final tree on 14 December 2026), `CONTRIBUTING.md`, `LICENSE`, `NOTICE`
- `.github/`, `configs/`, `scripts/verify_submission.py`, `scripts/check_env.py`
- `evals/human_blind_template.csv`, `evals/README.md` (blind annotation template and protocol; since 2026-12-12 the blind labels are Raşit Isaoglu's, exported to `evals/human_blind_labels.jsonl` on 2026-12-13)

## Deliverables & Status

| Deliverable | Status | Evidence / PR |
|---|---|---|
| Initial repository scaffold on `main` | Done | `8df99f3` |
| `scripts/verify_submission.py`, `scripts/check_env.py`, & `scripts/06_compute_kappa.py` (scaffold version; extended by Mohamed in PR #10) offline verification | Done | `8df99f3`, `6619881`; `tests/test_verify_submission.py`, `tests/test_judging.py` |
| CI workflows (`packaging.yml`, `adaptation.yml`) | Done | `8df99f3` |
| Registration payloads (`zh→tr` primary, `ar→tr` fallback) | Done (8 Dec 2026) | `6619881`; the file is no longer in the tree: `git show c509223:docs/registration_payloads.md` |
| 100-item blinded human annotation template (60 devtest + 40 diagnostic) | Done | `evals/human_blind_template.csv`, `evals/README.md` (`6619881`) |
| README story, then the verified results | Done | `README.md` (`6619881`, `96d102a`) |
| Raouf-scoped blocker list `BLOCKERS.md` | Done (8 Dec 2026) | `6619881`; the file is no longer in the tree: `git show c509223:BLOCKERS.md` |
| Two review rounds on the scaffold and the fixes they asked for (data leakage, scoring, judging, environment, licences) | Done (8–9 Dec 2026) | Commits `b94f64b` to `8efc558`; record: `git show c509223:docs/REVIEW-FIXES.md` |
| 3-round judge runner with council output | Done, merged | PR #6 (`1497e1e`; merged as `a570226`, 12 Dec 2026) |
| Newline fix in `04_eval_metrics.py` and `test_evaluation.py` | Done, merged by Abdullah | PR #4 (`17244d3`) |
| Final report and README results from the verified FLORES+ scores | Done | `results/final/report.md`, `README.md` (`96d102a`, 12 Dec 2026) |
| 38-file handoff manifest for Omar's results; `verify_submission.py --stage final` checks it | Done | `results/handoff_manifest.json` (`4107bb3`, 12 Dec 2026) |
| Blind human-label export with a private unblinding key | Done, merged | PR #8 (`fdb8ba4`, `9c8c88a`, `05af85c`, `61269ec`; merged as `d5efa59`, 13 Dec 2026); reviewed by Mohamed |
| Merge with `main`, a readiness fix and wording fixes on Mohamed's PR #10 while he was unavailable | Done, merged | PR #10 (`e7d6ef8`, `b994d86`, `2b79142`, `37908a0`, `ae021fa`; merged as `5fe72a0`, 13 Dec 2026) |
| NTREX-128 exploratory second test set (n = 1,997, `results/ntrex128/README.md`): zh→tr, exploratory NLLB beam sweep, tr→zh, hash-level check of Omar's diagnostics runs; diagnostic scores dropped per the 12 Dec decision | Done, merged | PR #9 (merged as `a089e74`, 13 Dec 2026: `7011fc3`, `e4ca512`, `9cba875`); benchmark files committed under `afel6` in `a95d229`, with later edits restored in `7f028b9` (PR #17, merged as `5ef4de7`); `results/ntrex128/`; COMET scores are Abdullah's, committed in `fb6918e` on his behalf |
| Merges of Omar's PRs | Done | PR #2 (`ac489e4`), PR #11 (`1a6357d`) |
| Provenance-backed facts graph | Not merged; not part of this submission (team decision) | PR #7 |
| Hop-2 (en→tr) & monolingual Turkish blind labels (100 items) | Handed over | Annotator changed to Raşit Isaoglu on 2026-12-12 (team decision); see `contributions/Rasit_Isaoglu_2309015397_Rxd3.md` |
| Judge access: NIM model slug, NIM data use, API keys | NIM run done (all three rounds, finished 00:13:44 TST, 14 Dec 2026): `results/kappa_report.json`; no Claude or Gemini API key was arranged, so those judges were not run | `docs/open-items.md` items 2, 3, 5 |
| Human-label export: unblinding by exact text match (`scripts/human_blind_labels.py reconstruct`) after the key file could not be found, run by him tool-assisted (Claude), with his approval for the one identical-candidate row | Done (13 Dec 2026) | PR #13 (`6d87f9e`, `6cf9f43`; merged as `215b672`); `evals/human_blind_labels.jsonl`, `results/human_blind_labels.sha256`, `results/human_blind_reconstruction.json`; `docs/decisions.md` (2026-12-13) |
| Live NIM judge run `run_20261213T192551Z` and κ: one-command runner, batched `v1-batch-terse` prompt, per-round κ script, run log | Done, merged (all three rounds, finished 00:13:44 TST, 14 Dec 2026) | PR #21 (`2efc4ad`), PR #23 (`d0ddf18`), PR #24 (`2b2745c`, `dc1ad37`), PRs #25 to #27; `results/kappa_report.json`, `results/judge_run_status_2026-12-13.md` |
| Exploratory judges, chosen post hoc: inter-judge κ script (`06c`), blinded third-judge kit (`06d`), minimax write-up | Done, merged | PR #28 (`d71be13`, `3936554`, `c516601`), PR #33 (`bc44156`); `results/third_judge_exploratory.md`, `results/exploratory_judges/` |
| Review fixes, FLORES+ text guard test, judging hardening and dependency pins | Done, merged | PRs #12, #17, #20, #21, #31, #32 |
| Judge-status wording in Raşit's deck and slide outline; two-minute timing of the outline and speaker script | Done, merged | PRs #22, #24, #26, #27 (wording), PR #30 (timing); the deck itself is Raşit's (PRs #14, #15, #16, #19) |
| Final integration, fresh-clone QA & submission sign-off | Merged on `main` (`git log origin/main`, 14 Dec 2026), including the judge results (PRs #26, #27) and the exploratory judges (PRs #28, #33) | Merged 24 PRs on GitHub and PR #18 by a local merge (`c7c9a8c`; `contributions/README.md`, Commit Counts); `verify_submission.py --stage final` checks the 43 handoff files (38 under `outputs/translations/`, the 3 human-label files and the 2 judge files, 14 Dec 2026) |
| After the deadline: Jev (TypeSafe AI) judge client merged as a gated opt-in judge and run once live (exploratory, not in the submission tag) | Done, merged after the deadline (14 Dec 2026, 11:07 TST) | PR #41 (merge `9e79559`); `src/ch2tr/judging/jev.py`, `results/exploratory_judges/jev/`, `docs/decisions.md` (2026-12-14, after the deadline) |
| After the deadline: corrections from an expert grade (kimi swap count, OPUS-MT baseline wording, linguistics, test counts), recompute scripts for the kimi, minimax and Jev κ reports and for the NTREX-128 M2M100 and OPUS-MT scores, the committed NTREX-128 predictions, the Jev run-metadata generator, `verify-runs --skip-missing-predictions`, the addendum hash lock and the report's Introduction, Related work, Discussion, Conclusion and Ethics sections | Done, merged after the deadline (14 Dec 2026) | PR #42; `scripts/recompute_kappa.py`, `scripts/recompute_ntrex_metrics.py`, `scripts/make_jev_run_metadata.py`, `results/addendum_manifest.json`, `docs/decisions.md` (2026-12-14, after the deadline) |
| After the deadline: review follow-ups to that addendum (wording and data-use corrections, recompute scope, `verify-runs --skip-missing-predictions` no longer hides other errors, exit codes and a byte-exact `--check` in the recompute scripts) | Done, merged after the deadline (14 Dec 2026) | PR #43; `docs/decisions.md` (2026-12-14, review follow-ups) |
