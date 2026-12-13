# CH2TR Project 4 presentation

**Monday, 14 December 2026**

- [Editable PowerPoint](CH2TR_Presentation.pptx): five slides for the two-minute talk, with speaker notes and native, editable charts built from the committed result files.
- [Two-minute speaker script](SPEAKER_SCRIPT.md) and [slide outline](SLIDE_OUTLINE.md).
- [MQM review and hop attribution](../analysis/mqm_error_table.md) for all forward and reverse beam-4 diagnostics, and the [24-item Turkish spot check](../analysis/turkish_spot_check.md).
- [Worked contrast cases](../analysis/six_contrast_cases.md) and [independent bilingual review queue](../analysis/diagnostic_reference_review.md).

## Course requirements still awaiting evidence

The Project 4 course announcement (not reproduced in this repository) requested three rounds of LLM judgements and direction-specific Cohen’s kappa against independent bilingual judgements. The deck (slide 3) reports the post-deadline single-judge NIM run (three rounds, human-vs-judge κ = 0.275 on 60 FLORES+ devtest pairs, weak agreement; Turkish-only sanity check, not bilingual calibration) and notes that council Fleiss’ κ cannot be computed with one judge. The Turkish spot check is AI-assisted. Independent bilingual calibration and reference review still require reviewer evidence.

The announcement also asks each group to add its language pair and dataset to the Project 4 course sheet before presenting. Our entry: Simplified Chinese ↔ Turkish; FLORES+ v5.0 devtest (headline) and NTREX-128 (second test set), with team-authored diagnostics for targeted checks.

Results are in [results/final/report.md](../results/final/report.md).
