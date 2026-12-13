# CH2TR — Member 3 Presentation Handoff & Q&A Prep

- **Presenter:** Omar Alzyod (`2409015412`, `Devinci101`) — Member 3, Translation Pipelines Engineer
- **Presentation Date:** Monday, December 14, 2026 (COE025 — Natural Language Processing, Istinye University)
- **Figures Directory:** `figures/member3/` (14 aggregate PNG/SVG figures; zero restricted text)

---

## 1. Q&A backup pitch (Omar's role; not part of the timed two-minute talk in SPEAKER_SCRIPT.md)

> "Hi everyone, I'm Omar Alzyod, the Translation Pipelines Engineer for CH2TR. My responsibility was to engineer and run the reproducible GPU translation pipelines comparing direct Simplified Chinese-to-Turkish translation against two-hop English-pivot translation.
>
> I built revision-pinned inference adapters for six pretrained Hugging Face checkpoints across three architectures — NLLB-200-600M, M2M100-418M, and the Helsinki-NLP OPUS-MT chain — with isolated run manifests, CUDA-synchronized latency and VRAM telemetry, and 33 automated unit tests.
>
> Locally on an RTX 3060 under a frozen FP32, batch-size-8 protocol, I executed 34 verified experimental runs (33 primary/ablation/exploratory runs plus 1 supplementary latency reproduction) totaling 11,102 predictions and 6,056 stored intermediate English translations across the official 1,012-sentence FLORES+ devtest benchmark, the 300-sentence greedy-versus-beam-4 ablation, an exploratory beam-8 sweep, and our 60 team diagnostics — with zero empty outputs or validation errors.
>
> Three main findings emerged from automatic sacreBLEU and chrF++ evaluation. First, **OPUS-MT English Pivot** was the strongest and fastest system overall at **14.04 BLEU** and **43.26 chrF++** (`7.49` sentences/sec). Second, **pivoting is model-dependent**: English pivoting helped NLLB by `+1.95` corpus chrF++ (sentence-level mean `+1.87`) (`p < 0.001`), whereas Direct beat Pivot on M2M100 by `+1.07` corpus chrF++ (sentence-level `+1.04`) (`p < 0.001`). Third, **beam 4 beat greedy on point scores for all five systems (chrF++ gain significant for three)**, while exploratory **beam 8 showed diminishing returns** and degraded NLLB Direct. Next, I'll hand over to the evaluation and analysis teammates for neural metrics, LLM judging, and linguistic error analysis."

---

## 2. Detailed Technical Follow-Up (If Professor Probes Deeper)

1. **Architecture & Revision Pinning:** Every run pinned both model and tokenizer snapshots to verified 40-character Hugging Face commit SHAs (`--pin-verified-revisions`), enforced `model.eval()`, `torch.inference_mode()`, `do_sample=False`, `max_new_tokens=512`, and explicit language-code validation (catching `cmn_Hans` vs. `zho_Hans` on NLLB and validating `>>cmn_Hans<<` = token ID 5 on `opus-mt-en-zh`).
2. **Direct vs. Pivot Architecture:**

```mermaid
flowchart LR
    ZH["Simplified Chinese Input (FLORES+ cmn_Hans)"] --> D1["Direct Path: NLLB-600M or M2M100-418M (zh -> tr)"]
    ZH --> P1["Pivot Hop 1: NLLB / M2M100 / OPUS zh-en (zh -> en)"]
    P1 --> EN["Saved Intermediate English (intermediate_en.jsonl)"]
    EN --> P2["Pivot Hop 2: NLLB / M2M100 / OPUS tc-big-en-tr (en -> tr)"]
    D1 --> TR["Final Turkish Hypothesis (predictions.jsonl)"]
    P2 --> TR
```

