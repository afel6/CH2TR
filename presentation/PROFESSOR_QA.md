# CH2TR: questions a professor may ask

**For the talk on Monday, 14 December 2026.** Each question has a short answer to say first (one or two
sentences), a longer answer if pressed, and the repository file that backs it (`file:12` means line 12).
**GAP** marks a question the repository cannot fully answer; all gaps are listed at the end with a
suggested team action. Owners: Raouf answers sections 1, 2, 4–8 and 12; Raşit answers section 3; both take
9–11 (see `presentation/STUDY_GUIDE.md` §1).

## 1. Methodology

#### M1. What exactly is your research question?
- **Short:** Does Chinese→Turkish quality change when we translate through English instead of directly,
  with the model held fixed? English is never the source or the final target.
- **If pressed:** NLLB-200 distilled 600M and M2M100 418M use the same weights for both routes, so the
  route is the only difference; OPUS-MT runs only as a pivot because no bilingual direct zh→tr OPUS-MT
  model exists. All five systems translate the same 1,012 FLORES+ devtest sentences at beam 4.
- **Source:** `experiments/PROTOCOL.md:7`, `:11-18`; `README.md`, "What Is New".

#### M2. Why these models, and why did you not fine-tune?
- **Short:** They are public pretrained checkpoints that run both routes with one set of weights; nothing
  was trained. Fine-tuning was dropped for time, and FLORES+ forbids training on its splits.
- **If pressed:** LoRA on NLLB-600M fits on a T4, but curating parallel data would have used up the
  schedule; we found no published LoRA gain for zh→tr, which is an absence, not evidence. Our contribution
  is the evaluation design and its evidence, not a new model.
- **Source:** `docs/decisions.md:15-17`; `README.md:249`.

#### M3. Why five metrics instead of BLEU?
- **Short:** BLEU over-penalises Turkish suffixes, so chrF++ carries our significance tests; METEOR (exact
  match only), COMETKiwi and COMET-DA add other views. Below OPUS-MT they disagree on second place, which is
  the point.
- **If pressed:** COMETKiwi ranks M2M100 direct second by 0.003 with no interval; BLEU, chrF++, METEOR
  and COMET-DA rank NLLB pivot second. Both COMET models are treated as likely out-of-distribution for
  zh→tr and have no CIs.
- **Source:** `README.md:14`; `experiments/PROTOCOL.md:35-38`; `results/final/report.md:42-45`, `:448-452`.

#### M4. What is the problem with "two codes for Chinese"?
- **Short:** FLORES+ names Simplified Chinese `cmn_Hans`, NLLB names it `zho_Hans`; loading FLORES+ with
  `zho_Hans` fails. Data loading uses `cmn_Hans`, the model gets `zho_Hans`, and the verifier rejects the
  wrong pairing.
- **Source:** `docs/decisions.md:23-25`; `experiments/PROTOCOL.md:13`, `:22`; `scripts/verify_submission.py`.

#### M5. What is the BLEU problem on Chinese?
- **Short:** With the default `13a` tokeniser, a Chinese hypothesis identical to its reference scores
  BLEU 0.00, because Chinese has no spaces; with `--tokenize zh` it scores 100.0. A test pins this.
- **If pressed:** it matters for the NTREX-128 Turkish→Chinese scores only; Turkish targets use `13a`.
- **Source:** `README.md:105`; `tests/test_evaluation.py:28-34`; `experiments/PROTOCOL.md:35`.

#### M6. What is the English-original confound?
- **Short:** FLORES+ was translated mainly from English, and NTREX-128's source is English, so the Chinese
  source and the Turkish reference are translations of the same English text. That may favour the pivot.
- **If pressed:** our only Chinese-original items are the 50 team diagnostics, which are not scored yet
  (their references await a native check). That is why we say "a detour, not a rule".
- **Source:** `docs/decisions.md:46-49`; `README.md:244`; `results/final/report.md:452-454`.

#### M7. Did you measure meaning loss in the English step?
- **Short:** Not directly, and we say so: hop 1 (Chinese→English) is saved but not scored, and the human
  labels are Turkish-only.
- **If pressed:** the provisional, AI-assisted MQM table attributes errors to hops on the team diagnostics,
  for example `diag_31`, where NLLB's English hop introduces "table" and Turkish keeps it. That is a
  qualitative example, not a scored result.
- **Source:** `results/final/report.md:473-476`; `analysis/mqm_error_table.md:132`.

## 2. Baselines and fairness

#### B1. Is the comparison fair?
- **Short:** Yes for the controlled pairs: the same 1,012 items, the same beam-4 preset with
  `do_sample=False`, FP32, batch 8, and the same weights for direct and pivot within each family.
- **Source:** `results/final/report.md:52-54`; `README.md:132`; `docs/reproducibility.md:44`.

