# Open items

Each row is a step that needs gated access, a secret, paid calls or an outside person before it can go ahead. The owner named in the row decides it and records the decision where the row says (usually `configs/judges.yaml`, with a dated entry in [decisions.md](decisions.md)). The stop rule and the decided items (1, 4a, 4b, 6, 8, 9, 10) stay in [BLOCKED.md](../BLOCKED.md); these items moved here from that file on 2026-12-13 with the same numbers, so code and documents that cite "`BLOCKED.md` item N" refer to the same item. Commands are for Windows PowerShell from the repo root with the project venv (`py -3.12 -m venv .venv`).

| # | Step | Owner | What is needed | Command for the owner | Unblocks |
|---|---|---|---|---|---|
| 2 | NIM judge slug: set 2026-12-13, live reconfirmation pending | Raouf (holds the team key) | The old placeholder `deepseek-ai/deepseek-v3.2` is dead: build.nvidia.com showed its free endpoint as deprecated on 2026-12-10, and live runs refuse it. Also dead or ending: `deepseek-ai/deepseek-v4.1-flash`, `meta/muse-glimmer-30b` (deprecated) and `mistralai/mistral-large-4-1t-a52b` (shuts down 2026-12-15). On 2026-12-13 `configs/judges.yaml` was set to `moonshotai/kimi-k3.1-pro`, rank 1 of the team shortlist, which the public catalogue `GET /v1/models` listed that day. It still needs one keyed call; if that fails, use rank 2 `thinkingmachines/inkling-2-small`. | The first `--dry-run` below is the keyed check. To list the models the team key sees: `$h=@{Authorization="Bearer $env:NVIDIA_API_KEY"}; (Invoke-RestMethod -Headers $h https://integrate.api.nvidia.com/v1/models).data.id` | NIM live runs |
| 3 | NIM data use | Raouf | `data_use_decision` is recorded (`d3c616a`, Raouf, 2026-12-13). Still open: the key's access tier, after checking the NVIDIA API trial terms if the key is a trial key (Mohamed, 2026-12-10: `free`/`unknown` blocks FLORES+; `src/ch2tr/judging/provenance.py` refuses every NIM call, dry run included, until it is set). | Set `nim_judge.access_tier: paid \| trial_terms_reviewed \| institutional` in `configs/judges.yaml` | NIM live runs |
| 5 | API keys | Raouf | `NVIDIA_API_KEY` is present in the main checkout's local `.env` (presence-only check by `scripts/check_judge_readiness.py`, 2026-12-13; no value read). `ANTHROPIC_API_KEY` and `GEMINI_API_KEY` are missing; the NIM-only run (`--judges nim_judge`) does not need them. The file is gitignored; never commit or paste a key. | Edit `.env` locally, then the live 10-item check: `.venv\Scripts\python scripts\05_run_judges.py --dry-run` (NIM only). Its precondition, Raşit's label lock `results/human_blind_labels.sha256`, is committed (`BLOCKED.md` item 6, 13 Dec 2026), so no judge output predates the labels. Pending: run by Raouf after submission. | Live dry run |
| 7 | Outside native check | Raouf (recruitment) | 20–30 items from a native Chinese–Turkish speaker, including the four seed questions (diag_06, diag_16, diag_26, diag_31; see `evals/README.md`). | — (recruitment) | Diagnostics stratum results |
| 11 | Claude API access arrangement | Raouf | A Claude (or ChatGPT) subscription does not include API credits. Record who pays, which key, the tier, and the FLORES+ data-use decision before any paid call. | In `configs/judges.yaml`: `claude_judge.access_arrangement: "<arrangement>, approved by Raouf, <YYYY-MM-DD>"`, `claude_judge.access_tier`, `claude_judge.data_use_decision` | Claude live runs |
| 12 | Jev (TypeSafe AI) bonus judge: not part of this submission | Raouf (access), Mohamed (implementation) | Optional, never part of the council; `src/ch2tr/judging/jev.py` is a disabled guard with no request code. Official API documentation and access, shared privately (never in a group chat); key only in the local `.env` as `TYPESAFE_API_KEY` (the key name in `configs/judges.yaml` since 2026-12-13). Without them Jev stays disabled; it is optional and never replaces NIM or Claude. | Fill `judges.jev_judge` (`api_contract`, `endpoint`, `model`, `max_cost_per_call_usd`, `budget_usd` ≤ 5, `authorized_by`), then Mohamed implements `JevJudge.judge` from the contract | Supplementary Jev results |
| 13 | Prompt v2 approval (PROTOCOL v1.2 proposal) | Raouf | Approve or reject Mohamed's v2 prompts (`docs/judging.md` §3). Not needed for the zh→tr NIM run: `--prompt-version v1` runs the frozen v1 prompts without editing the config (`d3c616a`); tr→zh needs v2. | `prompt_v2_approval: "<approved>, Raouf, <YYYY-MM-DD>"` or `prompt_version: v1` in `configs/judges.yaml` | Any live run on the shipped config |
| 14 | Candidate provenance for Gemini | Omar (local prediction files), Raouf (run) | A live Gemini judge only sees diagnostics whose candidates are hypotheses from verified translation runs. The machine that runs the judges needs Omar's diagnostics `predictions.jsonl` files matching their committed `run-manifest.json` hashes. | `python scripts/05_run_judges.py --input <paired> --candidate-manifests "outputs/translations/*/diagnostics_primary_50/beam4/run-manifest.json"` | Gemini live runs |
| 15 | Judged system pair | Raouf | The frozen protocol lists five systems (§2) but not which direct/pivot pair the judges compare (§6 only says A = Direct, B = Pivot). Record it; Mohamed does not choose. | Set `judge_pair.zh-tr.direct`, `.pivot`, `.num_beams` (protocol §4: 4) and `.decision: "<pair>, Raouf, <YYYY-MM-DD>"` in `configs/judges.yaml` (and `tr-zh` if the reverse run is wanted), then `.venv\Scripts\python scripts\build_judge_pairs.py --direct-manifests <...> --pivot-manifests <...>` (`docs/JUDGE_RUNBOOK.md`) | Judge input, full judge run |

