# MQM error analysis

This provisional, AI-assisted diagnostic review covers all 250 forward and 30 reverse beam-4 hypotheses from Omar’s 10 December handoff. It records one primary MQM tag per flagged hypothesis, using the phenomenon named in the item as the starting point. **P** means the recorded feature was preserved even if another part of the sentence needs work. **Q** means the feature or reference needs bilingual adjudication. The tallies describe this review pass on team-authored diagnostics. Each primary hypothesis has exactly one entry. Reverse results use a separate denominator and Chinese reference. The review did not pool diagnostics with FLORES+ or NTREX-128.

## Forward diagnostic counts

Each system has 50 items. A zero means the category was not selected as the primary tag on this pass. These counts are from a focused review rather than an exhaustive count of translation errors.

| Primary tag | NLLB direct | NLLB pivot | M2M100 direct | M2M100 pivot | OPUS pivot |
| --- | --- | --- | --- | --- | --- |
| Semantic reversal / participant role | 3 | 1 | 2 | 5 | 1 |
| Wrong word | 5 | 7 | 8 | 8 | 3 |
| Omission | 5 | 3 | 4 | 4 | 2 |
| Addition | 0 | 0 | 0 | 0 | 0 |
| Wrong named entity | 3 | 2 | 2 | 3 | 3 |
| Wrong number / date | 0 | 0 | 0 | 0 | 0 |
| Source copying | 0 | 0 | 0 | 0 | 0 |
| Wrong target language | 0 | 0 | 0 | 0 | 0 |
| Grammar / morphology | 0 | 1 | 3 | 2 | 2 |
| Word order | 0 | 0 | 0 | 0 | 0 |
| Gender / coreference | 1 | 1 | 1 | 1 | 0 |
| Ambiguity mismatch | 7 | 6 | 7 | 8 | 5 |
| Context misunderstanding | 2 | 2 | 2 | 3 | 0 |
| Register shift | 0 | 0 | 0 | 0 | 0 |
| Preserved | 18 | 21 | 15 | 11 | 30 |
| Needs bilingual review | 6 | 6 | 6 | 5 | 4 |

## Reverse diagnostic counts

Each system has 10 items. Gender additions are tracked against the gender-neutral Turkish source, including cases where the Chinese reference supplies a gendered pronoun.

| Primary tag | NLLB direct | NLLB pivot | OPUS pivot |
| --- | --- | --- | --- |
| Wrong word | 1 | 2 | 1 |
| Omission | 1 | 0 | 0 |
| Gender / coreference | 3 | 3 | 3 |
| Register shift | 1 | 3 | 2 |
| Preserved | 3 | 2 | 3 |
| Needs bilingual review | 1 | 0 | 1 |

## Forward item notes