#### B2. Why beam 4? Did you pick it after seeing results?
- **Short:** No. The protocol fixed beam 4 before any run; greedy vs beam 4 was the pre-specified ablation,
  and beam 8 is an exploratory sweep that selects nothing.
- **If pressed:** on the 250 FLORES+ items of `test_300`, beam 4 beat greedy for every system on BLEU and
  chrF++; no beam-8 vs beam-4 comparison was significant (smallest p = 0.467); NLLB direct produced 3
  runaway outputs at beam 8.
- **Source:** `experiments/PROTOCOL.md:30-31`; `docs/decisions.md:133`; `results/final/report.md:84-103`.

#### B3. Is OPUS-MT a fair competitor? It uses two models.
- **Short:** It is a reference point, not part of the controlled test: no bilingual direct zh→tr OPUS-MT
  exists, so OPUS-MT can only pivot. The direct-vs-pivot claim rests on NLLB and M2M100.
- **If pressed:** a multilingual OPUS-MT model (`opus-mt-tc-bible-big-mul-mul`) could have given a direct
  baseline in the same family; it was not added, for time.
- **Source:** `docs/decisions.md:27-30`; `experiments/PROTOCOL.md:17`.

#### B4. Did you normalise the text before scoring?
- **Short:** Only surrounding whitespace is stripped; nothing is lower-cased or rewritten. BLEU uses `13a`
  for Turkish and `zh` for Chinese (sacreBLEU 2.6.0); chrF++ uses `word_order=2`.
- **If pressed:** NFC normalisation is used only inside the leakage audit.
- **Source:** `README.md:74`; `experiments/PROTOCOL.md:26`, `:35-36`.

#### B5. What is `test_300`, and how does it relate to devtest and NTREX-128?
- **Short:** Devtest (1,012) gives the headline scores. `test_300` is 250 stratified devtest sentences plus
  the 50 diagnostics, used for the beam ablation and for the human and judge items. NTREX-128 (1,997) is
  the exploratory second test set.
- **If pressed:** the 250 were drawn by domain × length tercile with seed 20261214; the 60 human pairs were
  drawn at random from those devtest items; diagnostics are never pooled with devtest.
- **Source:** `experiments/PROTOCOL.md:24-25`; `docs/decisions.md:86`; `results/final/report.md:84-86`, `:119-131`.

#### B6. Why did the pivot help NLLB but hurt M2M100?
- **Short:** We measured the effect, not its cause; the repository has no analysis that explains it.
- **If pressed:** scoring the saved hop-1 English per system would be the first step.
- **GAP:** no per-hop or error analysis on FLORES+ explains the model difference.

#### B7. Is +1.87 chrF++ a difference anyone would notice?
- **Short:** It is clearly non-zero (95% CI +1.32 to +2.42) but small; the human check only leans the same
  way (28 vs 18, p = 0.18).
- **GAP:** no study in the repository links a chrF++ difference to a difference readers notice.

#### B8. Could the models have seen FLORES+ in pretraining?
- **Short:** We cannot rule it out: the training data of NLLB-200, M2M100 and OPUS-MT were not checked.
- **Source:** `README.md:250`.

## 3. Human evaluation (Raşit)

#### H1. What did the human evaluation find?
- **Short:** On 60 blind FLORES+ pairs (NLLB direct vs pivot, beam 4), the pivot was preferred 28 times,
  direct 18, tie 14; mean Turkish fluency 3.17 vs 2.85. A lean towards the pivot, not significant.
- **Source:** `results/final/report.md:312-322`.

#### H2. Why is 28 vs 18 not significant? How many pairs would you need?
- **Short:** The exact two-sided sign test on the 46 decisive pairs gives p = 0.18 (0.1839); ties are left
  out by that test. With 60 pairs and one annotator this is directional evidence only.
- **If pressed:** fluency means are descriptive; per-item fluency was not exported, so no test was run.
  FLORES+ is English-original, which can favour the pivot (M6).
- **Source:** `results/final/report.md:319-333`; `results/human_blind_reconstruction.json` (`devtest_60`).
- **GAP:** no power or sample-size calculation is committed.

#### H3. Why one annotator, and why a team member?
- **Short:** Raşit, our linguistics lead and a native Turkish speaker, labelled all 100 pairs by team
  decision; none of us reads Chinese. He is a team member, not an independent annotator, so there is no
  inter-annotator agreement.
- **Source:** `docs/decisions.md:85`; `README.md:240`; `results/final/report.md:250-256`.
- **GAP:** no record says why no outside annotator was recruited for the labels.

#### H4. How can someone who does not read Chinese judge a Chinese→Turkish translation?
- **Short:** He did not judge adequacy: he judged which Turkish reads better and rated fluency, without the
  Chinese source. These are monolingual Turkish judgements.
- **If pressed:** the planned hop-2 pass (English→Turkish against the intermediate English) was not run;
  the sheet's hop-2 verdict equals the overall verdict in all 100 rows.
