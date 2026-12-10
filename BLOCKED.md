# BLOCKED — steps an agent must not do (each row names its owner)

**Stop rule (all agents, all contributors' tools):** if a step needs a token, gated-terms acceptance, an API key or
paid API calls, **stop**. Add it here (step, owner, what is needed, exact command for that owner), report, and wait.
Never ask for, paste, print or store a token or key. API keys live only in Raouf's local, gitignored `.env`.
Hugging Face gated terms and logins belong to the data owners, on their own accounts (item 4): never an agent, never Raouf.

Lead-specific scheduling blockers stay in `BLOCKERS.md`; this file is the stop list for gated, secret or paid steps.
Commands are for Windows PowerShell from the repo root with the project venv (`py -3.12 -m venv .venv`).

## Decided

| # | Decision | Recorded in | Enforced by |
|---|---|---|---|
| 1 | **Gemini and FLORES+: decided by Raouf, 2026-12-08.** No billed or paid Gemini project; Gemini runs on the free tier only. FLORES+ source and reference text is never sent to Gemini, on any tier. The Gemini judge sees only the team's own diagnostics (`diag_*`/`rev_*` items whose text is in `data/diagnostics/`). On FLORES+ devtest items the council is NIM + Claude: both must agree, a split is `REVIEW`. | `configs/judges.yaml` (`gemini_judge.data_use_decision`, `items: team_diagnostics_only`), `docs/decisions.md`, `experiments/PROTOCOL.md` v1.1 | `LiveGeminiJudge.flores_allowed = False` and `items_for_judge` (`src/ch2tr/judging/council.py`); live runs refuse if `items` changes; `tests/test_gemini_flores_guard.py` |

## Open

| # | Step | Owner | What is needed | Command for the owner | Unblocks |
|---|---|---|---|---|---|
| 2 | NIM judge slug | Raouf (holds the team key) | The current placeholder `deepseek-ai/deepseek-v3.2` is dead: build.nvidia.com showed its free endpoint as deprecated on 2026-12-10, and live runs refuse it. Also dead or ending: `deepseek-ai/deepseek-v4.1-flash`, `meta/muse-glimmer-30b` (deprecated) and `mistralai/mistral-large-4-1t-a52b` (shuts down 2026-12-15). Pick the replacement from the shortlist with the team key's live model list; non-Claude, non-Gemini family. | `$h=@{Authorization="Bearer $env:NVIDIA_API_KEY"}; (Invoke-RestMethod -Headers $h https://integrate.api.nvidia.com/v1/models).data.id` then set `nim_judge.model`, `slug_status: verified`, `slug_verified_on: <date>` | NIM live runs |
| 3 | NIM data use | Raouf | Check NVIDIA trial terms for data use before sending FLORES+ items. | Record `nim_judge.data_use_decision: "<decision>, Raouf, <date>"` in `configs/judges.yaml` | NIM live runs |
| 4a | FLORES+ gated access | Almutesim (Almutesim Alakili, `Sam-Ali23`, Data) | On his own Hugging Face account: accept the terms at https://huggingface.co/datasets/openlanguagedata/flores_plus, then log in on the machine that runs `01_prepare_flores.py`. Never an agent, never Raouf; the token is never shared, pasted or committed. | `.venv\Scripts\hf auth login` then `.venv\Scripts\python scripts\check_env.py --check-gated-hf` (`openlanguagedata/flores_plus` must say `accessible`) | `01_prepare_flores.py` |
| 4b | COMETKiwi gated access | Abdullah (Abdullah Gamal, `abdu3061`, Metrics) | On his own Hugging Face account: accept the terms at https://huggingface.co/Unbabel/wmt22-cometkiwi-da, then log in on the machine that runs `04_eval_metrics.py --with-comet`. Never an agent, never Raouf; the token is never shared, pasted or committed. | `.venv\Scripts\hf auth login` then `.venv\Scripts\python scripts\check_env.py --check-gated-hf` (`Unbabel/wmt22-cometkiwi-da` must say `accessible`) | COMETKiwi scoring |
| 5 | API keys | Raouf | `NVIDIA_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` (free-tier project; item 1) in the local `.env` (gitignored; never committed or pasted into a chat). | Edit `.env` locally, then the live 10-item check: `.venv\Scripts\python scripts\05_run_judges.py --dry-run` (NIM only) | Live dry run |
| 6 | Human labels before judges | Raouf | ≥ 50 blind labels exported and hash-locked **before** any full judge run; annotator never sees judge outputs. | `.venv\Scripts\python -c "from ch2tr.utils.hashing import sha256_file as h; open('results/human_blind_labels.sha256','w').write(h('evals/human_blind_labels.jsonl'))"` | Full judge run (paid Claude calls; Gemini on the free tier, team diagnostics only), started by Raouf only |
| 7 | Outside native check | Raouf (recruitment) | 20–30 items from a native Chinese–Turkish speaker, including the four seed questions (diag_06, diag_16, diag_26, diag_31; see `evals/README.md`). | — (recruitment) | Diagnostics stratum results |
| 8 | Diagnostics drafting model | Raouf | Which model drafted the 40 + 10 `drafted-by-agent-pattern` items (only Raouf knows the Antigravity setting used). | Replace `<not yet recorded>` in `data/README.md` with the model name | Gemini-judge self-preference check |
| 9 | GPU environment on the 5070 Ti | Raouf | Install and prove the pinned CUDA torch there (large downloads need Raouf's OK on that machine). The review asked for the cu128 index, but cu128 has no torch 2.14 wheel; `requirements/gpu.txt` pins the TURAS-proven `2.14.1+cu130`. If cu128 is required, the newest there is `2.11.0+cu128` (Raouf's call). | `py -3.12 -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements\gpu.txt`, `.venv\Scripts\python -m pip install --no-deps -e .`, `.venv\Scripts\python scripts\check_env.py --device cuda` (must exit 0 and list `sm_120`) | Phase 3 translation and COMET runs |
| 10 | Where the gated steps run | Team (not an agent) | Phase 3 was planned on Raouf's 5070 Ti, but Raouf does no Hugging Face login (item 4). Loading FLORES+ needs Almutesim's login and COMETKiwi needs Abdullah's, wherever those steps run (their own machines, or Colab/Kaggle on their accounts). FLORES+ text must not be re-hosted where crawlers can reach it. | — (team decision) | Phase 3 and COMETKiwi run plan |
