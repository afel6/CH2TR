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