## Judge run and κ: exact next steps (owner Raouf)

These steps close items 2, 3 and 5 (the NIM judge items) together with items 13 and 15, and produce the κ report. No live judge run exists yet, so no κ is reported in this submission.

```powershell
# Run in a plain PowerShell window from the repo root (no *_BASE_URL variables set). 05 reads NVIDIA_API_KEY from the
# git-ignored .env in the folder it runs from, so that file must sit in this checkout.
# 0. configs/judges.yaml (then commit): nim_judge.model is already moonshotai/kimi-k3.1-pro (item 2). Still to record:
#    access_tier: paid | trial_terms_reviewed | institutional;
#    (no prompt decision needed: --prompt-version v1 below runs the frozen protocol prompts; data_use_decision is recorded).
# 1. Judge input outputs\judgments\paired_test_300.jsonl (300 items, git-ignored). Either download the team Drive copy
#    (paired_test_300.jsonl, 162,347 bytes) to that path, or rebuild it where the prediction files exist (needs judge_pair
#    recorded first: direct nllb_direct, pivot nllb_pivot, num_beams 4, decision "<pair>, Raouf, <YYYY-MM-DD>"):
.venv\Scripts\python scripts\build_judge_pairs.py --direct-manifests outputs\translations\nllb_direct\test_300\beam4\run-manifest.json --pivot-manifests outputs\translations\nllb_pivot\test_300\beam4\run-manifest.json
#    Either way, its SHA-256 must equal paired_sha256 in results\human_blind_reconstruction.json:
(Get-FileHash outputs\judgments\paired_test_300.jsonl -Algorithm SHA256).Hash.ToLower()
# 2. Dry run (10 items, never reported), then the full run (rounds 1, 2 and 3 on every item):
.venv\Scripts\python scripts\05_run_judges.py --dry-run --judges nim_judge --prompt-version v1
.venv\Scripts\python scripts\05_run_judges.py --judges nim_judge --prompt-version v1
# 3. κ report and text-free safe export:
.venv\Scripts\python scripts\06_compute_kappa.py --judgments-dir outputs\judgments\run_<UTC> --expected-ids data\splits\test_300.ids.jsonl
# 4. Add results\kappa_report.json and results\judgments_safe\<run_id>.json to results\handoff_manifest.json, run
#    scripts\verify_submission.py --stage final, and commit only results\ and figures\judging\.
```

- **One judge, not a council.** With `--judges nim_judge` the result is a swap-consistent single-judge verdict, not a council: `experiments/PROTOCOL.md` §6 asks for NIM and Claude to agree on FLORES+ items. If the run is made this way, record the deviation in a dated entry in [decisions.md](decisions.md) and call the result a single LLM judge in the report.
- **All 300 items.** The run covers all 300 judge-input items, because `scripts/06_compute_kappa.py` checks that every human-label id is a run item; the human-vs-judge κ uses the 60 devtest pairs (n = 60).
- **Why the Drive copy.** `data/raw/test_300.jsonl` and the two prediction files are not on the integration laptop, so the build step cannot run there. On 2026-12-13 the Drive copy could not be fetched without Raouf's Google sign-in, so its hash was not yet checked.
