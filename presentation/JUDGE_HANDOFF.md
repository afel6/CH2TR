# Judge Council — Presentation Handoff (Mohamed → Raşit)

Written by Mohamed (`mokamaleldin`, Judge Engineer) on 2026-12-10 for slides 6–7 of an earlier draft of the deck; the final five-slide deck has the judge protocol on slide 3 (`SLIDE_OUTLINE.md`), and the slide numbers below refer to the earlier draft. Details: `docs/judging.md`.
This file adds to `SLIDE_OUTLINE.md` / `SPEAKER_SCRIPT.md`; it does not replace them.

> **Status, 14 December 2026:** a live run exists. One judge (NVIDIA NIM `moonshotai/kimi-k3.1-pro`; Claude and Gemini
> were not run) finished all three rounds on the 100 human-labelled items after the deadline. `results/kappa_report.json`
> gives the κ between the human labels and the judge's final label: 0.2749 (95% CI 0.1033 to 0.4465, n = 60 FLORES+
> devtest items, warning band), shown on slide 3 as 0.275. The council (Fleiss') κ cannot be computed with one judge.
> The note below records the state before that run; its rule on mock numbers still holds.

> **Before the live run, no real judge results existed.** Live judging was blocked (`docs/open-items.md` items 2, 3, 5, 11, 13, 14, 15; the human-label lock, `BLOCKED.md` item 6, is done: locked 13 Dec 2026;
> `scripts/check_judge_readiness.py` lists what is left). Do not put
> any κ, percentage or verdict count on a slide until `results/kappa_report.json` exists from a live run. The mock
> run's numbers are synthetic (hash-based fake judges) and must never appear as findings. If the live run is not done
> by the presentation, say so plainly and show the method.

## Key messages (one line each)

1. **BLEU alone is not enough.** It counts word overlap with one reference. A translation that swaps who lent the
   painting to whom can keep most words; a correct rephrasing can lose them. Turkish morphology makes this worse.
2. **Blind judging.** Judges never see which translation is direct or pivot, which model made it, the English in
   between, the reference (until Round 3) or anyone else's vote.
3. **The A/B swap catches position bias.** Round 2 asks again in a new, separate call with A and B swapped. We map
   A/B back to DIRECT/PIVOT before comparing. "A then B" can be the same opinion; a real flip is bias or instability.
4. **Reference-aware Round 3.** FLORES+ references were translated from English and can be wrong. Round 3 shows the
   reference, asks the judge to check it against the Chinese first, and records conflicts. Its decision is shown next
   to the blind decision, never instead of it.
5. **A council, not one judge.** On FLORES+, NIM and Claude must agree; on our own diagnostics, Gemini joins and 2 of
   3 must agree. Any split becomes REVIEW for a human. We never pick a favourite provider.
6. **Kappa = agreement beyond chance.** Cohen's κ compares two raters (a judge with itself after the swap, two
   judges, or humans vs the council). Fleiss' κ does the same for the whole panel. 0 = chance, 1 = perfect. If
   everyone gives the same single label, κ is *undefined*, and we report it that way.
7. **Chinese→Turkish problems we ask about explicitly:** 把/被 (who did what to whom), dropped subjects, aspect
   (了/过/着) vs Turkish tense, measure words, names and transliteration, numbers and negation, Chinese 他/她 vs
   gender-neutral Turkish *o*, Turkish case suffixes, vowel harmony, evidentiality (-DI vs -mIş), and English calques
   that hint at meaning lost through the pivot. Turkish→Chinese uses its own checklist (measure words, forced
   他/她 choice, Simplified script).
8. **Data protection.** FLORES+ text never goes to Gemini or any free tier; every live provider needs a recorded,
   dated authorization; published files contain only ids, labels and hashes.

