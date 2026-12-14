# CH2TR Team Tasks & Schedule

Project 4 — Final presentation: **Monday 14 December 2026**.  
Research question: **Direct translation (`zh → tr`) vs. English-pivot translation (`zh → en → tr`)** on quality, meaning preservation, linguistic errors, and overall performance. English is never source or final target.

## Team Roles

| # | Role | Person | GitHub Login | Owned Paths |
|---|---|---|---|---|
| 1 | Lead, Integration & QA | Raouf (Abdalraouf Alkabir) | `afel6` | Root docs, `scripts/verify_submission.py`, `scripts/check_env.py`, `.github/`, `configs/`, integration & PR review |
| 2 | Data Engineer | Almutesim Alakili | `Sam-Ali23` | `src/ch2tr/data/`, `scripts/01_prepare_flores.py`, `data/splits/`, `data/leakage_audit.json`, `docs/dataset.md`, `configs/datasets/` |
| 3 | Translation Pipelines Engineer | Omar Alzyod | `Devinci101` | `src/ch2tr/translation/`, `scripts/02_run_nllb.py`, `scripts/03_run_opus_pivot.py`, `configs/decoding/`, `outputs/translations/*/run-manifest.json` |
| 4 | Metrics Engineer | Abdullah Gamal | `abdu3061` | `src/ch2tr/evaluation/`, `scripts/04_eval_metrics.py`, `scripts/07_make_plots.py`, `configs/evaluation/`, `results/metrics_summary.csv` (not generated), `figures/`, `docs/evaluation.md` |
| 5 | Judge Engineer | Mohamed Kamaleldin Eliwa | `mokamaleldin` | `src/ch2tr/judging/`, `src/ch2tr/schemas/`, `scripts/05_run_judges.py`, `scripts/06_compute_kappa.py`, `configs/judges.yaml`, `results/kappa_report.json` |
| 6 | Linguistics & Presentation Lead | Raşit Isaoglu | `Rxd3` | `data/diagnostics/`, `analysis/mqm_error_table.md`, `analysis/six_contrast_cases.md`, `docs/error_analysis.md`, `presentation/`, hop-2 & monolingual Turkish blind annotation (`evals/human_blind_labels.jsonl`; since 2026-12-12) |

## Execution Phases

| Phase | Milestone | Primary Owner(s) | Key Deliverables & Exit Gate |
|---|---|---|---|
| Phase 0 | Repo Scaffold | Raouf (`afel6`) | Repo layout, licences, CI, docs skeletons, `verify_submission.py` passing on scaffold |
| Phase 1 | Verified Configs | Raouf (`afel6`), Omar (`Devinci101`), Mohamed (`mokamaleldin`) | `configs/models.yaml`, `configs/judges.yaml`, `configs/datasets/`, `configs/evaluation/` with HF IDs verified for `configs/models.yaml` (judge IDs are checked against the provider list endpoints, under the stop rule) and `cmn_Hans` separation |
| Phase 2 | Data Prep & Diagnostics | Almutesim (`Sam-Ali23`), Raşit (`Rxd3`) | Almutesim accepts the FLORES+ gated terms and runs `hf auth login` on his own account (`BLOCKED.md` item 4a; not Raouf, and never through an automated tool); `01_prepare_flores.py`, verified 997/1,012 splits, `test_300.jsonl`, zero-overlap `data/leakage_audit.json`, 50 primary + 10 reverse diagnostics |
| Phase 3 | Translation Runs (RTX 3060 GPU) | Omar (`Devinci101`) | NLLB-600M direct + pivot, M2M100-418M direct + pivot, OPUS-MT pivot, reverse (`tr → zh`), greedy vs beam=4, intermediate English saved |
| Phase 4 | Automatic Metrics & Judge Council | Abdullah (`abdu3061`), Mohamed (`mokamaleldin`) | Abdullah accepts the COMETKiwi gated terms and runs `hf auth login` on his own account (`BLOCKED.md` item 4b; not Raouf, and never through an automated tool); sacreBLEU (13a / `--tokenize zh`), chrF++, METEOR, COMET-da, COMETKiwi, paired bootstrap CIs, Rounds 1–3 judge JSONLs. **Frozen exit criterion:** `.venv\Scripts\python scripts\05_run_judges.py --dry-run --mock` passes offline (10 items, schema check, no keys). **Separate gated step (Raouf, `docs/open-items.md` items 2, 3, 5):** live 10-item `--dry-run` (only after `results/human_blind_labels.sha256` is on main) once keys are in the local `.env` and the NIM slug/data-use fields are recorded; the full live run only after ≥ 50 locked human labels. **Status (14 Dec 2026):** the 100 human labels are locked; the live judge run was made as a post-deadline addendum: NIM alone (Claude and Gemini not run) judged the 100 human-labelled items in all three rounds, finishing after the deadline (00:13:44 TST, 14 Dec 2026). |
| Phase 5 | Kappa, Human Validation, Plots & Verifier | Mohamed (`mokamaleldin`), Abdullah (`abdu3061`), Raşit (`Rxd3`, blind annotator), Raouf (`afel6`) | Swap-remapped Cohen's κ, Fleiss' κ, `evals/human_blind_labels.jsonl` (≥ 50 blind labels on Turkish fluency + hop-2 EN→TR adequacy by Raşit Isaoglu, the team's linguistics lead and a native Turkish speaker — a team member, not an independent external annotator; exported and hash-locked **before** the full Phase 4 judge run; the annotator never sees judge outputs), plots in `figures/`, `verify_submission.py --stage final`. **Status (14 Dec 2026):** human labels done: all 100 blind pairs labelled, exported and hash-locked (A/B mapping rebuilt by exact text match, `evals/README.md`; no separate hop-2 pass, so the verdicts are monolingual Turkish); live NIM judge (Raouf): all three rounds, finished after the 23:00 deadline (post-deadline addendum); human-vs-LLM κ = 0.2749 (n = 60, warning band) in `results/kappa_report.json`; council Fleiss' κ not computable (one judge); Turkish-only labels, so the κ is a sanity check. |
| Phase 6 | Error Analysis, Report & Presentation | Raşit (`Rxd3`), Raouf (`afel6`), All | MQM error table, 6 contrast cases, final report, five-slide deck + speaker script, fresh-clone check |