- **Source:** `results/final/report.md:256-259`; `docs/decisions.md:147`.

#### H5. How did you keep him blind?
- **Short:** His copy had the item id, the diagnostic category and the intermediate English blank; A/B was
  balanced (30/30 on devtest) and shuffled with OS randomness and no seed, so nobody can recompute the key.
- **If pressed:** he held no predictions, paired files or judge outputs and never saw the unblinding key.
- **Source:** `docs/decisions.md:84-91`; `evals/README.md:69`; `results/final/report.md:253-255`.

#### H6. You lost the unblinding key. How do you know the rebuilt mapping is right?
- **Short:** The key file could not be found, so after labelling closed we rebuilt the mapping by exact text
  match against the hashed NLLB beam-4 prediction files: 99 of 100 rows matched exactly one item in one
  orientation, none unmatched or ambiguous.
- **If pressed:** the 60 devtest rows came out 30 A = direct and 30 A = pivot, as the design requires. One
  diagnostic row has byte-identical candidates, so its orientation is unknowable; it was labelled `TIE`,
  which is the same whatever the orientation. Nothing was guessed.
- **Source:** `results/final/report.md:269-298`; `evals/README.md:42-49`.

#### H7. Could the labels have changed after the judges ran?
- **Short:** No. The labels' SHA-256 was committed before any judge run, and the κ script compares humans
  with judges only if the file still has that hash.
- **If pressed:** the seven columns the annotator does not edit match the sheet as sent in 700 of 700 cells.
- **Source:** `docs/judging.md:189-192`; `results/kappa_report.json` (`human_calibration.lock_verified`);
  `results/final/report.md:261-267`.

## 4. LLM judges and κ

#### K1. What judge did you run?
- **Short:** One council judge: `moonshotai/kimi-k3.1-pro` on the NVIDIA NIM free tier, temperature 0, on
  the 100 human-labelled items, all three rounds, finished at 00:13:44 TST on 14 December. Claude and
  Gemini were not run as council judges.
- **If pressed:** round 1 is blind (A = direct), round 2 swaps the order in a fresh call, round 3 adds the
  reference. Run `run_20261213T192551Z`, prompt `v1-batch-terse`, one resume, 300 records.
- **Source:** `docs/judging.md:72-77`; `results/judge_run_status_2026-12-13.md:6-7`, `:37`; `docs/decisions.md:178`.

#### K2. What κ did you get?
- **Short:** The κ between the human labels and the judge's final label is 0.2749 (95% CI 0.1033 to
  0.4465, n = 60 FLORES+ devtest items, observed agreement 0.4667), in the McHugh warning band. The slide
  rounds it to 0.275, interval 0.10 to 0.45.
- **If pressed:** human vs the reference-aware round 3: 0.328 (0.1268 to 0.5292). The judge against itself,
  round 1 vs swapped round 2: 0.3633 (0.1438 to 0.5829).
- **Source:** `results/kappa_report.json` (`human_vs_llm_kappa`, `swap_kappa_detail`);
  `results/final/report.md:369-374`.

#### K3. An earlier version said 0.367. Why is it now 0.275?
- **Short:** 0.367 compared the human with round 1 alone, one A/B order. The final label needs rounds 1
  and 2 to agree after the swap, otherwise it is `REVIEW`; 21 of 60 items became `REVIEW`, and the human
  never answers `REVIEW`, so those count as disagreements.
- **If pressed:** per round, human vs judge is 0.3668, 0.3394 and 0.328. The final label has no `TIE`,
  while the human gave 14 ties. On the 39 items whose final label is DIRECT or PIVOT, the confusion
  matrix gives 28 agreements (9 + 19), 5 reversals (2 + 3) and 6 human ties (2 + 4).
- **Source:** `results/kappa_rounds_partial.json`; `results/kappa_report.json` (`council_final_distribution`,
  `human_vs_llm_kappa.confusion_matrix`); `docs/judging.md:113`; `results/final/report.md:375-378`.

#### K4. What does "warning band" mean?
- **Short:** The code labels κ with McHugh (2012) rules of thumb: 0.60–0.80 substantial, above 0.80
  near-perfect, below 0.60 warning. It is a label, not a significance test; on the slide we say "weak
  agreement".
- **Source:** `results/kappa_report.json` (`interpretation_note`); `experiments/PROTOCOL.md:48`.

#### K5. Why "a sanity check, not bilingual calibration"?
- **Short:** The human gave a blind Turkish-only preference; the judges read the Chinese source and judge
  adequacy. Related questions, not the same one, so κ cannot calibrate a judge.
- **If pressed:** the course asked for Cohen's κ per direction against independent bilingual judgements;
  this submission does not meet that request, and we say so.
- **Source:** `results/kappa_report.json` (`human_vs_llm_kappa.construct_note`); `docs/judging.md:194-199`,
  `:22-23`; `results/final/report.md:468-473`.