3. **How Beam Search Works:** At each decoding step, greedy search (`beam=1`) keeps only the single highest-probability next token, which can miss globally better sentences. Beam search (`beam=k`) maintains the top `k` partial hypotheses ranked by cumulative log-probability (`beam=4` official protocol; `beam=8` exploratory). Joint paired bootstrap on `test_300` (`n=250` FLORES+) confirmed significant `beam=4 − beam=1` gains for NLLB Pivot (`+1.64`, `p < 0.001`), M2M100 Pivot (`+1.00`, `p = 0.0013`), and NLLB Direct (`+1.34`, `p = 0.0040`), whereas **all five `beam=8 − beam=4` 95% CIs crossed zero** (`p >= 0.467`, `Holm-5 = 1.000`). Notably, NLLB Direct corpus chrF++ dropped `−0.76` at `beam=8` while its unweighted sentence-level mean was `+0.11` (`p = 0.725`): corpus chrF++ weights long outputs heavily (3 runaway 511-token outputs found in Step 11), whereas unweighted sentence chrF++ gives each of the 250 items equal `1/250` weight.
4. **Why Both BLEU and chrF++ Are Reported:** BLEU measures word-level n-gram precision (sensitive to exact surface forms), while chrF++ (`word_order=2`) combines character n-grams with word unigrams/bigrams. Because Turkish is highly agglutinative (one root can carry multiple case, tense, and possessive suffixes), a single suffix mismatch makes a whole word miss in BLEU, whereas chrF++ still credits the matching stem and partial morphology.
5. **Why Diagnostic References Were Excluded:** Our 60 team-created diagnostic items (`diag_01..50`, `rev_01..10`) are designed for targeted linguistic MQM analysis by Rasit; their reference translations have not yet completed external native-speaker verification, so the protocol strictly excludes them from headline FLORES+ scores.
6. **Why Paired Bootstrap Matters:** Point estimates alone can reflect random sentence sampling noise. Paired bootstrap (`3,000` resamples, `seed=42`) resamples the **same sentences** together across two systems, canceling out sentence-difficulty variance to produce tight 95% confidence intervals and p-values (showing, for example, that `nllb_direct` vs. `m2m100_pivot` is a statistical tie at `p = 0.990`, while `opus_pivot` beats every rival at `p < 0.001`).
7. **GPU Memory Incident & Verified Supplementary Reproduction:** During the first official run (`nllb_direct` `devtest_1012`), PyTorch `peak_allocated_mb` was `4,212.5` MiB while PyTorch reported `peak_reserved_mb` spiked to `24,620` MiB (allocator reservation spilling into Windows WDDM shared host memory — not physical VRAM — and slowing latency to `1.096` s/sent). Restarting Python with `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` dropped `nllb_pivot` reported reserved memory to `4,776` MiB (`1.10x` allocated) and all remaining runs finished cleanly. A subsequent isolated supplementary reproduction of `nllb_direct` (`devtest_1012` beam=4, `expandable_segments:True`) produced **1,012/1,012 identical hypotheses (exact string match after whitespace stripping)** (`100%` match) in `183.13` s vs. `1,109.51` s (**`6.06×` speedup**, `5.53` vs. `0.91` sent/s; allocated `4,210.9` MiB, reported reserved `4,636.0` MiB) while preserving the frozen official artifact unmodified. Because a fresh process and allocator flag were applied together, we do not claim the allocator flag alone caused the speedup.

---

## 3. Core Numbers Cheat Sheet (Official FLORES+ `devtest_1012`, n = 1,012, Beam = 4)

| System | BLEU (13a) | chrF++ (wo=2) | Throughput (sent/s) | Peak Alloc VRAM (MiB) |
|---|---:|---:|---:|---:|
| **OPUS-MT Pivot** | **14.04** | **43.26** | **7.49** | **1,464** |
| **NLLB Pivot** | 11.69 | 40.78 | 2.43 | 4,358 |
| **M2M100 Direct** | 10.95 | 40.04 | 4.21 | 2,555 |
| **NLLB Direct** | 10.36 | 38.83 | 0.91* | 4,213 |
| **M2M100 Pivot** | 10.22 | 38.97 | 2.35 | 2,490 |

*\*Memory-pressure confounded (reported `24,620` MiB allocator reservation); isolated supplementary reproduction achieved `5.53` sent/s (`183.1` s, `4,636` MiB reported reserved, `1,012/1,012` identical hypotheses).*

---

## 4. Likely Professor Questions & Concise Technical Answers (22 Q&As)

1. **Why Chinese and Turkish?**
   They are typologically distant (isolating SVO Chinese vs. agglutinative SOV Turkish) with relatively scarce direct parallel training data compared to English-centric pairs, making `zh -> tr` an ideal testbed for direct vs. English-pivot trade-offs.