| Item | NLLB direct | NLLB pivot | M2M100 direct | M2M100 pivot | OPUS pivot | Review note |
| --- | --- | --- | --- | --- | --- | --- |
| `diag_01` | P | P | Q | Q | P | All five keep a lending event in Turkish. The M2M100 pair pluralizes the painting, and the M2M100 pivot English uses “borrowed … to”. |
| `diag_02` | S | P | P | P | P | NLLB direct changes the handoff into an ill-formed review by the company. |
| `diag_03` | L | L | L | L | L | The intended action is leaving the key in safekeeping. The outputs instead describe sending or placing it. |
| `diag_04` | S | S | O | S | P | The teacher returns a report for the student to revise. Several routes change or omit the revision relationship. |
| `diag_05` | P | L | P | P | P | NLLB pivot replaces the recipient “editor” with “publication” after preserving “editor” in English. |
| `diag_06` | Q | Q | Q | Q | Q | Ask whether 老教授 indicates age, seniority or respect here. “Eski profesör” can imply a former professor. |
| `diag_07` | O | P | O | O | P | The high-status guests become plain people or guests in three routes. |
| `diag_08` | Q | Q | L | L | Q | M2M100 renders the surgeon as an operation. Confirm how much explicit respect is required when the role survives. |
| `diag_09` | S | P | S | S | P | Three routes invite a speech or attach the invitation to a speech. The NLLB and OPUS pivots keep the writer as invitee. |
| `diag_10` | X | P | L | L | P | NLLB direct drops the retired principal and the core public-service proposition. Both NLLB and OPUS pivot keep them. |
| `diag_11` | P | P | P | P | P | Each Turkish output keeps the doctor as the participant without adding a gendered role noun. Several change the setting. |
| `diag_12` | Q | Q | Q | Q | Q | The Turkish reference joins the actions under one subject. The identity of the dose-checker needs bilingual review. |
| `diag_13` | P | P | P | P | P | All retain the engineer as the subject of both actions without explicit gender marking in Turkish. |
| `diag_14` | K | K | K | K | P | Four outputs change the pilot’s calm voice into silence or misassign possession. OPUS keeps the voice but changes the greeting. |
| `diag_15` | P | P | P | P | P | All keep the lawyer as participant without changing gender in Turkish. NLLB alters the nod in both routes. |
| `diag_16` | P | P | P | S | P | M2M100 pivot changes unspecified hearsay into a statement by the person who resigned. |
| `diag_17` | P | P | X | X | P | Both M2M100 routes replace the early Ming period with a time of day. |
| `diag_18` | P | P | O | O | P | Both M2M100 routes drop the inference cue. The other routes express inference lexically or morphologically. |
| `diag_19` | P | P | Q | S | P | NLLB keeps explicit attribution despite awkward bookstore wording. M2M100 pivot changes who closed the shop. |
| `diag_20` | L | P | P | P | P | NLLB direct adds a pretense interpretation through “davranıyor.” The other routes preserve uncertainty. |
| `diag_21` | P | X | G | L | P | NLLB pivot turns an already finished reading into an ongoing activity. M2M100 direct breaks the subject–object relation. |
| `diag_22` | P | O | P | O | P | NLLB and M2M100 pivots drop the first-person plural actor. |
| `diag_23` | O | O | G | G | G | Two routes turn the statement into a fragment. The other outputs have malformed subject/object or agreement. |
| `diag_24` | E | E | E | E | E | All replace the finance department with the Ministry of Finance. |
| `diag_25` | O | G | L | X | G | The routes lose the mountain road, the main assertion, or the grammatical relation between road and travelers. |
| `diag_26` | Q | Q | Q | Q | Q | All literal outputs are suspect. Confirm the intended idiom and replace the questionable Turkish gloss only through adjudication. |
| `diag_27` | B | B | B | B | B | All retain snake imagery and fail to clearly convey that unnecessary embellishment made the result worse. |
| `diag_28` | O | O | P | P | P | NLLB omits the successful outcome in both routes. The other routes keep cooperation and overcoming the difficulty or its purpose. |
| `diag_29` | B | B | B | B | P | Four routes misread abandoning an undertaking halfway. OPUS keeps the abandonment and persistence contrast despite awkward Turkish. |
| `diag_30` | P | L | P | P | P | NLLB pivot labels the addressee a contradiction. Most routes keep some self-contradiction meaning but dilute the following clause. |
| `diag_31` | B | B | B | B | P | Four routes select a painting or table. OPUS keeps the watch and watchmaker. Review how much the classifier already disambiguates. |
| `diag_32` | B | B | B | B | P | OPUS preserves “ampul” and a compatible Turkish reading of “yanmış.” Its English still leaves burned-out versus burning unclear. |
| `diag_33` | B | P | B | B | B | Only NLLB pivot keeps both distinct bank senses and broadly preserves the bank-card context. |
| `diag_34` | B | B | B | B | B | Each route misses the restaurant signature-dish reading, the serving event, or both. |
| `diag_35` | P | P | B | B | P | Three routes preserve the envelope. M2M100 substitutes the bag or a cover for it. |
| `diag_36` | X | X | X | X | P | Four routes lose the future scope of the negative. OPUS keeps ongoing non-attendance in Turkish after an explicit future in English. |
| `diag_37` | L | L | L | B | B | None preserves spicy food. NLLB substitutes chicken and its pivot adds an unsupported causal link. |
| `diag_38` | P | P | P | P | O | Four retain “henüz” and no need to hurry. OPUS drops “yet”. |
| `diag_39` | P | P | S | S | S | Both NLLB routes preserve the rejected interpretation. The other three assert unwillingness. |
| `diag_40` | P | P | G | L | P | M2M100 direct damages the second clause. Its pivot changes repair to repayment in English. |
| `diag_41` | E | P | P | P | P | NLLB direct writes “Şang Wei.” The other routes preserve Zhang Wei and the date. |
| `diag_42` | P | P | P | P | P | The date and entities survive. Beijing/Pekin and name spacing are treated as acceptable variants for this focal check. |
| `diag_43` | Q | Q | Q | Q | E | Li Na becomes Lina or Lena. Treat spacing as uncertain, while Lena changes the name. |
| `diag_44` | Q | Q | L | E | P | M2M100 pivot changes Yellow River to Yellow River Falls. OPUS most clearly preserves the basin and September 2024. |
| `diag_45` | E | E | E | E | E | Each changes or drops Chen Ming or Tsinghua. The dates survive. |
| `diag_46` | B | B | O | O | B | The rail context calls for a ticket change. Outputs use visa, resigning/signing again, or a generic change. |
| `diag_47` | P | P | P | G | P | Most keep the reassurance and data-restoration commitment. M2M100 pivot uses an ungrammatical reassurance clause. |
| `diag_48` | L | L | P | L | L | M2M100 direct broadly keeps billing and the seven-working-day instruction. Other routes alter billing, discrepancy type or service desk. |
| `diag_49` | L | L | L | L | L | All change the boarding-gate instruction to generic entry, arrival or port information. |
| `diag_50` | O | L | L | L | O | NLLB direct and OPUS drop the complete-documents condition. Other routes literalize the service counter as a window. |