#### K6. Is the judge biased by position?
- **Short:** Its verdict is unstable under the swap: 14 of 60 items flip between rounds 1 and 2 (23.33%;
  95% CI 0.1444 to 0.3544). It does not clearly prefer slot A: 65 of 113 A/B votes went to A (57.52%;
  95% CI 0.4831 to 0.6624, which includes 0.5).
- **Source:** `results/kappa_report.json` (`position_flip_per_vote`, `per_judge_swap.nim_judge.position_bias`).

#### K7. Where is the pre-registered council κ?
- **Short:** The council Fleiss' κ needs at least two judges on the same items; only the NIM judge ran, so
  `council_fleiss_kappa` is `null`. The κ we show is the secondary κ between the human labels and the
  judge's final label.
- **If pressed:** the protocol's council is NIM and Claude on devtest; the exploratory judges (K13–K15)
  ran outside it and change nothing here. The pairwise κ of the protocol cannot be computed either.
- **Source:** `results/kappa_report.json` (`council_fleiss_kappa`, `fleiss_by_round`);
  `docs/decisions.md:179`; `results/final/report.md:363-368`; `presentation/SPEAKER_SCRIPT.md:33`.

#### K8. The judge preferred the pivot 25 to 14. Isn't that evidence?
- **Short:** No. The judge is not calibrated, its κ is in the warning band and its verdict changes with the
  A/B order, so no system comparison rests on it. Quality claims rest on the metrics and the human check.
- **Source:** `docs/decisions.md:181`; `results/final/report.md:377-381`.

#### K9. The κ came after the deadline. Why should we count it?
- **Short:** We present it as a disclosed post-deadline addendum, not as part of the deadline submission.
  At 23:00 `main` was `f0ab93c`, with no κ; round 1 finished at 23:23 and all three rounds at 00:13:44 on
  14 December.
- **Source:** `results/judge_run_status_2026-12-13.md:6-7`; `SUBMISSION.md:16`; `docs/decisions.md:177`.

#### K10. You batched items in one call. Doesn't that change the judge?
- **Short:** Yes, and we disclose it: the free tier answered about one call at a time (70–220 s per single
  item, HTTP 429 on parallel calls), so Raouf approved batched prompts. Items in one call can influence each
  other, so this is a batched-prompt κ, not a `v1` κ.
- **If pressed:** `v1-batch-terse` sends 5 items per call and asks only for the verdict and target-language
  flags. Invalid or missing items are asked again in halves, then singly: in round 1, 70 items went in
  5-item calls, 22 in 2-item calls and 8 singly.
- **Source:** `docs/decisions.md:165`, `:172`; `results/final/report.md:345-362`, `:500-508`.

#### K11. Why did the Claude council judge not run?
- **Short:** The configured Claude judge needs an Anthropic API key, which we did not have, and FLORES+
  text never goes to Gemini by our own rule; so the council had one judge.
- **Source:** `docs/open-items.md:9`, `:11`; `docs/decisions.md:73-77`, `:182`.

#### K12. Did you try other free models as a further judge?
- **Short:** Yes, eight free NIM models; none finished a round in time. Three failed on 13 December
  (`gemma-3-12b-it` not found, `llama-3.1-8b-instruct` an API error, `glm-5.3-flash` stopped after about
  2.5 minutes with no round-1 file); `mistral-large-4` was refused by our deprecated-endpoint guard.
- **If pressed:** five runs on 14 December were stopped by our attempt script after 480 s with partial
  round 1: `glm-5.3-flash` 20 rows, `inkling-2-small` 5, `nemotron-3.5-lightning` 15, `minimax-m3.1-flash`
  55, `step-5-preview` 20. The script's own log got these counts wrong: it looked for the run directory
  15 s after launch, before the runner had made it. The models were answering, slowly. No κ comes from an
  incomplete round; the minimax run was later resumed and finished (K15).
- **Source:** `results/third_judge_exploratory.md:130-156`; `results/judge_run_status_2026-12-13.md:39-41`,
  `:74-83`; `docs/decisions.md:191`.

#### K13. What is the "exploratory blinded Claude judge", and what did it show?
- **Short:** After the deadline, `claude-opus-5-5`, run as 20 isolated Claude Code subagents, judged
  round 1 of the same 100 items with the same prompt text. On the 60 devtest pairs, human vs blinded Claude
  κ 0.425 (95% CI 0.2405 to 0.6095), human vs the NIM judge's round 1 0.3668, NIM vs Claude 0.3896
  (0.2004 to 0.5787); all in the warning band.
- **If pressed:** the intervals overlap widely, so n = 60 cannot say which judge agrees better with the
  annotator. Claude gave TIE far more often (14 of 60 devtest pairs against 2 for NIM). It changes no
  council κ and no system comparison.
- **Source:** `results/kappa_inter_judge_exploratory.json` (`strata.flores_devtest`);
  `results/third_judge_exploratory.md:32-64`; `results/final/report.md:388-401`; `docs/decisions.md:188`.