2. **Why use English as the pivot language?**
   Both Chinese–English and English–Turkish have orders of magnitude more public parallel bitext than direct Chinese–Turkish, so English is the standard high-resource bridge in production and academic MT.

3. **What is direct translation vs. pivot translation?**
   Direct translation decodes Turkish tokens straight from encoded Chinese in a single forward pass. Pivot translation translates Chinese into an intermediate English string first, then runs a second independent translation pass from English to Turkish.

4. **What is error propagation in pivot translation?**
   Any lexical ambiguity, omission, or mistranslation introduced in Hop 1 (`zh -> en`) is locked into the intermediate English text and cannot be recovered by Hop 2 (`en -> tr`), which never sees the Chinese source. Saving `intermediate_en.jsonl` lets our linguistic analyst (Rasit) attribute errors to Hop 1 vs. Hop 2.

5. **Why use pretrained models instead of training from scratch?**
   Training competitive `zh-tr` NMT models from scratch requires tens of millions of parallel sentences and multi-GPU clusters beyond course scope; evaluating widely used pretrained open-weight checkpoints isolates architectural and pivoting differences cleanly.

6. **Did you fine-tune any model?**
   No. All five systems use frozen pretrained Hugging Face checkpoints with zero weight updates, fine-tuning, or LoRA adapters, strictly following our frozen experimental protocol.

7. **What are the architectural differences between NLLB-200, M2M100, and OPUS-MT?**
   NLLB-200-distilled-600M covers 200 languages in a single 600M-parameter model (English-heavy bridge training); M2M100-418M covers 100 languages in 418M parameters with explicit non-English mined pairs; OPUS-MT chains two dedicated bilingual MarianMT models (`opus-mt-zh-en` + `opus-mt-tc-big-en-tr`), concentrating all capacity on one language pair per hop.

8. **Why did OPUS-MT Pivot outperform both larger multilingual models?**
   Our data show it led both BLEU (`14.04`) and chrF++ (`43.26`, `p < 0.001` vs. all rivals) as well as Raouf's independent NTREX-128 benchmark. A plausible hypothesis is that dedicated bilingual models avoid multilingual capacity dilution and benefit from strong `zh-en` and `en-tr` training corpora, though our experiments observe the performance gap rather than ablating pretraining data.

9. **Is pivot translation always better than direct translation?**
   No — our results explicitly disprove that generalization. On NLLB-600M, Pivot beat Direct (`+1.95` corpus chrF++ (sentence-level mean `+1.87`), `p < 0.001`), whereas on M2M100-418M, Direct beat Pivot (`+1.07` corpus chrF++ (sentence-level `+1.04`), `p < 0.001`). The same opposite pattern replicated on Raouf's NTREX-128 benchmark (`n = 1,997`).

10. **How does beam search work?**
    Instead of committing greedily to the single highest-probability token at each step (`beam=1`), beam search tracks the `k` highest-scoring partial sequences in parallel and selects the best completed hypothesis.

11. **Why can a larger beam (`beam=8`) reduce corpus scores without a significant sentence-level drop?**
    Corpus BLEU and corpus chrF++ micro-average n-gram precision across all output tokens, so even a few runaway repetitive outputs (Step 11 verified 3 runaway low-diversity outputs of 508+ tokens, longest 511, in NLLB Direct `beam=8` over all 300 `test_300` items) disproportionately penalize corpus precision (`−1.13` BLEU, `−0.76` corpus chrF++). On unweighted sentence-level chrF++ (1/250 weight per item), none of the five `beam=8 − beam=4` differences was statistically significant (smallest `p = 0.467`, all five CIs cross zero), so this exploratory sweep shows no significant gain from `beam=8`; `beam=4` was fixed as the official setting before any run (`experiments/PROTOCOL.md` §4).

12. **What is sacreBLEU?**
    A standardized, reproducible implementation of BLEU (modified n-gram precision with brevity penalty) that fixes tokenization (`13a` for Turkish, `zh` for Chinese) and emits a versioned signature (`sacrebleu==2.6.0`).

13. **What is chrF++?**
    An F-score combining character n-grams (up to 6-grams) with word unigrams and bigrams (`word_order=2`).

