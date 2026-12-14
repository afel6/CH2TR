# Contribution Records

This directory holds one contribution record per team member, named `<Name>_<student-id>_<github-login>.md`.
`git log -- contributions/` shows who edited each record.

## Team Index

| Member | Student ID | GitHub | Record |
|---|---|---|---|
| Abdalraouf Alkabir | 2309015482 | `afel6` | [Abdalraouf_Alkabir_2309015482_afel6.md](Abdalraouf_Alkabir_2309015482_afel6.md) |
| Almutesim Alakili | 220911336 | `Sam-Ali23` | [Almutesim_Alakili_220911336_Sam-Ali23.md](Almutesim_Alakili_220911336_Sam-Ali23.md) |
| Omar Alzyod | 2409015412 | `Devinci101` | [Omar_Alzyod_2409015412_Devinci101.md](Omar_Alzyod_2409015412_Devinci101.md) |
| Abdullah Gamal | 2309015819 | `abdu3061` | [Abdullah_Gamal_2309015819_abdu3061.md](Abdullah_Gamal_2309015819_abdu3061.md) |
| Mohamed Kamaleldin Eliwa | 2309015740 | `mokamaleldin` | [Mohamed_Kamaleldin_Eliwa_2309015740_mokamaleldin.md](Mohamed_Kamaleldin_Eliwa_2309015740_mokamaleldin.md) |
| Raşit Isaoglu | 2309015397 | `Rxd3` | [Rasit_Isaoglu_2309015397_Rxd3.md](Rasit_Isaoglu_2309015397_Rxd3.md) |

## What Each Record Contains

- **Role, student ID and GitHub login.**
- **Owned paths:** the parts of the repository the member was responsible for. Owning a path is not a claim to have
  written everything in it.
- **Deliverables and status:** one row per deliverable, with the PRs, commits or committed files behind it. A
  deliverable that was not done says so.
- **Credit notes:** where two members worked on the same deliverable, the record says who did which part.

## Attribution Rule

Do not credit work to a member solely because a file falls within that member's owned paths. Each deliverable entry
cites a merged PR, a commit or a committed file. Where a member specified or ran work that another member committed,
both records say so.

## Shared Work: Who Did What

| Work | Split |
|---|---|
| Metric code | Raouf wrote `src/ch2tr/evaluation/metrics.py` and the first `scripts/04_eval_metrics.py` (`8df99f3`); Abdullah added multi-beam support, the bootstrap-key fix and per-row `num_beams` validation (PRs #1, #3). |
| FLORES+ data | Raouf wrote the loader, the `test_300` builder and the leakage-audit code (`8df99f3`). Almutesim ran the gated preparation, committed the split ids, split manifest and audit result (PR #5), and supplied FLORES+ privately for the translation runs and the judge run (never committed). |
| Translation runs | Omar built the pipelines and ran every FLORES+ translation on his RTX 3060 (PRs #2, #11). Raouf added the handoff manifest that hashes Omar's 38 result files (`4107bb3`, PR #8). |
| METEOR, COMETKiwi, COMET-DA | Abdullah scored them: FLORES+ in `6df1fa6` (PR #18); NTREX-128 COMET committed by Raouf on his behalf (`fb6918e`, PR #9). |
| NTREX-128 second test set | Raouf ran it and wrote the report (PRs #9, #17); the COMET columns are Abdullah's. |
| Judge code | Raouf wrote the three-round runner and council rule (PR #6). Mohamed added hardening, statistics, the calibration gate, the judge-input builder and the readiness checker (six commits on PR #10); Raouf merged `main` into PR #10 and made its final fixes before merging it. |
| Human evaluation | Raouf built the blind template and export tooling (PR #8, reviewed by Mohamed) and exported the labels (PR #13). Raşit labelled all 100 pairs. |
| Live judge run and κ | Raouf ran the NIM judge and computed the κ (PRs #21, #23 to #27) with Mohamed's statistics code; he also ran the exploratory judges (PRs #28, #33). |
| After the deadline (not in the submission tag) | Raouf merged the Jev client into Mohamed's disabled Jev guard and ran it once (PR #41), then added the post-grade corrections and recompute scripts (PR #42). Commit counts below stop at `f2c25a9`, before both. |
| Presentation | Raşit built the deck and rewrote the slide outline and speaker script (PRs #14, #15, #16, #19). Raouf revised the judge-status wording (PRs #22, #24, #26, #27) and the two-minute timing (PR #30). |
| Diagnostics analysis | Raşit wrote `analysis/` (`74af45e`, PR #14); Raouf made later wording fixes (`036faca`, PR #17). |

## Commit Counts

Counts on `main` at `f2c25a9` (merge of PR #39, 14 December 2026, 07:05 TST), from `git shortlog -sn --no-merges f2c25a9`
and `git shortlog -sn --merges f2c25a9`, which apply the repository's `.mailmap`. Author names map to members as follows: `afel6` and `Raouf` are Abdalraouf
Alkabir; `Devinci101` is Omar Alzyod; `mokamaleldin` is Mohamed Kamaleldin Eliwa; `Rxd3` and `Rasit isaoglu` are Raşit
Isaoglu; `Abdullah Gamal` and `abdu3061` are Abdullah Gamal; `Almutesim Alakili` is Almutesim Alakili.

| Member | Non-merge commits | Merge commits |
|---|---:|---:|
| Abdalraouf Alkabir | 98 (95 `afel6`, 3 `Raouf`) | 42 (25 `Raouf`, 17 `afel6`) |
| Omar Alzyod | 15 | 0 |
| Mohamed Kamaleldin Eliwa | 6 | 0 |
| Raşit Isaoglu | 9 | 8 |
| Abdullah Gamal | 5 (4 `Abdullah Gamal`, 1 `abdu3061`) | 3 |
| Almutesim Alakili | 2 | 1 |

The 95 `afel6` commits include `fe6929b` (10 December 2026, NTREX-128 results). It is Raouf's work: he pushed it
from a borrowed laptop (host name `MOH`, since returned) that was signed in to the GitHub account `MDXFLAME23`. That
account belongs to the laptop's owner, who is not a team member. `.mailmap` maps that identity to `afel6`, so
`git log` and `git shortlog` credit Raouf (`git log --format='%an <%ae>'`, which ignores `.mailmap`, still shows the
original identity). `772a034` reverts the commit and `a95d229` recommits the same patch under `afel6` (same
patch-id). History was not rewritten, so GitHub's contributor list still shows the account
([decision log](../docs/decisions.md)).

The counts reflect integration, not effort. Raouf was the integration lead: he merged 24 of the 37 merged PRs on GitHub
and brought in PR #18 by a local merge; his 17 `afel6` merges are mostly `main` merged into feature branches to keep
them current and resolve conflicts (for example `e7d6ef8` and `ae021fa` on PR #10). He also wrote the scaffold, the README and the final report, and ran
the live judge. Raşit merged his own eight PRs (#14, #15, #16, #19, #35, #36, #38 and #39), Abdullah merged PRs #1, #3 and #4, and Almutesim merged
PR #5; PR #7 was not merged, and PR #37 was still open at `f2c25a9`. Some work reached `main` through files a member handed over rather than through that
member's own commits: Abdullah's NTREX-128 COMET scores (`fb6918e`) and Raşit's completed label sheet (exported in
PR #13). FLORES+ text from Almutesim is never
committed, by the dataset's terms. Each record cites the PRs, commits and files behind every deliverable.