#### K14. Claude also wrote your code. How was that judge blinded, and why trust it?
- **Short:** Each subagent got only the path of its own 5-item batch file, in a folder without the A/B
  mapping, and was told to make one Read and one Write; no labels, verdicts, κ or repository documents.
  The 20 replies were hashed at 01:54:44 TST, before any comparison, and an audit of the transcripts found
  40 tool calls and no other call.
- **If pressed:** the limits are stated with it: the same model family as our coding assistant; blinding
  by instruction, checked afterwards, not enforced; temperature not settable; round 1 only, so its position
  sensitivity is unmeasured; it is not the pre-registered Claude judge. Raouf authorised this path at about
  23:55 on 13 December, before the run, on those conditions.
- **Source:** `results/third_judge_exploratory.md:66-89`, `:99-103`, `:105-128`; `docs/decisions.md:185-189`.

#### K15. What did the minimax run show?
- **Short:** `minimaxai/minimax-m3.1-flash`, resumed and finished after the attempt script stopped it, is
  more self-consistent than the council judge (swap κ 0.6501, 5 of 60 flips) but agrees no better with the
  human: κ between the human labels and its final label 0.2199 (95% CI 0.0413 to 0.3984).
- **If pressed:** its round 1 agrees with the blinded Claude judge at κ 0.6226 (0.4573 to 0.788) and with
  the NIM kimi judge at 0.373 (0.1718 to 0.5742). Exploratory and post-deadline; it changes nothing.
- **Source:** `results/third_judge_exploratory.md:158-219` (tables at `:186-195` and `:204-208`);
  `results/exploratory_judges/minimax/kappa_report.json` (`human_vs_llm_kappa`, `swap_kappa_detail`,
  `position_flip_per_vote`); `results/exploratory_judges/minimax/inter_judge_vs_claude_blind.json` and
  `inter_judge_vs_kimi.json` (`strata.flores_devtest.a_vs_b`); `results/exploratory_judges/README.md:11-13`.

#### K16. Two judges agree with each other at 0.62. Doesn't that validate them?
- **Short:** No. Agreement between two judges shows they behave alike, not that they are right; against the
  human, every judge's κ is in the warning band, and with n = 60 the intervals overlap.
- **Source:** `results/third_judge_exploratory.md:60-64`; the K13 and K15 sources.

#### K17. Did you check length bias or self-preference?
- **Short:** Not measured. No judge model wrote any of the candidates (they are NLLB outputs), so no judge
  has its own answer to favour; length bias was not checked.
- **GAP:** no length-bias measure in the repository.

#### K18. What happens to the items the judge cannot decide?
- **Short:** 25 of 60 devtest items need human review: the final label is `REVIEW`, round 3 found a
  source–reference conflict (4 items), or round 3 disagrees with the final label. The queue holds ids and
  reason codes only.
- **Source:** `docs/judging.md:115-119`; `results/kappa_report.json` (`needs_human_review_per_item`,
  `round3`); `results/review_queue.csv`.

## 5. Data provenance and FLORES+ handling

#### D1. Where does the test data come from, and under what terms?
- **Short:** FLORES+ v5.0 from the Open Language Data Initiative: CC BY-SA 4.0, gated on Hugging Face.
  Almutesim accepted the terms on his own account.
- **If pressed:** the gate terms forbid re-hosting where web crawlers can reach it and ask that its
  contents stay out of training data; we never train on it.
- **Source:** `NOTICE:9-14`; `docs/dataset.md:9`; `docs/decisions.md:41-44`, `:79-81`.

#### D2. Is any FLORES+ text in the repository?
- **Short:** No: only ids, SHA-256 hashes and scores. Prediction files, intermediate English and judge
  inputs stay uncommitted, and a test fails if tracked results, figures, contributions or presentation
  files contain Chinese text that is not from our own diagnostics.
- **Source:** `README.md:69`; `docs/decisions.md:41-42`; `tests/test_no_flores_text_committed.py:1-5`, `:21`;
  `results/third_judge_exploratory.md:3-5`.

#### D3. Did any FLORES+ text go to an LLM provider?
- **Short:** Never to Gemini: a class constant blocks it and a test checks it. Yes to NVIDIA NIM, for the
  judge runs, on Raouf's recorded data-use decision, and to `claude-opus-5-5` through Claude Code
  subagents for the exploratory judge, on his authorisation recorded before that run.
- **If pressed:** the NIM trial-terms review is recorded only as an access tier, on Raouf's assertion. The
  Claude path ran outside the runner's data-use gate; the configured API judge `claude_judge` still has no
  data-use decision and was not run.
- **Source:** `docs/decisions.md:73-77`, `:185-186`; `configs/judges.yaml:36-45`;
  `results/third_judge_exploratory.md:91-103`.
- **GAP:** NVIDIA's trial data-use terms are not in the repository, so it cannot show they keep judge input
  out of training data.

