# Judge Council — Presentation Handoff (Mohamed → Raşit)

For slides 6–7. Written by Mohamed (`mokamaleldin`, Judge Engineer) on 2026-12-10. Details: `docs/judging.md`.
This file adds to `SLIDE_OUTLINE.md` / `SPEAKER_SCRIPT.md`; it does not replace them.

> **No real judge results exist yet.** Live judging is blocked (`BLOCKED.md` items 2, 3, 5, 6, 11, 13, 14). Do not put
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

## Suggested visuals

- Diagram: Round 1 (A=direct, B=pivot) → Round 2 (swapped, fresh call) → Round 3 (+ reference) → council → REVIEW queue.
- Worked example from our own diagnostics (never FLORES+): `diag_01`, 博物馆把这幅画借给了市政府。 — "The museum lent
  the painting to the municipality." A translation that reverses lender and borrower can share most words with the
  reference yet mean the opposite: exactly what the judges check first.
- When live results exist: figures from `figures/judging/` (each states direction, stratum and n): swap κ per judge,
  agreement matrix, council verdict distribution, position bias, REVIEW/conflict rates, human-vs-council confusion.

## Honest limitations for slide 11

- The headline council has two judges (Gemini never sees FLORES+), so a single disagreement means REVIEW.
- Human labels are hop-2 EN→TR adequacy + Turkish fluency, not bilingual Chinese–Turkish judgments: a sanity check,
  not full calibration, unless the professor approves it.
- Claude and Gemini cannot be run at temperature 0; consistency is measured by the swap instead.
- The new v2 prompts need Raouf's approval; otherwise the frozen v1 prompts are used.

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