9. **Which numbers belong to which experiment.** The protocol planned **300 items** for the judges (250 frozen
   FLORES+ devtest sentences + 50 of our own diagnostic sentences), one direct and one pivot system as recorded by
   Raouf; the live run judged the **100 human-labelled items** (60 FLORES+ devtest, 40 diagnostics). The full
   FLORES+ devtest benchmark (1,012 sentences) and NTREX-128 (1,997 sentences, PR #9) are automatic-metric
   experiments. Never put an NTREX-128 or full-benchmark number on a judge slide, or a judge number on theirs.
10. **Human check.** Raşit Isaoglu (`Rxd3`; linguistics lead and native Turkish speaker, a team member rather than
   an independent annotator) labelled all 100 items blind (60 devtest + 40 diagnostics); the labels were hash-locked
   on 13 Dec 2026 (`results/human_blind_labels.sha256`) before any judge run; REVIEW 0.

## Suggested visuals

- Diagram: Round 1 (A=direct, B=pivot) → Round 2 (swapped, fresh call) → Round 3 (+ reference) → council → REVIEW queue.
- Worked example from our own diagnostics (never FLORES+): `diag_01`, 博物馆把这幅画借给了市政府。 — "The museum lent
  the painting to the municipality." A translation that reverses lender and borrower can share most words with the
  reference yet mean the opposite: exactly what the judges check first.
- When live results exist: figures from `figures/judging/` (each states direction, stratum and n): swap κ per judge,
  agreement matrix, council verdict distribution, position bias, REVIEW/conflict rates, human-vs-council confusion.

## Honest limitations for the slides

- The headline council has two judges (Gemini never sees FLORES+), so a single disagreement means REVIEW.
- Human labels are blind monolingual Turkish judgements (overall verdict + 1–5 fluency); the hop-2 EN→TR pass was
  not run. A sanity check, not bilingual calibration.
- Claude and Gemini cannot be run at temperature 0; consistency is measured by the swap instead.
- The new v2 prompts need Raouf's approval; otherwise the frozen v1 prompts are used.
- LLM judges can share blind spots (all were trained on similar web data) and can favour fluent text over faithful
  text; agreement between judges is not proof of correctness.
- With fewer than 100 human labels, or many REVIEW labels, the human-vs-judge κ has wide intervals; the report says
  how many labels were used.
- Diagnostic sentences are team-written and not yet native-checked; they are a separate stratum, never pooled.

---

# Mohamed's 60–90 second version (simple English)

"BLEU counts shared words with one human translation, so it can miss the most serious errors, like a sentence that
reverses who did what to whom. So we also use AI judges.

Each judge sees the Chinese sentence and two Turkish translations, A and B. It doesn't know which came from the
direct system and which went through English. Round 1 is this blind comparison. Round 2 asks again in a new request
with A and B swapped: a judge with a real opinion picks the same translation both times. If it doesn't, that is
position bias, and we measure it. Round 3 adds the human reference and asks the judge to check that reference
against the Chinese, because references can be wrong. We keep that decision beside the blind one.

No single judge decides. NVIDIA's model and Claude must agree; on our own test sentences Gemini also votes. Any
disagreement goes to REVIEW for a human.

To check the judges we use Cohen's kappa, which is agreement beyond chance between two raters, and Fleiss' kappa for
the whole panel, with confidence intervals. We also compare them with human labels that were locked before any judge
ran. [Real numbers only if the live run is done; otherwise: 'today I show the method; the live run is waiting for
approvals.']"

---

# Mohamed's talk notes (simple English, about 2 minutes)

**Slide 6 — How the judges work**

"Automatic scores like BLEU only count shared words with one human translation. That misses the errors we care
about most: a translation can reverse who did what to whom and still score well. So we also use AI judges.

Each judge sees the Chinese sentence and two Turkish translations, called A and B. It does not know which one came
from the direct system and which one went through English. It picks A, B, TIE, or REVIEW if it is not sure.

Then we ask again in a completely new request, with A and B swapped. If a judge really prefers one translation, it
should pick the same translation both times, even though the letter changes. If it doesn't, that is position bias,
and we measure it.

In the third round we also show the human reference translation, because FLORES+ references came from English and
can contain mistakes. The judge checks the reference against the Chinese first and tells us if they conflict. We
keep this decision next to the blind one; we never overwrite the blind decision.

We use a council: NVIDIA's model and Claude must agree on FLORES+ sentences. Gemini only sees our own test
sentences, never FLORES+. If the judges disagree, the item goes to REVIEW for a human."

**Slide 7 — How we check the judges**

"We measure agreement with Cohen's kappa and Fleiss' kappa. Kappa tells us how much judges agree beyond what luck
would give: zero is chance, one is perfect. We report confidence intervals, and if kappa cannot be computed, we say
'undefined' instead of making up a number.

We also compare the judges with human labels that were finished and locked with a hash before any judge ran, so the
humans could not be influenced by the judges.

[Only if live results exist: read the real numbers from `results/kappa_report.json` here.]
[If not: 'The live run is waiting for API access approvals, so today I am showing the method, not results.']

My part was building and testing this pipeline: strict checking of every judge answer, protection so restricted
data never reaches the wrong service, the statistics, and a full offline test with synthetic data."

**Likely questions**

- *Why not just one strong judge?* One model has its own biases; agreement between different families is evidence,
  disagreement is a signal for a human.
- *Why not temperature 0 everywhere?* Claude's API no longer accepts it and Gemini ignores it; the swap test measures
  consistency instead.
- *Is an AI judge reliable?* That is exactly what κ and the human comparison measure; we report it, including when
  it is weak.
- *Why is the human check not full calibration?* Nobody on the team reads Chinese, so Raşit, our blind annotator and a native Turkish speaker, judged the Turkish output
  only (monolingual). That measures something related but different; we call it a sanity check unless
  the professor accepts it.
- *Why only 100 items for the judge?* Judging costs API calls and every one needs a recorded data-use approval. The
  protocol planned 300 items (250 FLORES+ + 50 diagnostics); under the free-tier rate limit the live run judged the
  100 human-labelled items (60 FLORES+ devtest, 40 diagnostics) in all three rounds, the items that κ against the
  human labels needs; the automatic metrics cover the full 1,012-sentence benchmark.
- *What does REVIEW mean in the results?* The judges disagreed, flipped after the swap, or were unsure. It is not a
  failure and not a vote for either system; those items go to the human review list. A technical error is never
  turned into REVIEW: the run stops instead.
- *Could a judge be fooled by text inside the sentence?* Each input is fenced with a random marker and treated as
  data; inputs containing the marker are refused, and every answer must be strict JSON with fixed fields.
- *What if one provider fails half-way?* The run stops with a code, keeps every finished row, and continues with
  `--resume` only if nothing changed.