#### D4. How do you know there is no leakage between splits?
- **Short:** The audit compares NFC-normalised Chinese text of dev with devtest and the diagnostics with
  both, by exact SHA-256 and character 5-gram Jaccard ≥ 0.85; it found 0 overlaps (`ZERO_OVERLAP_VERIFIED`,
  v1.1). Nothing is tuned, so there is no tuning set to leak.
- **Source:** `docs/dataset.md:34`; `experiments/PROTOCOL.md:26`; `data/leakage_audit.json`.

#### D5. If FLORES+ is never committed, how did the judges get the text?
- **Short:** Almutesim supplied the 300-row file at 20:56 on 13 December; it matched the committed per-row
  hashes on 300 of 300 rows and sits in the git-ignored `data/raw/`.
- **Source:** `docs/decisions.md:164`.

## 6. NTREX-128

#### N1. What is NTREX-128's licence, and how did you handle it?
- **Short:** CC BY-SA 4.0 (Federmann et al. 2022). No NTREX text is committed: only scores, run settings
  and SHA-256 hashes.
- **Source:** `NOTICE:36-39`; `results/final/report.md:127-130`.

#### N2. What did the second test set show?
- **Short:** Both pivot effects keep their direction: the pivot helps NLLB (−1.50 [−1.92, −1.11], direct −
  pivot) and hurts M2M100 (+1.11 [+0.82, +1.40]). OPUS-MT pivot leads BLEU, chrF++ and COMETKiwi.
- **If pressed:** on COMET-DA, NLLB pivot (0.7868) is just above OPUS-MT pivot (0.7858), with no CI.
  NTREX-128 is English-original too, so the same caveat applies.
- **Source:** `results/final/report.md:132-149`.

#### N3. What about Turkish→Chinese?
- **Short:** NLLB only, on NTREX-128 only: direct − pivot is +0.21 [−0.06, +0.50], p = 0.141, no clear
  winner (the slide shows pivot − direct, −0.21). Read BLEU with `--tokenize zh` first; chrF++'s word
  n-grams split on spaces, which Chinese lacks.
- **Source:** `results/final/report.md:165-178`; `presentation/SLIDE_OUTLINE.md:10`.

#### N4. Where was NTREX-128 run?
- **Short:** On 10 December 2026, on an RTX 5070 Ti laptop GPU, with the same scripts and settings as
  FLORES+ (FP32, batch 8, pinned revisions, beam 4 fixed before any run).
- **Source:** `results/final/report.md:121-125`; `results/ntrex128/README.md`.

## 7. Reproducibility

#### R1. Which seeds did you use?
- **Short:** 42 for the paired bootstrap and 20261214 for the `test_300` draw (also the seed of the Fleiss
  bootstrap); 3,000 is the number of resamples, not a seed. Decoding is beam search with
  `do_sample=False`, so it has no sampling seed.
- **If pressed:** the human sheet draw is deliberately unseeded (OS randomness), so the key cannot be
  recomputed. The blinded Claude judge's sampling cannot be fixed, so a new run will not repeat its verdicts.
- **Source:** `README.md:132`; `results/final/report.md:436-439`; `docs/judging.md:168-169`;
  `docs/decisions.md:87`; `results/third_judge_exploratory.md:244-245`.

#### R2. How do I check your results from a fresh clone?
- **Short:** Python 3.11 or 3.12, install `requirements/dev.txt` and the package, then run
  `scripts/verify_submission.py --stage final` (leakage certificate plus 43 SHA-256 hashes), `pytest` and
  `scripts/check_env.py`.
- **If pressed:** the verifier uses the standard library only; the 43 files are the 38 under
  `outputs/translations/`, the 3 human-label files and the 2 judge files.
- **Source:** `SUBMISSION.md:13`, `:26-52`.

#### R3. What does CI run?
- **Short:** On Ubuntu and Windows, with Python 3.11 and 3.12: the final-stage verifier and the full offline
  test suite. A second workflow runs a CPU smoke test on Ubuntu with Python 3.12.
- **Source:** `.github/workflows/packaging.yml:14-15`, `:29`, `:41`; `.github/workflows/adaptation.yml`.

#### R4. If I rerun a system, do I get the same output?
- **Short:** A rerun of NLLB direct on devtest on the same GPU reproduced all 1,012 hypotheses (string match
  after whitespace stripping); a second GPU gave identical intermediate English for all 8 diagnostic pivot
  runs.
- **If pressed:** exact reproduction needs the same weights, inputs, batch composition (batch 8) and GPU
  kernels; model revisions are pinned.
- **Source:** `results/final/report.md:432-443`; `docs/reproducibility.md:116`.

#### R5. Why does scoring need Python 3.12?
- **Short:** CPython 3.12 changed float `sum()` (Neumaier summation), so scores are computed on 3.12 only;
  `numpy==1.26.4`, needed by `unbabel-comet==2.2.7`, has no wheels for 3.13 or later.
