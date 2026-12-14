# CH2TR Project 4 presentation

**Monday 14 December 2026**

- [Editable PowerPoint](CH2TR_Presentation.pptx): five slides for the two-minute talk, with speaker notes; the BLEU chart is a native, editable chart, and every number comes from a committed result file.
- [Slide outline](SLIDE_OUTLINE.md): slide-by-slide content, timing, the source file of every number, and a method appendix.

## Course requirements

The Project 4 course announcement (not reproduced in this repository) requested three rounds of LLM judgements and direction-specific Cohen’s kappa against independent bilingual judgements. The deck (slide 3) describes the protocol and shows the κ between the human labels and the final label of the one judge that ran (NVIDIA NIM `moonshotai/kimi-k3.1-pro`, all three rounds; 0.275, 95% CI 0.10–0.45, n = 60, weak agreement; [`results/kappa_report.json`](../results/kappa_report.json)); the pre-registered council (Fleiss') κ is undefined with one judge. The human labels are Turkish-only, so that κ is a sanity check, not the bilingual comparison the announcement asks for. The [Turkish spot check](../analysis/turkish_spot_check.md) is AI-assisted. No independent bilingual calibration was carried out, and the 24 items queued for a bilingual reference review ([`analysis/diagnostic_reference_review.md`](../analysis/diagnostic_reference_review.md)) have not been reviewed.

The announcement also asks each group to add its language pair and dataset to the Project 4 course sheet before presenting. Our entry: Simplified Chinese ↔ Turkish; FLORES+ v5.0 devtest (headline) and NTREX-128 (second test set), with team-authored diagnostics for targeted checks.

Results are in [results/final/report.md](../results/final/report.md).