14. **Why is chrF++ especially relevant for Turkish?**
    Turkish is agglutinative: rich case, tense, negation, and possessive suffixes attach to stems. Word-based BLEU penalizes a near-correct inflected word as a complete miss, whereas chrF++ gives partial credit for matching stems and morphemes.

15. **What makes your experiments reproducible?**
    Exact 40-character Hugging Face commit SHAs pinned for all 6 models and tokenizers, deterministic decoding (`do_sample=False`), Python `3.12.10` + `sacrebleu==2.6.0`, SHA-256 hashes of every input, prediction, and intermediate file in isolated `run-manifest.json` files, and Raouf's independent RTX 5070 Ti reproduction achieving `8/8` bit-for-bit identical pivot `intermediate_en_sha256` hashes (the 5 direct runs have none; `results/ntrex128/REPORT.md` §5).

16. **How did you verify the FLORES+ dataset without leaking gated text?**
    Almutesim committed text-free ID and NFC-hash manifests (`data/splits/*.ids.jsonl`) and a `ZERO_OVERLAP_VERIFIED` leakage audit (PR #5). I ran a local PowerShell check outside Antigravity confirming 100% ID and hash alignment for `devtest_1012` (`1,012`) and `test_300` (`300`), and automated tests (`test_gemini_flores_guard.py`) guard against leaking CJK text into docs or GitHub.

17. **What is paired bootstrap resampling?**
    We resample `n` sentence indices with replacement `3,000` times (`seed=42`), compute the mean sentence-level `chrF++` difference `A - B` on each resample, and take the 2.5th and 97.5th percentiles as the 95% confidence interval.

18. **What does a confidence interval containing zero mean?**
    It means the observed difference is compatible with zero effect under sentence-sampling variation at the 95% confidence level — for example, `m2m100_pivot` vs. `nllb_direct` on `devtest_1012` (`+0.0087`, 95% CI `[-0.55, +0.58]`, `p = 0.990`), so we cannot claim one outperforms the other on sentence chrF++.

19. **Why were the 50 diagnostic sentences excluded from automatic scores on `test_300`?**
    Their references were drafted by the team and have not yet passed external native-speaker verification, so our frozen protocol forbids pooling them with official FLORES+ scores. All `test_300` BLEU/chrF++ scores use only the 250 FLORES+ items.

20. **How did you handle the GPU memory incident during `devtest_1012`?**
    During `nllb_direct`, PyTorch active allocations stayed at `4.2` GB, while PyTorch reported allocator reservations spiked to `24.6` GB (spilling into Windows shared host memory, not dedicated physical VRAM). After restarting with `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, all remaining runs completed smoothly (`nllb_pivot` reported `4.8` GB reserved). An isolated supplementary reproduction of `nllb_direct` confirmed `1,012/1,012` identical hypotheses (exact string match after whitespace stripping) at `6.06×` speedup (`183.1` s vs. `1,109.5` s; `5.53` sent/s; `4,636` MiB reported reserved) while preserving the frozen official artifact. We note that restart and allocator flag changed together, so we do not claim the allocator setting alone caused the improvement.

21. **What did you personally implement versus reuse from teammates?**
    I personally implemented the translation run isolation, CUDA/VRAM telemetry, revision pinning, language/script safety guards, 33 translation unit tests, 12 Member 3 figures, and standalone PowerShell runbooks, and executed all 33 GPU translation runs (10,090 predictions). I reused Abdullah's merged `scripts/04_eval_metrics.py` for preliminary scoring, Almutesim's verified FLORES+ splits, and cited Raouf's independent NTREX-128 benchmark for cross-dataset comparison.

22. **What would you improve with more time or resources?**
    First, fix `_count_max_new_token_hits` in a post-project version to strip `pad_token_id` before checking `eos_id` (Step 11 verified that `8, 8, 16, 24` manifest flags corresponded to only `1, 1, 2, 3` retokenized outputs `>= 508` tokens). Second, isolate allocator vs. session-restart effects experimentally on Windows WDDM. Third, with Abdullah's COMET-DA/COMETKiwi values (`results/comet_meteor/flores_all_systems_comet_meteor.csv`, PR #18; no CIs) and Raşit's blind human labels now in hand, and once LLM judge verdicts and the outside native check of the provisional MQM tags exist, combine them with our lexical metrics to test whether OPUS-MT's advantage holds semantically and faithfully as well as lexically.