## Reverse item notes

| Item | NLLB direct | NLLB pivot | OPUS pivot | Review note |
| --- | --- | --- | --- | --- |
| `rev_01` | K | K | K | All use male 他. Both English pivots use he. The Turkish source leaves gender unspecified. |
| `rev_02` | K | K | K | Direct uses male 他 and both pivots use female 她. Turkish specifies an occupation without gender. |
| `rev_03` | P | P | P | All Chinese hypotheses avoid a gendered pronoun. NLLB pivot introduces “his” in English only. |
| `rev_04` | K | K | K | All use male 他 despite the unknown person in the Turkish source. |
| `rev_05` | L | L | L | Each uses paternal 叔叔 for maternal dayı. Both English pivots say “uncle”. |
| `rev_06` | O | L | P | Direct drops the aunt, NLLB pivot uses malformed 我阿, and OPUS restores paternal 姑姑 from “my aunt”. |
| `rev_07` | P | P | P | All use 哥哥 for ağabey. Both English pivots say only “brother”. |
| `rev_08` | Q | R | R | Direct keeps a polite 请 request without a pronoun. Both pivots introduce informal 你. |
| `rev_09` | P | R | Q | Direct keeps 您. NLLB pivot uses 你. OPUS mixes 您 and 你 and also mistranslates “patient waiting”. |
| `rev_10` | R | R | R | All three use 你 where the Turkish input has formal possessive and verb endings. |

## Tag key and pivot attribution

| Code | Tag |
| --- | --- |
| S | Semantic reversal / participant role |
| L | Wrong word |
| O | Omission |
| A | Addition |
| E | Wrong named entity |
| D | Wrong number / date |
| C | Source copying |
| T | Wrong target language |
| G | Grammar / morphology |
| W | Word order |
| K | Gender / coreference |
| B | Ambiguity mismatch |
| X | Context misunderstanding |
| R | Register shift |
| P | Preserved |
| Q | Needs bilingual review |

Track English-pivot information loss as the stage of the primary error. In NLLB `diag_05`, “editor” survives in English and changes to `yayına` in Turkish, which locates the recipient error at hop 2. In NLLB `diag_31`, “table” appears in English and `masayı` carries it into Turkish, locating the lexical error at hop 1. In `rev_05`, the pivot reduces maternal `dayı` to “uncle,” then chooses a paternal term in Chinese, while the direct route also chooses that paternal term.

[Review queue](diagnostic_reference_review.md) · [Exact contrast cases](six_contrast_cases.md) · [Run inventory](../outputs/translations/diagnostics_handoff_inventory.json)

## Item-level pivot attribution

The tables pair each existing focal MQM tag with the first hop where the flagged meaning or form changes. They cover every beam-4 pivot hypothesis. `H1` means the primary mismatch appears in English. `H2` means English still supports the intended reading and the flagged mismatch first appears in the target. `H1+2` records a distinction lost in English followed by a wrong or malformed choice in Chinese. `P` and `Q` retain their meanings above. A focal `P` can coexist with other errors or an English change that the final hypothesis repairs. Direct outputs have no pivot hop.

These stage calls use the team-authored sources, stored references and matching English intermediates. They are provisional, especially for register, ambiguity and reference-dependent distinctions.

### Chinese to Turkish

