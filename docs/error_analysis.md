Template only: not populated in this submission.

# Error Analysis & MQM Taxonomy: CH2TR

This file defines the taxonomy and the contrast-case types. No item has been annotated with them, so no MQM error counts or contrast cases are reported in this submission.

## MQM Error Categories

The taxonomy has three top-level dimensions (template: `analysis/mqm_error_table.md`):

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

## Human Validation Limits

No team member reads Chinese. Raşit Isaoglu (`Rxd3`), the team's linguistics lead and a native Turkish speaker, performs hop-2 validation (intermediate English → Turkish) and monolingual Turkish fluency/adequacy evaluation (`evals/human_blind_labels.jsonl`); he is a team member, not an independent external annotator. Back-translation is used for triage **only**, never as an evaluation score. An outside native-speaker spot check (20–30 items) was planned to validate agent-drafted diagnostic items and ambiguous cases; it was not done before submission, so diagnostic-suite results are not reported.
