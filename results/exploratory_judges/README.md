# Exploratory judges (chosen post hoc)

Everything here is exploratory: the judges were chosen post hoc, after the kimi run, on 14 December 2026. It is not the headline: the
reported judge result is the kimi run in `results/kappa_report.json`, and the council Fleiss' κ of
`experiments/PROTOCOL.md` §6 stays undefined. The files hold aggregates only (no text, no item ids) and are not in
`results/handoff_manifest.json`. Write-up, disclosures and limits: [`../third_judge_exploratory.md`](../third_judge_exploratory.md)
(section "Second exploratory judge").

| File | What it holds | Written by |
| --- | --- | --- |
| `minimax/kappa_report.json` | κ report of the complete three-round run `run_20261213T214517Z` (NVIDIA NIM `minimaxai/minimax-m3.1-flash`, prompt `v1-batch-terse`, the 100 human-labelled items): human-vs-LLM κ, swap κ, position-bias and review rates, label distributions, confusion matrices; FLORES+ devtest reported, diagnostics computed, not reported; `council_fleiss_kappa` `null` (one judge) | `scripts/06_compute_kappa.py` |
| `minimax/inter_judge_vs_kimi.json` | Round-1 Cohen's κ: minimax (run A) and the kimi run `run_20261213T192551Z` (run B), each against the human labels and against each other | `scripts/06c_inter_judge_kappa.py` |
| `minimax/inter_judge_vs_claude_blind.json` | Round-1 Cohen's κ: minimax (run A) and the blinded Claude run `run_r1` (run B), the same three comparisons | `scripts/06c_inter_judge_kappa.py` |
| `jev/kappa_report.json` | Late addendum (see below): κ report of the complete three-round run `run_20261214T074301Z` (TypeSafe AI Jev `jev-1.14.0`, frozen prompt `v1`, one item per call, the 100 human-labelled items), same contents as the minimax report | `scripts/06_compute_kappa.py` |
| `jev/run_metadata.json` | Run metadata of that run: UTC times, git commit, model the service reported per call, calls, failures, retries, workers, token totals, list-price cost, worst-case spend reserved, input and label hashes | manifest + gitignored usage log and spend ledger, aggregated (no ids, no text) |

## Late addendum: Jev (after the deadline)

Made on 2026-12-14 at 07:43:01–07:43:23 UTC (10:43 Istanbul time, UTC+3), after the 09:00 submission deadline, on
Raouf's instruction; it is not part of tag `submission-2026-12-14` (`df7f1c6`) and changes no headline number.
Jev is not a council member (`docs/open-items.md` item 12): alone it is a single-judge exploratory run, like kimi
and minimax. All 300 calls (100 items × 3 rounds) succeeded on the first attempt; every reply named model
`jev-1.14.0`; 248,561 input tokens, about USD 0.0104 at the list price. Jev used the frozen v1 prompt one item per
call, whereas kimi and minimax used the batched `v1-batch-terse`, so `scripts/06c_inter_judge_kappa.py` refuses an
inter-judge κ against them (prompts are never mixed within a κ); none was computed.

FLORES+ devtest, n = 60, human label vs. Jev (Cohen's κ, asymptotic 95% CI; REVIEW verdicts kept as disagreements,
no item excluded):

| Comparison | κ | 95% CI | Observed agreement |
| --- | --- | --- | --- |
| Final label (rounds 1+2, reference-free) | 0.2031 | 0.0268 to 0.3795 | 0.4333 |
| Round 3 (reference-aware) | 0.3176 | 0.1267 to 0.5085 | 0.55 |
| Swap consistency (round 1 vs. round 2) | 0.6141 | 0.4372 to 0.7911 | 0.7667 (14 of 60 changed, 10 of them DIRECT↔PIVOT flips) |

Jev's final labels on the 60: PIVOT 25, DIRECT 15, REVIEW 15, TIE 5 (the human gave 0 REVIEW). The diagnostics
stratum was computed but is not reported (team decision 2026-12-12). Reproduce (the run directory and the id-bearing
review queue and safe export stay under the git-ignored `outputs/judgments/`):

```bash
python scripts/05_run_judges.py --judges jev_judge --prompt-version v1 --workers 4 \
  --input outputs/judgments/judge_input_labelled_100.jsonl --output-dir outputs/judgments
python scripts/06_compute_kappa.py --judgments-dir outputs/judgments/run_20261214T074301Z \
  --expected-ids outputs/judgments/labelled_100.ids.jsonl --output results/exploratory_judges/jev/kappa_report.json \
  --review-queue $S/review_queue_jev.csv --safe-export $S/safe_jev.json --no-figures
```

## How they were made

From the repository root with `PYTHONPATH=src`. Run directories under `outputs/judgments/` stay git-ignored: they hold
FLORES+ text. `minimax.yaml` is a copy of `configs/judges.yaml` with only the NIM model set to
`minimaxai/minimax-m3.1-flash`.

```bash
# Run: first session (00:45 TST, stopped by the attempt script with 55 round-1 rows), then one resume (02:12 TST).
# The manifest records max_tokens 8192, so set CH2TR_NIM_MAX_TOKENS=8192 for both.
CH2TR_SDK_MAX_RETRIES=2 CH2TR_NIM_MAX_TOKENS=8192 python scripts/05_run_judges.py --config minimax.yaml \
  --judges nim_judge --prompt-version v1-batch-terse --batch-size 5 --workers 1 --max-rpm 12 \
  --input outputs/judgments/judge_input_labelled_100.jsonl --output-dir outputs/judgments
python scripts/05_run_judges.py --config minimax.yaml --judges nim_judge --prompt-version v1-batch-terse \
  --batch-size 5 --workers 1 --max-rpm 12 --input outputs/judgments/judge_input_labelled_100.jsonl \
  --resume outputs/judgments/run_20261213T214517Z

# κ: every output goes to a folder outside the repository (S), so the committed files that 06 and 06c write by
# default (the kimi run's results/kappa_report.json, review queue, safe export and figures, and
# results/kappa_inter_judge_exploratory.json) are not overwritten. Only the three JSON files above are copied back.
S=/path/outside/the/repository
python scripts/06_compute_kappa.py --judgments-dir outputs/judgments/run_20261213T214517Z \
  --output $S/kappa_report_minimax.json --review-queue $S/review_queue_minimax.csv \
  --safe-export $S/safe_minimax.json --figures-dir $S/figures
python scripts/06c_inter_judge_kappa.py --run-a outputs/judgments/run_20261213T214517Z \
  --run-b outputs/judgments/run_20261213T192551Z --round 1 --output $S/inter_minimax_vs_kimi.json
python scripts/06c_inter_judge_kappa.py --run-a outputs/judgments/run_20261213T214517Z \
  --run-b outputs/judgments/blind_judge_r1/run_r1 --round 1 --judge-b claude_blind_judge \
  --output $S/inter_minimax_vs_claude.json
cp $S/kappa_report_minimax.json results/exploratory_judges/minimax/kappa_report.json
cp $S/inter_minimax_vs_kimi.json results/exploratory_judges/minimax/inter_judge_vs_kimi.json
cp $S/inter_minimax_vs_claude.json results/exploratory_judges/minimax/inter_judge_vs_claude_blind.json
```

The review queue, safe export and figures of the minimax run are not committed.
