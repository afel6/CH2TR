# CH2TR Project 4 presentation

**Monday, 14 December 2026**

- [Editable PowerPoint](CH2TR_Presentation.pptx): five slides for the two-minute talk, with speaker notes and native, editable charts built from the committed result files.
- [Two-minute speaker script](SPEAKER_SCRIPT.md) and [slide outline](SLIDE_OUTLINE.md).
- [Study guide](STUDY_GUIDE.md): who owns what, and the talk slide by slide with every number and its source.
- [One-page cheat sheet](CHEAT_SHEET.md): headline numbers, κ with its caveats, seeds, sizes and licences.
- [Questions a professor may ask](PROFESSOR_QA.md): short and longer answers with sources, and the open gaps.
- [MQM review and hop attribution](../analysis/mqm_error_table.md) for all forward and reverse beam-4 diagnostics, and the [24-item Turkish spot check](../analysis/turkish_spot_check.md).
- [Worked contrast cases](../analysis/six_contrast_cases.md) and [independent bilingual review queue](../analysis/diagnostic_reference_review.md).

## Course requirements still awaiting evidence

The Project 4 course announcement (not reproduced in this repository) requested three rounds of LLM judgements and direction-specific Cohen’s kappa against independent bilingual judgements. The deck (slide 3) describes the protocol and shows the κ between the human labels and the final label of the one judge that ran, all three rounds, after the deadline (0.275, n = 60, weak agreement; [`results/kappa_report.json`](../results/kappa_report.json)); the pre-registered council (Fleiss') κ could not be computed with one judge. The human labels are Turkish-only, so that κ is a sanity check, not the bilingual comparison the announcement asks for. The Turkish spot check is AI-assisted. Independent bilingual calibration and reference review still require reviewer evidence.

The announcement also asks each group to add its language pair and dataset to the Project 4 course sheet before presenting. Our entry: Simplified Chinese ↔ Turkish; FLORES+ v5.0 devtest (headline) and NTREX-128 (second test set), with team-authored diagnostics for targeted checks.

Results are in [results/final/report.md](../results/final/report.md).