- **Source:** `SUBMISSION.md:28`; `docs/reproducibility.md:5`, `:51`.

#### R6. Can a grader re-score everything from the repository alone?
- **Short:** No. Prediction text is not committed (FLORES+ terms), so a grader checks the hashes; a full
  rerun needs your own gated access and a GPU. The METEOR and COMET file was scored outside the run
  pipeline and is not hash-locked.
- **Source:** `SUBMISSION.md:54-56`; `results/final/report.md:423-428`.

#### R7. How many tests pass?
- **Short:** On `main` at `35b04ea`, the full offline suite gave 825 passed, 0 failed, on Python 3.12.10
  (run on 14 December); CI runs the same suite on every push.
- **Source:** `.github/workflows/packaging.yml:41`; run `python -m pytest -q` from a fresh clone.

#### R8. Which commit should we grade?
- **Short:** The deadline state: at 23:00 on 13 December `main` was `f0ab93c`. Everything about κ and the
  exploratory judges after that is a disclosed addendum.
- **If pressed:** the tag `submission-2026-12-13` points to `215b672`, an earlier merge (48 commits before
  `f0ab93c`). It is stale, and the team leaves it where it is: grade `f0ab93c`.
- **Source:** `SUBMISSION.md:16`; `results/judge_run_status_2026-12-13.md:7`; `git rev-parse submission-2026-12-13^{commit}`.

## 8. Statistics and confidence intervals

#### S1. How did you compute the confidence intervals?
- **Short:** Paired bootstrap on sentence-level chrF++: resample the same items for both systems 3,000 times
  (seed 42) and take the 95% interval of the mean per-sentence difference. BLEU was not bootstrapped.
- **Source:** `results/final/report.md:36-41`, `:52-56`; `docs/evaluation.md:25`.

#### S2. Ten comparisons: did you correct for multiple testing?
- **Short:** Yes, Holm over the ten devtest comparisons changes no conclusion; the one at p = 0.009 moves to
  0.019.
- **Source:** `results/final/report.md:71-75`; `docs/MEMBER3_TRANSLATION_RESULTS.md` §12.1.

#### S3. Why no CIs for COMET and METEOR?
- **Short:** Their per-segment scores are not committed, so the COMET bootstrap was not run; differences on
  those metrics are point estimates. This is a recorded deviation from the protocol.
- **Source:** `docs/decisions.md:134`; `results/final/report.md:493-496`.

#### S4. Why is the bootstrap difference (+1.87) not the corpus difference (40.78 − 38.83)?
- **Short:** The bootstrap estimates the mean of per-sentence chrF++ differences, a different quantity from
  the difference of the two corpus scores.
- **Source:** `results/final/report.md:52-56`; figure 13 (`figures/member3/13_beam8_vs_beam4_and_estimands.png`).

#### S5. How are the κ intervals computed?
- **Short:** Asymptotic standard error, sqrt(po(1 − po) / (n(1 − pe)²)), κ ± 1.96 SE; proportions such as
  the flip rate use Wilson intervals.
- **Source:** `results/kappa_report.json` (`ci_method`); `docs/judging.md:168-169`.

#### S6. Is the speed difference significant?
- **Short:** Not tested: batch-amortised times on one GPU, descriptive only. Pivoting roughly doubled the
  time per sentence in both families.
- **Source:** `results/final/report.md:187-213`.

## 9. Limitations (both)

#### L1. What are your main limitations?
- **Short:** English-original test sets; one Turkish-only annotator who is a team member; one council judge
  whose κ is in the warning band and came after the deadline; no direct test of meaning loss; small models.
- **If pressed:** COMET scores without CIs and likely out-of-distribution; diagnostics not scored;
  Turkish→Chinese only on NTREX-128 with NLLB; no Chinese speaker on the team.
- **Source:** `results/final/report.md:445-480`; `README.md:240-250`.

#### L2. Is the pivot gain just the English original?
- **Short:** We cannot rule that out. But the pivot still hurt M2M100 on both English-original test sets,
  so the English original alone does not make the pivot win.
- **Source:** `docs/decisions.md:46-49`; `results/final/report.md:60-61`, `:142-146`.

## 10. Ethics (both)

#### E1. Were there ethical questions around the human annotation?
- **Short:** The annotator is a team member labelling machine output; no personal data is involved. His 20
  free-text notes are withheld because some quote candidate text.
- **Source:** `results/final/report.md:305-306`; `docs/decisions.md:85`.
- **GAP:** the repository has no ethics statement and no record of annotator consent or briefing.

#### E2. Can this be used commercially?
- **Short:** No: NLLB-200 is CC BY-NC 4.0, for non-commercial research and course use only, and COMETKiwi
  is CC BY-NC-SA. Our own code is MIT.
- **Source:** `NOTICE:4`, `:16-18`, `:34`.

