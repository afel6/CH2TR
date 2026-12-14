# Contribution Record: Abdalraouf Alkabir

- **Role:** Lead, Integration & QA
- **Student ID:** 2309015482
- **GitHub Login:** `afel6` (some commits show the author name `Raouf`)

## Owned Paths

- `README.md`, `SUBMISSION.md`, `TEAM_TASKS.md`, `CONTRIBUTING.md`, `LICENSE`, `NOTICE`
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
| NTREX-128 exploratory second test set (n = 1,997, `results/ntrex128/README.md`): zh→tr, exploratory NLLB beam sweep, tr→zh, hash-level check of Omar's diagnostics runs; diagnostic scores dropped per the 12 Dec decision | Done, merged | PR #9 (merged as `a089e74`, 13 Dec 2026); `results/ntrex128/` (`fe6929b`, shown under the `MDXFLAME23` account and recommitted as `afel6` in `a95d229`, see the attribution note below; then `7011fc3`, `e4ca512`, `9cba875`); COMET scores committed in `fb6918e` on Abdullah's behalf |
| Merges of Omar's PRs | Done | PR #2 (`ac489e4`), PR #11 (`1a6357d`) |
| Provenance-backed facts graph | Not merged; not part of this submission (team decision) | PR #7 |
| Hop-2 (en→tr) & monolingual Turkish blind labels (100 items) | Handed over | Annotator changed to Raşit Isaoglu on 2026-12-12 (team decision); see `contributions/Rasit_Isaoglu_2309015397_Rxd3.md` |
| Judge access: NIM model slug, NIM data use, API keys | NIM run done after the deadline (post-deadline addendum, 14 Dec 2026): `results/kappa_report.json`; Claude and Gemini access still open | `docs/open-items.md` items 2, 3, 5 |
| Human-label export: unblinding by exact text match (`scripts/human_blind_labels.py reconstruct`) after the key file could not be found, run by him tool-assisted (Claude), with his approval for the one identical-candidate row | Done (13 Dec 2026) | `evals/human_blind_labels.jsonl`, `results/human_blind_labels.sha256`, `results/human_blind_reconstruction.json`; `docs/decisions.md` (2026-12-13) |
| Final integration, fresh-clone QA & submission sign-off | Merged on `main` (`git log origin/main`, 14 Dec 2026), including the post-deadline judge addenda | Merged PRs #2, #6, #8, #9, #10, #11; `verify_submission.py --stage final` checks the 43 handoff files (38 under `outputs/translations/`, the 3 human-label files and the 2 judge files, 14 Dec 2026) |

## Attribution note: NTREX-128 commit `fe6929b`

The NTREX-128 work in `results/ntrex128/` is Raouf's (`afel6`). Commit `fe6929b` ("docs: add NTREX-128 benchmark results (n=1,997)", 10 Dec 2026, which reached `main` through PR #9, merge `a089e74`) shows the author `MDXFLAME23` because Raouf ran the benchmark and pushed the results from a borrowed RTX 5070 Ti laptop (host name `MOH` in `results/ntrex128/REPORT.md` and `MANIFEST.json`) that was signed in to the GitHub account `MDXFLAME23`. `MDXFLAME23` is not a member of this team and has no other commit on `main`. To correct the attribution, `772a034` reverts `fe6929b`, `a95d229` recommits the same change as `afel6` (its patch-id equals that of `fe6929b`), and `7f028b9` restores the later edits to those files. The tree after `7f028b9` is identical to the tree of `c3201bf`, so no file or result changes. History is not rewritten, because `fe6929b` is already on `main` and in the tag `submission-2026-12-13`; that commit therefore still shows `MDXFLAME23` as its author, and GitHub's contributor list may still show the account.
