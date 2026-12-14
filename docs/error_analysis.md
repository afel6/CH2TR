# Error Analysis & MQM Taxonomy: CH2TR

This file defines the taxonomy and the contrast-case types. The current provisional annotation of the team diagnostics is summarised under [Current diagnostic review](#current-diagnostic-review).

## MQM Error Categories

The taxonomy has three top-level dimensions (item tags and counts: `analysis/mqm_error_table.md`):

### 1. Accuracy
- Semantic reversal (e.g., `把` disposal-marker agent/patient flip)
- Wrong word / lexical mistranslation
- Omission
- Addition / hallucination
- Wrong named entity (pinyin distortion, exonym error such as Beijing → Pekin)
- Wrong number / date (date-format reversal, missing locative suffix)
- Source copying (untranslated Chinese/English spans)

### 2. Fluency & Target Integrity
- Wrong target language
- Grammar / morphology (Turkish case, tense, evidential `-miş`, agreement)
- Word order (topic-comment flattening from English SVO pivot)

### 3. Pragmatics & Context
- Gender bias / pronoun mismatch (Turkish gender-neutral `o` / pro-drop)
- Ambiguity mismatch (e.g., `表` watch vs. table/meter)
- Context misunderstanding
- Register shift (formal `您` → informal `sen`, classifier/honorific `一位` loss)
- English-pivot information loss (evidentiality, aspect, honorifics lost in hop-1 English)

## Six Contrast Cases (`analysis/six_contrast_cases.md`)

1. **Direct wins**
2. **Pivot wins**
3. **Both fail**
4. **BLEU wrong** (lexical score disagrees with meaning/adequacy)
5. **Judge right** (LLM council catches subtle semantic/pragmatic failure)
6. **Judge wrong** (LLM council misses or misjudges a real error)

## Current diagnostic review

The [MQM table](../analysis/mqm_error_table.md) records a provisional primary tag for each of the 250 forward and 30 reverse beam-4 hypotheses in Omar’s diagnostics handoff. Each comparison starts with the phenomenon named in the diagnostic record. The table marks acceptable variation as preserved and contested readings as requiring bilingual review. Independent bilingual checks and an exhaustive annotation of every error span remain separate from these counts.

Pivot attribution compares the same item across the source, intermediate English and final hypothesis. If the first change is in English, it occurs at hop 1. If the English preserves the feature and the target output loses it, it occurs at hop 2. The attribution describes where the observed mismatch appears. It does not add a second count to the primary error.

The [Turkish spot check](../analysis/turkish_spot_check.md) records AI-assisted fluency and meaning judgments on 24 forward items. The [reference review queue](../analysis/diagnostic_reference_review.md) proposes 24 items for independent bilingual review. The [contrast cases](../analysis/six_contrast_cases.md) include four comparisons using current translation evidence and two candidates for later comparison with live judge results.

## Human Validation Limits

No team member reads Chinese. Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, labelled the 100 blind pairs as monolingual Turkish judgements (`evals/human_blind_labels.jsonl`); the separate hop-2 check against the intermediate English was not run; he is a team member, not an independent external annotator. Back-translation is used for triage **only**, never as an evaluation score. An outside native-speaker spot check (20–30 items) was planned to validate tool-drafted diagnostic items and ambiguous cases; it was not done before submission, so diagnostic-suite scores are not reported and the MQM review above stays provisional.