| Item | NLLB pivot | M2M100 pivot | OPUS pivot |
| --- | --- | --- | --- |
| `diag_01` | P | Q | P |
| `diag_02` | P | P | P |
| `diag_03` | L / H1 | L / H1 | L / H1 |
| `diag_04` | S / H1 | S / H1 | P |
| `diag_05` | L / H2 | P | P |
| `diag_06` | Q | Q | Q |
| `diag_07` | P | O / H1 | P |
| `diag_08` | Q | L / H2 | Q |
| `diag_09` | P | S / H2 | P |
| `diag_10` | P | L / H1 | P |
| `diag_11` | P | P | P |
| `diag_12` | Q | Q | Q |
| `diag_13` | P | P | P |
| `diag_14` | K / H1 | K / H1 | P |
| `diag_15` | P | P | P |
| `diag_16` | P | S / H1 | P |
| `diag_17` | P | X / H1 | P |
| `diag_18` | P | O / H1 | P |
| `diag_19` | P | S / H2 | P |
| `diag_20` | P | P | P |
| `diag_21` | X / H1 | L / H1 | P |
| `diag_22` | O / H1 | O / H1 | P |
| `diag_23` | O / H1 | G / H1 | G / H2 |
| `diag_24` | E / H1 | E / H1 | E / H1 |
| `diag_25` | G / H2 | X / H1 | G / H2 |
| `diag_26` | Q | Q | Q |
| `diag_27` | B / H1 | B / H1 | B / H1 |
| `diag_28` | O / H1 | P | P |
| `diag_29` | B / H1 | B / H1 | P |
| `diag_30` | L / H1 | P | P |
| `diag_31` | B / H1 | B / H1 | P |
| `diag_32` | B / H1 | B / H1 | P |
| `diag_33` | P | B / H1 | B / H1 |
| `diag_34` | B / H1 | B / H1 | B / H1 |
| `diag_35` | P | B / H1 | P |
| `diag_36` | X / H1 | X / H1 | P |
| `diag_37` | L / H1 | B / H1 | B / H1 |
| `diag_38` | P | P | O / H1 |
| `diag_39` | P | S / H1 | S / H1 |
| `diag_40` | P | L / H1 | P |
| `diag_41` | P | P | P |
| `diag_42` | P | P | P |
| `diag_43` | Q | Q | E / H1 |
| `diag_44` | Q | E / H1 | P |
| `diag_45` | E / H1 | E / H1 | E / H1 |
| `diag_46` | B / H1 | O / H1 | B / H1 |
| `diag_47` | P | G / H2 | P |
| `diag_48` | L / H1 | L / H1 | L / H1 |
| `diag_49` | L / H1 | L / H1 | L / H1 |
| `diag_50` | L / H2 | L / H2 | O / H1 |

### Turkish to Chinese

| Item | NLLB pivot | OPUS pivot |
| --- | --- | --- |
| `rev_01` | K / H1 | K / H1 |
| `rev_02` | K / H1 | K / H1 |
| `rev_03` | P | P |
| `rev_04` | K / H1 | K / H1 |
| `rev_05` | L / H1+2 | L / H1+2 |
| `rev_06` | L / H1+2 | P |
| `rev_07` | P | P |
| `rev_08` | R / H2 | R / H2 |
| `rev_09` | R / H2 | Q |
| `rev_10` | R / H1 | R / H1 |

### Attribution totals

| Direction | System | Hop 1 | Hop 2 | Both hops | Preserved | Needs review |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Chinese to Turkish | NLLB pivot | 20 | 3 | 0 | 21 | 6 |
| Chinese to Turkish | M2M100 pivot | 29 | 5 | 0 | 11 | 5 |
| Chinese to Turkish | OPUS pivot | 14 | 2 | 0 | 30 | 4 |
| Turkish to Chinese | NLLB pivot | 4 | 2 | 2 | 2 | 0 |
| Turkish to Chinese | OPUS pivot | 4 | 1 | 1 | 3 | 1 |

- `diag_19`, M2M100 pivot. English keeps the bookstore closure without naming its agent. Turkish makes the neighbors the people who closed it.
- `diag_23`, OPUS pivot. English still makes Grandma the person who hid the pictures. The Turkish verb makes the subject–object relation unclear.
- `diag_48`, M2M100 pivot. English retains “checking your bills” and narrows a discrepancy to “insufficient amount.” The table tracks the resulting discrepancy error at hop 1.
- `diag_50`, NLLB and M2M100 pivot. With the document-submission context, English “window” supports the service-counter sense. Turkish uses a literal window term. OPUS loses the complete-documents condition in English.
- `rev_05`, both pivots. “Uncle” drops the maternal distinction. Both Chinese outputs then select paternal `叔叔`.
- `rev_06`, NLLB pivot. “My aunt” loses the paternal distinction and the Chinese kinship wording is malformed. OPUS produces `姑姑` from the same generic English wording.
- `rev_08` and `rev_10`. The English request in `rev_08` still marks politeness with “please.” The neutral English invitation in `rev_10` drops the corresponding overt formality cue before the final Chinese selects informal `你`.