#### E3. Which parts were AI-assisted?
- **Short:** The MQM tags and the 24-item Turkish spot check are AI-assisted and provisional; 49 diagnostic
  items were tool-drafted and are unchecked; the label reconstruction was run tool-assisted (Claude); the
  judging pipeline was built with a coding assistant (Claude Code, Opus 5.5).
- **Source:** `README.md:22`, `:27`; `contributions/Abdalraouf_Alkabir_2309015482_afel6.md:36`;
  `results/third_judge_exploratory.md:8-10`.
- **GAP:** no project-wide statement covers AI assistance in code and documents.

#### E4. Did you send someone else's data to commercial APIs?
- **Short:** See D3: FLORES+ text never went to Gemini; it went to NVIDIA NIM and, for the exploratory
  judge, to Claude, each on a recorded decision.

## 11. With more time

#### T1. What would you do with another month?
- **Short:** A second council judge for the pre-registered κ, and independent bilingual annotators for the
  per-direction κ the course asked for.
- **If pressed:** the outside native check of the diagnostics, then score them as the Chinese-original test
  of the confound; the hop-2 pass and hop-1 scoring for meaning loss; per-segment COMET scores for CIs; the
  reverse direction on FLORES+; a pretraining-overlap audit.
- **Source:** `docs/open-items.md:10-11`; `docs/judging.md:22-23`; `results/final/report.md:445-480`.

## 12. Team and attribution

#### A1. Who did what?
- **Short:** Raouf: lead, integration, report, NTREX-128, live judge runs. Almutesim: FLORES+ access,
  splits, leakage audit. Omar: the translation runs on his RTX 3060. Abdullah: metrics, METEOR and COMET.
  Mohamed: the judge council and κ code. Raşit: human labels, diagnostics, MQM table, deck and script.
- **Source:** `README.md:254-265`; `TEAM_TASKS.md:8-15`; `contributions/*.md`.

#### A2. Who is MDXFLAME23 in your contributors list?
- **Short:** Not a team member. Raouf pushed one NTREX-128 commit (`fe6929b`) from a borrowed laptop signed
  in to that GitHub account; it was reverted and recommitted as `afel6` with the same patch.
- **If pressed:** `772a034` reverts it, `a95d229` recommits it, `7f028b9` restores later edits. History was
  not rewritten because `fe6929b` was already on `main` and in the tag `submission-2026-12-13`.
- **Source:** `docs/decisions.md:151`; `contributions/README.md:21`; Raouf's record `:41`.

#### A3. Why were runs on different machines?
- **Short:** The FLORES+ translation runs were on Omar's RTX 3060; the NTREX-128 runs on a borrowed RTX 5070
  Ti laptop (host name `MOH` in the result files). A rerun on the second GPU gave the same intermediate
  English for 8 pivot runs.
- **Source:** `docs/decisions.md:82`; `results/ntrex128/README.md:6`; `results/final/report.md:440-442`.

#### A4. Who presents which slide?
- **Short:** Raouf slides 1–2 and the handover at 0:50; Raşit slides 3–5, since slide 3 is his first-person
  account of the blind labelling. The outline marks the split as suggested.
- **Source:** `presentation/SLIDE_OUTLINE.md:5`, `:9-13`; `presentation/SPEAKER_SCRIPT.md:7`.

## GAP list

Still open, each with a suggested team action. These need facts the repository does not hold; none is
invented here.

| Id | Question | Evidence missing | Suggested team action |
|---|---|---|---|
| B6 | Why the pivot helped NLLB but hurt M2M100 | Per-hop or error analysis on FLORES+ | Present it as future work (score the saved hop-1 English) |
| B7 | Practical size of +1.87 chrF++ | A study linking chrF++ differences to what readers notice | Answer "small but clearly non-zero"; claim nothing more |
| H2 | Sample size for significance | A committed power or sample-size calculation | Add a short power note to `docs/decisions.md`, or say "not computed" |
| H3 | Why no outside annotator | A record of the recruitment decision | Raouf records the reason in `docs/decisions.md` |
| K17 | Length bias of the judges | A length-bias measure | Say "not measured" |
| D3 | Whether NIM keeps judge input out of training | NVIDIA's trial data-use terms, or a record of their review | Raouf saves the terms he relied on (URL, date, training clause) or records that they were not checked |
| E1 | Ethics and annotator consent | An ethics statement or consent record | Raşit and Raouf add a one-line consent and no-personal-data note |
| E3 | AI assistance in code and documents | A project-wide AI-use statement | Add a short AI-use statement to `README.md` (tools, uses, what was checked by hand) |

Closed since the first version of this file: the free-model judge attempts (K12, now in
`results/third_judge_exploratory.md` and `results/judge_run_status_2026-12-13.md`), the slide split (A4,
now in `presentation/SLIDE_OUTLINE.md`), the test count (R7) and the graded commit (R8).
