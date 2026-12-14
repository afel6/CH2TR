# Gated steps: stop rule and recorded decisions

**Stop rule (all contributors and any tools they use):** if a step needs a token, gated-terms acceptance, an API key or
paid API calls, **stop**. Add it to the open items in [docs/open-items.md](docs/open-items.md) (step, owner, what is needed, exact command for that owner), report, and wait.
Never ask for, paste, print or store a token or key. API keys live only in Raouf's local, gitignored `.env`.
Hugging Face gated terms and logins belong to the data owners, on their own accounts (items 4a, 4b): not Raouf, and never through an automated tool.

This file holds the stop rule and the recorded decisions on gated, secret or paid steps; each row names its owner.

## Decided

| # | Decision | Recorded in | Enforced by |
|---|---|---|---|
| 1 | **Gemini and FLORES+: decided by Raouf, 2026-12-08.** No billed or paid Gemini project; Gemini runs on the free tier only. FLORES+ source and reference text is never sent to Gemini, on any tier. The Gemini judge sees only the team's own diagnostics (`diag_*`/`rev_*` items whose text is in `data/diagnostics/`). On FLORES+ devtest items the council is NIM + Claude: both must agree, a split is `REVIEW`. | `configs/judges.yaml` (`gemini_judge.data_use_decision`, `items: team_diagnostics_only`), `docs/decisions.md`, `experiments/PROTOCOL.md` v1.1 | `LiveGeminiJudge.flores_allowed = False` and `items_for_judge` (`src/ch2tr/judging/council.py`); live runs refuse if `items` changes; `tests/test_gemini_flores_guard.py` |
| 4a | **FLORES+ data prepared, 2026-12-10.** The frozen split ids, `data/splits/split_manifest.json` and the leakage audit (audit 1.1, `ZERO_OVERLAP_VERIFIED`, 2026-12-10) are committed (PR #5, Almutesim, merged 2026-12-10). Gated logins stay with the data owner, on their own account. | `data/splits/`, `data/leakage_audit.json` | `scripts/verify_submission.py --stage final` (needs `ZERO_OVERLAP_VERIFIED`) |
| 4b | **COMETKiwi scoring done (Abdullah).** The METEOR, COMETKiwi and COMET-DA values in `results/final/report.md` come from Abdullah's run; their BLEU, chrF++ and n were checked against Omar's files on 2026-12-12. His results file came in PR #18 and is now `results/comet_meteor/flores_all_systems_comet_meteor.csv` (scored outside the run pipeline, not hash-locked, no CIs). | `results/final/report.md` (Sources), `results/comet_meteor/README.md` | — |
| 6 | **Human labels exported and locked, 2026-12-13.** Raşit Isaoglu (`Rxd3`) labelled all 100 blind pairs. The key file could not be found, so on Raouf's instruction the A/B mapping was rebuilt by exact text match (`scripts/human_blind_labels.py reconstruct`), and the 100 labels were exported and hash-locked before any judge run. A single-judge NIM run finished all three rounds at 00:13:44 TST on 14 December (`docs/decisions.md`, 2026-12-14); the council run still needs the open items in [docs/open-items.md](docs/open-items.md). | `evals/human_blind_labels.jsonl`, `results/human_blind_labels.sha256`, `results/human_blind_reconstruction.json`, `docs/decisions.md` (2026-12-13) | The judge runner's lock check (50 ≤ labels ≤ 100, contract fields, lock hash; `docs/judging.md` §8); `verify_submission.py --stage final` (handoff hashes) |
| 8 | **Not recorded.** The model that drafted the 40 + 9 drafted diagnostic items (`data/README.md`: 40 primary, 9 reverse; the other 11 are seeds) was not logged, so the Gemini self-preference check is not possible; diagnostic-suite results are not reported (12 Dec decision). | `data/README.md` | — |
| 9 | **Superseded.** The 5070 Ti install is not needed: Phase 3 ran on Omar's RTX 3060 (`sm_86`) with the `requirements/gpu.txt` pin `torch 2.14.1+cu130`, as every committed run manifest records (runs dated 2026-12-09 to 2026-12-11 UTC). | `outputs/translations/<system>/<split>/<beam>/run-manifest.json` (`environment`) | — |
| 10 | **Decided: Phase 3 ran on Omar's machine.** FLORES+ reached it through Almutesim's private handoff, checked against the frozen split metadata of PR #5 (`docs/MEMBER3_TRANSLATION_RESULTS.md`); COMETKiwi was scored by Abdullah (item 4b). FLORES+ text is not re-hosted. | `docs/MEMBER3_TRANSLATION_RESULTS.md`, run manifests | — |
| 11 (a, b) | **Jev data use and model pin: decided 2026-12-11, delegated by Raouf.** (a) TypeSafe Jev may see FLORES+ items solely for judging, on the same basis as the NIM judge. (b) Model pinned to `jev-1.14.0` (the alias `jev-latest` resolved to it in a live smoke test on 2026-12-11; every call of the 2026-12-14 post-deadline run reported it). Council membership stays open (`docs/open-items.md` item 12). | `configs/judges.yaml` (`jev_judge`), `docs/decisions.md` (2026-12-11, 2026-12-14) | `live_judge_blockers`, `live_authorization_blockers`, `jev_blockers`; `scripts/05_run_judges.py` builds Jev only when named |

## Open

Open items (2, 3, 5, 7, 11–15) moved on 2026-12-13 to [docs/open-items.md](docs/open-items.md) with the same numbers.
