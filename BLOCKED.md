# BLOCKED — steps only Raouf (`afel6`) can do

**Stop rule (all agents, all contributors' tools):** if a step needs a token, gated-terms acceptance, an API key or
paid API calls, **stop**. Add it here (step, what is needed, exact command for Raouf), report, and wait. Never ask for,
paste, print or store a token or key; keys live only in Raouf's local, gitignored `.env`.

Lead-specific scheduling blockers stay in `BLOCKERS.md`; this file is the stop list for gated, secret or paid steps.
Commands are for Windows PowerShell from the repo root with the project venv (`py -3.12 -m venv .venv`).

| # | Step | What is needed | Command for Raouf | Unblocks |
|---|---|---|---|---|
| 1 | Gemini judge and FLORES+ | **Decision (Raouf's):** run Gemini on a billed project (paid tier does not use prompts for training), or keep FLORES+ items away from Gemini. Not decided by any agent. | Record it in `configs/judges.yaml` → `gemini_judge.data_use_decision: "<decision>, Raouf, <date>"`. If billed, put that project's key in `.env` as `GEMINI_API_KEY`. | Gemini live runs (`05_run_judges.py` refuses until set) |
| 2 | NIM judge slug | Live model list with the team key; pick a non-Claude, non-Gemini family. | `$h=@{Authorization="Bearer $env:NVIDIA_API_KEY"}; (Invoke-RestMethod -Headers $h https://integrate.api.nvidia.com/v1/models).data.id` then set `nim_judge.model`, `slug_status: verified`, `slug_verified_on: <date>` | NIM live runs |
| 3 | NIM data use | Check NVIDIA trial terms for data use before sending FLORES+ items. | Record `nim_judge.data_use_decision: "<decision>, Raouf, <date>"` in `configs/judges.yaml` | NIM live runs |
| 4 | Hugging Face gated access | Accept terms in the browser for `openlanguagedata/flores_plus` and `Unbabel/wmt22-cometkiwi-da`, then log in. | `.venv\Scripts\hf auth login` then `.venv\Scripts\python scripts\check_env.py --check-gated-hf` (both repos must say `accessible`) | `01_prepare_flores.py`, COMETKiwi |
| 5 | API keys | `NVIDIA_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` in the local `.env` (gitignored; never committed or pasted into a chat). | Edit `.env` locally, then the live 10-item check: `.venv\Scripts\python scripts\05_run_judges.py --dry-run` (NIM only) | Live dry run |
| 6 | Human labels before judges | ≥ 50 blind labels exported and hash-locked **before** any full judge run; annotator never sees judge outputs. | `.venv\Scripts\python -c "from ch2tr.utils.hashing import sha256_file as h; open('results/human_blind_labels.sha256','w').write(h('evals/human_blind_labels.jsonl'))"` | Full judge run (paid Claude + Gemini calls), started by Raouf only |
| 7 | Outside native check | 20–30 items from a native Chinese–Turkish speaker, including the four seed questions (diag_06, diag_16, diag_26, diag_31; see `evals/README.md`). | — (recruitment) | Diagnostics stratum results |
| 8 | Diagnostics drafting model | Which model drafted the 40 + 10 `drafted-by-agent-pattern` items (only Raouf knows the Antigravity setting used). | Replace `<not yet recorded>` in `data/README.md` with the model name | Gemini-judge self-preference check |
| 9 | GPU environment on the 5070 Ti | Install and prove the pinned CUDA torch there (large downloads need Raouf's OK on that machine). The review asked for the cu128 index, but cu128 has no torch 2.14 wheel; `requirements/gpu.txt` pins the TURAS-proven `2.14.1+cu130`. If cu128 is required, the newest there is `2.11.0+cu128` (Raouf's call). | `py -3.12 -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements\gpu.txt`, `.venv\Scripts\python -m pip install --no-deps -e .`, `.venv\Scripts\python scripts\check_env.py --device cuda` (must exit 0 and list `sm_120`) | Phase 3 translation and COMET runs |
