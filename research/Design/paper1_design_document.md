# Paper 1 — Design Document & Pre-Registration

**Working title:** *Does Confidence Survive a Change of Script? A Diagnostic Benchmark for Trust-Signal Transfer in Frozen-LLM Document Extraction*

**Version:** 0.3 (design — pre-code, pre-registration draft) · supersedes v0.2
**v0.3 changes:** (1) split the design into an explicit **Mechanism test** (clean causal identification) vs an **Ecological/deployment test** (external validity) — they answer different questions and neither "proves" the other; (2) **per-signal transfer analysis is the primary/core analysis; fused-per-group is secondary/supplementary** (ExtractConf-style deployment comparison only); (3) tightened the matched-pair causal story, the numeral-stratum evidentiary status, and the interaction-power requirement.
**Status:** NOT yet registered. Register on OSF only after the Predictions Table (§9) and Analysis Plan (§11) are final (Phase 1 step 1.7).
**Program:** *The Transferability of Trust Signals* — Paper 1.
**One-line purpose:** Build the first instrument that measures whether a *frozen* LLM's trust signals survive a **change of script**, and use it to test whether *task-independence* is the property that governs that survival.

> **Design principle (load-bearing).** The contribution is the **measurement instrument and what it reveals**, not a particular result. Every section is written so the paper is publishable whether the central hypothesis is confirmed *or* falsified. This is not a slogan: a verified neighbor (ExtractConf, §8) found that task-dependent signals *do* transfer across English layouts — so falsification of the cross-script prediction is a live possibility, and the design must pay off either way.

---

## 0. What changed in v0.2 (and why) — read this first

Phase-0 verification (`phase0_novelty_findings.md` v2) confirmed two real neighbors that force a re-scope:

- **ExtractConf** (Kumar, arXiv 2606.24420, Oral @ RobustifAI/IJCAI-ECAI 2026) already built a multi-signal confidence engine for OCR→LLM document extraction **and showed within-language cross-domain transfer** (DocILE invoices → CORD receipts), finding that OCR/spatial *and* internal signals transfer across **same-script** layouts. → **Cross-layout transfer is no longer novel; it is now our foil.**
- **Jang et al.** (*Confidence is Not Universal*, ICML 2026) established the reasoning-vs-evidence-localization confidence dichotomy **in text, via fine-tuning**. → Our task-dependent/independent contrast is conceptually adjacent; novelty must come from **document modality + frozen models + script change**, not the dichotomy itself.

**The re-scoped spine:** the novel axis is **cross-SCRIPT transfer of a frozen calibration map** (Latin ↔ Bengali), with task-dependence isolated causally. Cross-*lingual* transfer in text is partly done (Shared Doubt, MKA — both text, neither transfers a frozen map under script change); **cross-script in documents is open.** The mechanistic reason it should differ: OCR confidence and bounding-box coordinate grids are **script-bound**, while the model's own value-distribution is not.

### 0.1 Framing anchor — lock this before writing anything else

Two ways to describe this paper exist, and they are **not** equivalent:

- **(A) A direction-specific empirical claim:** *"A trust rule learned on English documents also works on Bangla documents."* Narrow, one-off — its scientific value ends the moment a reviewer asks "why should I care about this specific pair?"
- **(B) A mechanism claim:** *"**Task-independence is the property that determines whether a trust signal survives a change of script** — English→Bangla is the first rigorous testbed of that property, not the finding itself."*

**H1 below is already written as (B).** Read it again: *"signals computed from task-independent evidence... retain... whereas signals computed from task-dependent evidence... degrade."* That is a claim about a *property of signal type*, phrased so it would hold for any script pair — not "English rule, Bangla target." (A) is a **corollary** of (B), not the thesis.

Pinning this explicitly matters because the *intuitive* way to talk about the work — in a hallway conversation, a slide, a first abstract draft — pulls toward (A); it is more concrete and easier to say in one breath. That pull is a real risk, not a hypothetical one: an abstract or intro that drifts into "we show English rules transfer to Bangla" undersells the paper into a vertical-application demo, and reopens exactly the "why does this matter beyond one NGO's deployment" question the program already closed (program-level rule: *universal method, low-resource is the validation edge — never the reverse*). **Every future piece of prose for this paper — abstract, intro, pitch, slide — is checked against (B). If it reads like (A) alone, rewrite it.**

---

## 1. Instantiated Hypotheses

**H1 (primary — script change).** In an OCR→LLM KIE pipeline on a *frozen* LLM, a calibration map fit on a source script and **frozen** retains calibration and selective-prediction quality on a **different-script** target when built on **task-independent evidence** (the model's distribution over / samples of the extracted *value*), but **degrades** when built on **task-dependent evidence** (OCR-internal / glyph-recognition / layout / positional state).

**H1a (same-script foil — reproduce ExtractConf).** Under **same-script layout/domain shift**, *both* signal types transfer (small gaps for both). *Predicting this is a control: if task-dependent signals fail to transfer even within-script, we cannot reproduce ExtractConf and the instrument is broken, not the hypothesis.*

**H1b (the divergence — the actual result).** The signal-type transfer gap appears **specifically under script change**, not under same-script layout shift. Formally: `gap_diff(cross-script) ≫ gap_diff(same-script) ≈ 0`, where `gap_diff = Δ(task-dependent) − Δ(task-independent)`.

**H1c (matched-mechanism causal isolation).** Holding the *mechanism* fixed (agreement across two minimally-different reads) and varying only the evidence it inspects — **value string** (task-independent) vs. **position/box** (task-dependent) — the value-variant survives script change and the position-variant does not, isolating task-dependence as the cause rather than an artifact of comparing different signal families.

**H1d (script-generality — secondary/optional).** The H1b divergence is a property of *script change*, not of Bengali specifically: it reproduces for at least one additional non-Latin script. *(Optional for Paper 1; see §12 scope.)*

**Two tests, two "primary" directions — do not conflate (resolves a v0.2 tension).** This paper runs two complementary tests that answer *different* questions, so each has its own "primary" setup:
- **Mechanism test (the paper's heart, H1b/H1c):** a **within-document** script contrast (numeral stratum, §5.3). Here "direction" is Western→Bengali *glyphs inside the same document*, holding domain/layout/capture constant. This is the clean causal identification of whether a signal's calibration relationship is intrinsically script-bound. It uses **no** English corpus at all.
- **Ecological / deployment test (external validity, RQ4):** fit **M** on an **English/Latin corpus** (high-resource, abundant labels), freeze, evaluate on a **Bangla corpus** (low-resource) — the direction an organisation with lots of English data and little labeled Bangla actually faces. This is realistic but confounds script with domain/field-type (§5.3), so it is reported as ecological evidence, **never** as proof of the mechanism.

The reverse deployment direction (fit Bangla → evaluate English) is secondary and answers RQ5 (symmetry) only.

**H1 has two distinct, separately-tracked failure modes — do not conflate them.** A frozen map can fail cross-script in two different ways, and §5.6 tracks both so we know *which* occurred, not just *that* something broke:
1. **Discrimination collapse (AUC drop):** the signal itself stops separating correct from incorrect Bangla extractions — the underlying relationship, not just its scale, has broken.
2. **Calibration-only failure (ECE increase, AUC preserved):** the signal still ranks correct vs. incorrect Bangla extractions correctly, but the frozen *probability* mapping is off — e.g., "OCR confidence 90%" meant "95% likely correct" in English but only "70% likely correct" in Bangla, because Bengali's compound-glyph (যুক্তাক্ষর) confusion patterns differ from Latin's. This failure mode is *recoverable* by target recalibration (M\*, §5.4) — a strictly weaker failure than (1).

We predict task-dependent signals show **both** failure modes cross-script (OCR confidence is anchored to a script-specific confusion matrix, so both its ranking and its scale are script-bound); task-independent signals are predicted to show **neither** — not because logprob/entropy are unaffected by OCR quality (they are downstream of whatever text the model reads, and should degrade when the document is genuinely hard to read), but because their relationship to correctness is not *mediated by a separate, script-specific external confidence subsystem*. This is not assumed true — it is exactly what H1c's matched-mechanism control and the numeral-script stratum (§5.3) are designed to determine.

**Falsification is defined and publishable (§10):** if task-independent also fails cross-script, or task-dependent also survives cross-script, or the matched pair shows no separation, each is a defined outcome.

---

## 2. Research Questions

> **Read the RQs through the two-test lens (§1):** RQ2 is the **mechanism** question (clean, within-document); RQ4 is the **ecological/deployment** question (realistic, cross-corpus). RQ1/RQ3 are the controls that make the mechanism claim causal. A confirmatory *mechanism* result plus a *directionally consistent but noisier* ecological result is the target; the two are reported separately.

- **RQ1 — Same-script foil (control).** Under same-script layout/domain shift, do both signal types transfer, reproducing ExtractConf's regime? *(Establishes the instrument works and sets the comparison floor.)*
- **RQ2 — Core mechanism: script change.** When source and target differ in **script** (within-document, content held constant), do task-independent signals keep their frozen-map calibration while task-dependent signals collapse?
- **RQ3 — The divergence is about script, not shift magnitude.** Is the signal-type gap specifically tied to *script change* rather than to *any* distribution shift? (Tested via the same-script-vs-cross-script interaction.)
- **RQ4 — Ecological/deployment payoff.** In the realistic English-corpus→Bangla-corpus setting with the source-fit map frozen, which signal type yields better selective prediction (risk–coverage / accuracy at a fixed human-deferral budget) on the Bangla target — the quantity organizations deploying in a new script actually need?
- **RQ5 — Direction/asymmetry (secondary).** Is transfer symmetric (Latin→Bengali vs Bengali→Latin), or does calibrating in the high-resource script and deploying in the low-resource one behave differently from the reverse?

---

## 3. Trust-Signal Taxonomy

Signals are classified by **the evidence their computation consumes**, not where they sit in the stack.

### 3.1 Task-dependent (surface / glyph / layout / OCR-internal)
1. Aggregated per-character/token **OCR confidence** over the field span.
2. **Bounding-box geometry / layout** features (position, size, alignment regularity).
3. **Positional agreement across two reads** — do the reads agree on *where* the field is? *(task-dependent half of the matched pair, §5.2)*
4. **Local image quality** at the field region (normalised Laplacian sharpness — as in ExtractConf).
5. OCR **detection/recognition** score.

### 3.2 Task-independent (model-internal / distributional over the value)
1. **Sequence uncertainty** of the value (length-normalised log-prob, token entropy from the frozen LLM).
2. **Value self-consistency** across N stochastic samples.
3. **Semantic-entropy-style** clustering over sampled values.
4. **Verbalized confidence** for the value.
5. **Value-string agreement across two reads** — do the reads agree on the *value*? *(task-independent half of the matched pair, §5.2)*

> 3.1.3 and 3.2.5 are deliberately the **same mechanism** (two reads + agreement), differing only in *what* is compared. That is the experiment (§5.2).

---

## 4. Operational Criterion for Classifying a Signal

**Task-dependent** if its computation references, as input, *any* of: pixel/image content, OCR-internal scores, glyph-recognition state, or spatial/layout/positional information specific to the document's surface form.

**Task-independent** if it references *only* the LLM's distribution over — or samples of — the extracted **value** (the semantic output), with no surface/layout/OCR-internal input.

**Adjudication test (fixed before data; bridge to Paper 2):** *"Would this signal be computable, by the same definition, in a non-document task such as RAG answer extraction?"* Yes → task-independent. Requires document-surface inputs → task-dependent. Reviewer disputes are answered by this rule **plus** the matched-mechanism control (§5.2).

---

## 5. Experimental Design

### 5.1 Factors, conditions, and the two-test structure
- **Factor 1 — Signal type:** {task-dependent, task-independent}, analysed **per individual signal** (primary; §11), not only as fused groups.
- **Factor 2 — Shift condition**, organised under the two tests:

**Mechanism test (clean identification — the core):**
  - **ID** (source = target): baseline calibration quality.
  - **Same-script layout shift (FOIL / control):** English invoices → English receipts (DocILE→CORD). *Reproduces ExtractConf; prediction = both signal types transfer.*
  - **Within-document cross-script (NOVEL):** Western↔Bengali glyphs inside the *same* bilingual documents, domain/layout/capture held constant (§5.3). *Prediction = task-independent transfers, task-dependent collapses.*

**Ecological / deployment test (external validity — RQ4):**
  - **Cross-corpus cross-script:** English corpus → Bangla corpus, field-type stratified. Realistic but script-confounded-with-domain; reported as ecological evidence only.

- The same-script foil is **required**, not optional: it is the control that lets us attribute the within-document cross-script collapse to *script* rather than to *shift in general* (RQ3). The two tests are analysed and reported **separately**; a clean mechanism result is never inferred from the ecological result, nor vice versa.

### 5.2 The matched-mechanism control (the core rigor) — reframed as causal isolation
**What it is and is not.** This is **not** ExtractConf's Hunter–Mapper design (two asymmetric prompts whose disagreement is *fused* to *boost* a confidence score). It is a **controlled experiment**: one mechanism — agreement across two reads — split into two variants that differ *only* in the evidence inspected, used as a **controlled variable** to identify *the cause* of calibration-map degradation under shift, with the model held **frozen**.
- **Position variant (task-dependent):** agreement of the two reads on the field's bounding box / location.
- **Value variant (task-independent):** agreement of the two reads on the field's value string.

**Why the pair is predicted to separate cross-script (tightened causal story).** The mechanism is *not* merely "coordinate grids are script-bound." It is that the OCR localizer's *reliability* is itself script-dependent: in the lower-resourced script the engine systematically mis-segments and mis-localizes (compound glyphs / যুক্তাক্ষর split or merge unpredictably), so "the two reads agree on position" stops tracking "the extraction is correct" — the *agreement→correctness link*, i.e. the calibration relationship, breaks. Value-agreement, by contrast, tracks the frozen model's *semantic* stability over the value, which is not routed through a script-specific localizer, so its agreement→correctness link is predicted to survive. The matched pair holds the mechanism (two-reads agreement) and compute cost fixed; only the inspected evidence differs — so a separation isolates *task-dependence*, not a confound.

**The two reads must be *minimally* different (design decision, grounded in Phase-0 §F).** The two reads are **two stochastic extraction passes of the same frozen LLM over the *same* OCR output** (temperature > 0; each pass self-reports value + attended region, à la ExtractConf's neighbouring-text→bbox). They differ only in LLM sampling noise — so the *only* thing separating the two variants is value-vs-position.
- **Why not two OCR engines (Tesseract vs PaddleOCR) as the two reads?** Because swapping engines changes recognition *and* localisation *and* confidence simultaneously — many confounds at once. That belongs to the **parser-diversity robustness axis** (§5.5), **not** the matched control. Using it here would let a reviewer say the control controls nothing.
- *Open empirical question (resolved in the MVE, not assumed):* whether a frozen LLM self-reports an attended region reliably **in Bengali** (ExtractConf showed it for English). If not, the position variant falls back to re-running OCR on two minimal image augmentations of the same field — still same-engine, minimally different.

### 5.3 The cleanest cross-script manipulation (design decision — controls the script/domain confound)
**The confound, stated honestly:** comparing English invoices (Latin) to Bengali prescriptions (Bengali-Assamese) confounds **script** with **domain, layout family, and capture conditions**. A naive cross-corpus comparison cannot attribute a gap to script alone.

**Primary manipulation — within-document, within-field-type:**
1. **Bilingual Bangla-English documents** (e.g., prescriptions, forms, NID cards — verified to exist publicly, ~90% bilingual in one cited corpus). Script is varied *inside the same document*, holding layout, image quality, and capture device constant.
2. **Cleanest stratum — numeral script.** Numeric and date fields appear in both **Western numerals (0123)** and **Bengali numerals (০১২৩)** with **identical semantics and field type**, differing essentially in *glyph/script*. A date `১৫/০৩/২০২৬` vs `15/03/2026` is the same content in two scripts. This is a near-perfect within-field-type script contrast.
   - **But numerals are the cleanest identification *and* the weakest manipulation** — only ~10 glyph classes, the mildest form of script change. A reviewer can fairly say "a clean effect on trivial numerals may not generalise." So the numeral stratum is **not claimed as standalone proof**; it is the *identification anchor*. The evidentiary standard for H1b is **convergence across three strata pointing the same way**: (i) numeral stratum — clean, content-controlled; (ii) free-text/name fields — a *stronger, fuller* script change but content-confounded and noisier; (iii) cross-corpus ecological — realistic. If all three show the same signal-type divergence, the effect is neither a numeral artifact nor a confound artifact. Any single stratum alone is insufficient.

**Robustness manipulation — cross-corpus** (English invoice corpus → Bengali document corpus), **stratified by field type** so script effects are read within comparable field categories, not across them. Cross-corpus is the *external-validity* check; within-document is the *clean-identification* test.

**Residual confound, acknowledged:** within-document still cannot fully equate content across scripts for free-text fields. Mitigations: (a) lead with the numeral-script stratum (content held constant); (b) the matched-mechanism control operates *within a field*, largely insulating it from field-type differences; (c) report the cross-corpus robustness result alongside. We will not claim perfect script isolation; we claim a converging design.

### 5.4 Calibration-transfer protocol
1. Fit calibration map **M** (temperature scaling primary; isotonic *and* Lasso-logistic — ExtractConf's M8 — as robustness checks) on the **source**; **freeze M**.
2. Evaluate each signal on each target under frozen **M** → the *transfer* setting.
3. Fit an **oracle target map M\*** on the target → the *recalibration ceiling* (this is what ExtractConf reports; we measure the *gap to it*).
4. **Transfer gap** Δ = metric(target, M) − metric(source, M). The gap between metric(target, M) and metric(target, M\*) = the **cost of non-transfer**.

### 5.5 Parser-diversity robustness axis (separate from §5.2)
Run the whole design under **two OCR engines** (MarkFeed: Tesseract-only vs hybrid PaddleOCR+Tesseract) as an **external-robustness axis**: (a) does the H1b divergence survive a different OCR engine? (b) complementary stress test — task-dependent signals should swing *more* across engines than task-independent logprob/entropy. **Kept strictly separate from the matched-mechanism control.**

### 5.6 Metrics
- **Discrimination:** **ROC AUC** of each confidence signal (can it separate correct from incorrect extractions?). *Added for direct head-to-head comparability with ExtractConf, whose headline is 0.928 AUC on DocILE.*
- **Calibration:** **adaptive ECE** (primary; vanilla ECE is unreliable) and **Brier** (proper scoring rule).
- **Selective prediction:** risk–coverage curves, **AURC** (primary routing metric, lower better — ExtractConf reports 0.042), accuracy@fixed-coverage, coverage@fixed-risk.
- **Headline DV:** **transfer gap Δ** on AUC, ECE, and AURC, per signal type, per shift — and the **gap_diff interaction** (cross-script minus same-script).

---

## 6. Datasets and Splits

| Role | Content | Source | Status |
|---|---|---|---|
| **Same-script source** | English invoices | DocILE (55-field, 26% natural failure) | public; **same set ExtractConf used** → direct comparability |
| **Same-script target (FOIL)** | English receipts | CORD | public; ExtractConf's transfer target |
| **Cross-script corpus (primary)** | Bilingual Bangla-English documents (prescriptions/forms) | MarkFeed corpus + public bilingual sets | MarkFeed in hand; **public specs to confirm (Phase 2)** |
| **Cross-script clean stratum** | Numeric/date fields in Bengali vs Western numerals | drawn from the above | within-field-type script contrast |
| **(Optional) 2nd script** | one non-Latin script (e.g., Devanagari/Hindi or Arabic-script Urdu) | `[IndicDLP — claimed arXiv 2512.20236, UNVERIFIED]` | only if pursuing H1d (scale-up) |

**Ground truth.** Field-level correctness labels — the asset the benchmark rests on, already being produced via MarkFeed for scanned Bangla. English correctness labels follow ExtractConf's DocILE/CORD protocol.

**Honesty flags (not assumed):** IndicDLP (2512.20236) and the specific Mendeley Bangla prescription set cited by an upstream report are **not yet verified**; confirm exact specs in Phase 2 before relying on them. MarkFeed + the verified bilingual prescription literature are sufficient to start.

---

## 7. Models

- **Extraction stage:** **≥2 frozen LLMs of different families.** Shortlist seeded from MKA, which validated each on **Bengali** MCQA: **Qwen2.5-7B** (or Qwen3-8B, used by Jang), **Gemma 2 9B** (different family), with **Aya Expanse 8B** (multilingual-specialised) as an alternative. **Frontier anchor for scale-up:** **GPT-4o** — the exact backbone ExtractConf used, giving a direct comparison point on the English foil.
- **OCR stage:** Tesseract-only and hybrid PaddleOCR+Tesseract (MarkFeed) — feed the parser-diversity axis (§5.5), **not** the matched control.
- **VERIFY in Phase 2 (do not assume):** current 2026 availability and that **logprobs/sampling** are accessible per model (needed for §3.2 signals). Open models expose logprobs locally; GPT-4o exposes top-5 logprobs via API (ExtractConf used exactly this). A model that cannot expose token-level uncertainty cannot host the task-independent signals and must be swapped.

---

## 8. Baselines & Foils

1. **ExtractConf (primary foil) — two roles.** (a) **Reproduce** its DocILE→CORD English transfer as our same-script foil (target sanity numbers: full engine 0.928 AUC; logprob-mean 0.705; OCR-only 0.896 > logprobs-only 0.880; spatial-only 0.814; self-consistency-5× 0.744; AURC 0.042; Lasso ECE −89%). (b) Its **40-feature CatBoost fusion** is a *comparison point*, not imported — we ask which of its signal *types* survives script change, which it never tested.
2. **Jang et al. (conceptual foil, not a baseline).** Cited to pre-empt "this is just task-dependent calibration in documents": they are text-only, fine-tuned, same-script. Our axes (document/frozen/cross-script) are the contribution.
3. **Raw uncalibrated LLM probability** (floor).
4. **In-domain temperature scaling on the target** (oracle recalibration ceiling, M\*).
5. **"Trust the OCR confidence"** (industry default for document pipelines).
6. **Each individual signal alone** + **semantic-entropy / self-consistency** — folded in as *instances of the taxonomy*, not external competitors.

---

## 9. Predictions Table (commit BEFORE running anything)

Filled under H1. AUC: higher = better. ECE/AURC: lower = better. `↑` degrades, `≈` stable; more arrows = larger effect. *Predictions are stated at the signal-**type** level but **evaluated per individual signal** (§11 primary analysis); the fused-per-group version is a secondary check. A type-level prediction "passes" only if the member signals move as predicted, not merely their average.*

**Transfer gap on calibration (ECE) after freezing the source-fit map M:**

| Signal type | ID (source) | Same-script layout (FOIL) | **Cross-script (NOVEL)** |
|---|---|---|---|
| **Task-dependent** (OCR/spatial/position) | low (fit) | ≈ small gap *(transfers — agrees with ExtractConf)* | **↑↑↑ large gap (collapses)** |
| **Task-independent** (value-distribution) | low (fit) | ≈ small gap | ≈ small gap *(survives)* |

**Discrimination (ROC AUC) under shift:** task-dependent AUC drops sharply cross-script (OCR/glyph confidence is script-bound); task-independent AUC roughly preserved. Both roughly preserved under the same-script foil.

**Matched-mechanism pair:**

| Variant | Same-script foil | Cross-script |
|---|---|---|
| Position-agreement (task-dependent) | small gap | **large gap (collapses)** |
| Value-agreement (task-independent) | small gap | small gap (survives) |

**Key quantitative prediction (RQ3 — the crux):** `gap_diff(cross-script) ≫ gap_diff(same-script) ≈ 0`. The signal-type gap is a **script-change phenomenon**, not a generic-shift phenomenon. This is sharper and more falsifiable than "L2 ≥ L1."

> Registered before data. The post-hoc narrative is credible only because the predictions — including the foil prediction that *agrees* with ExtractConf — were committed first.

---

## 10. Success and Falsification Criteria

**Confirms (strong result):** the cross-script signal-type divergence (H1b) holds across both models and both OCR engines, the same-script foil shows no such divergence (RQ3), the matched pair separates (H1c), and task-independent signals give better cross-script selective prediction (RQ4) — reported with bootstrap CIs and effect sizes, not p-values alone.

**Lands anyway (safety net — maps to program branches):**
- **Task-independent also fails cross-script** → *trust signals are fundamentally non-transferable across scripts in document extraction; per-script recalibration is mandatory.* A clean negative the field needs + the benchmark proving it → NeurIPS D&B framing.
- **Task-dependent also survives cross-script** → *cheap surface signals survive script change* — surprising, and a practical win for low-resource deployment.
- **Same-script foil fails to reproduce ExtractConf** (task-dependent doesn't even transfer within-script) → **instrument/implementation problem, not a finding** — diagnose before proceeding (this is why H1a is a registered control).
- **Either substantive way:** taxonomy + benchmark + transfer-gap protocol stand; the *instrument* is the contribution.

---

## 11. Analysis Plan

- **Unit of analysis — per-signal (PRIMARY).** Each individual signal's transfer gap is estimated and reported **on its own**. This is the core contribution: *which specific signals transfer across script and which break.* Fusing first would hide the mechanistic answer and invite the reviewer question "which signal is driving this?" — so fusion is **not** the primary analysis.
- **Fused-per-group (SECONDARY / supplementary).** As a deployment-style comparison with ExtractConf, we *also* fit one calibration map over the task-independent group and one over the task-dependent group and compare their transfer. This is reported as a secondary/supplementary result for external comparability, **not** as the paper's core claim.
- **Primary test:** the **interaction** `gap_diff(cross-script) − gap_diff(same-script)` via paired bootstrap / permutation test — the operationalisation of RQ3 and the sharpest claim.
- **⚠️ Interaction-power caveat:** the primary test is a *difference-of-differences*, which needs materially more labeled data than a single main effect to reach stable CIs. The Phase-2 power check (§14) must power **the interaction**, not just per-condition gaps — this is the most likely place the study is underpowered.
- **Secondary:** per-condition transfer-gap differences between signal types; matched-mechanism pair as a paired contrast.
- **Uncertainty:** bootstrap CIs (≥1000 resamples) on AUC, ECE, Brier, AURC, and every gap.
- **Effect sizes** alongside any significance test.
- **Multiple comparisons:** correction across the {condition × signal × model × OCR-engine} grid (state method, e.g., Holm).
- **Stratified reporting:** the three strata (numeral / free-text / cross-corpus, §5.3) reported separately; the H1b claim rests on their **convergence**, not any one alone.
- **Pre-registration:** §1–§11 registered on OSF before code; deviations logged.

---

## 12. Scope — Explicitly OUT of Paper 1

- No RAG, no agents (L3 / Paper 2).
- **No invention of a new trust signal** — Paper 1 measures *transfer of existing signal families* across script.
- **One script pair (Latin↔Bengali) is the core; a second script (H1d) is optional and deferred to scale-up** unless it comes nearly free. Adding scripts early is the single most likely scope-creep death.
- OCR→LLM is the **primary** pipeline; end-to-end VLM is an extension only (it changes which signals exist).
- Cross-*lingual same-script* transfer (e.g., English→French) is **not** the contribution — that is the Shared-Doubt/MKA neighborhood. Our wedge is **script change**.

---

## 13. Paper-1-Specific Risks & Mitigations

| Risk | Mitigation |
|---|---|
| **Script ≠ domain confound** (the central design risk) | Within-document bilingual design + **numeral-script stratum** (content held constant) as the clean test; cross-corpus only as field-type-stratified robustness (§5.3); explicitly *not* claiming perfect isolation |
| Can't reproduce ExtractConf on the same-script foil | H1a is a registered control; if it fails, treat as implementation bug and diagnose before any cross-script claim |
| LLM may not self-report attended region in Bengali | MVE tests this; fallback = two minimal image augmentations through the same OCR for the position variant (§5.2) |
| Limited Bangla ground-truth volume → underpowered | Power sanity check per condition (§14); concentrate labels on the numeral-script stratum first |
| Reviewers dispute a signal's task-(in)dependence | Operational criterion (§4) + matched-mechanism control (§5.2) |
| Calibration-map choice confounds results | Report temperature scaling + isotonic + Lasso (ExtractConf's M8) |
| Model lacks logprob/sampling access | Verify per model in Phase 2; swap if it cannot host task-independent signals |
| Unverified public datasets (IndicDLP, Mendeley set) | Confirm specs in Phase 2; MarkFeed + verified bilingual literature are sufficient to start |
| **Primary test is an interaction → underpowered** (difference-of-differences needs more data than a main effect) | Power the interaction explicitly in the Phase-2 gate (§14); descope to the strongest single contrast + report interaction as exploratory if the numeral stratum is too sparse |
| "Clean result is only on trivial numerals" | Numeral stratum is the identification anchor, not standalone proof; H1b rests on **convergence** across numeral + free-text + cross-corpus strata (§5.3, §11) |
| Ecological result mistaken for mechanism proof (or vice versa) | Two tests reported separately (§5.1); explicit rule that neither is inferred from the other |

---

## 14. Execution Gates (before any extraction/inference code)

1. **§1–§11 internally airtight**, then **register on OSF** (step 1.7).
2. **Positioning table** finalized (done — `phase0_novelty_findings.md` v2).
3. **MVE spec:** 1 open model · the **numeral-script stratum** (Western↔Bengali numerals, within bilingual documents) for the cross-script test · the English DocILE→CORD foil · 2 task-dependent + 2 task-independent signals **including the matched pair** · metrics = AUC + adaptive ECE + AURC + transfer gap + the gap_diff interaction.
4. **Power sanity check — power the *interaction*.** Estimate labeled fields/condition needed for stable AUC/ECE/AURC **and** for a detectable `gap_diff(cross-script) − gap_diff(same-script)` difference-of-differences (§11) — not just per-condition gaps. Confirm each condition (and the numeral stratum specifically, which is sparse) clears the interaction bar; if it cannot, descope to the strongest single contrast and report the interaction as exploratory.
5. **Synthetic dry-run:** hand-build ~50 fake fields with known confidence properties; run the *entire* metric-and-plot pipeline on them and validate before any real model output exists.
6. **Only then** write extraction/inference code; if the divergence appears in the MVE, scale to ≥2 models, the full bilingual corpus + cross-corpus robustness, GPT-4o frontier anchor, full signal set; if not, diagnose (foil-reproduction? signal? metric?) before scaling.

---

## 15. Deliverables

This design document (registered) · positioning table · MVE results · scaled benchmark + released dataset (Bangla cross-script + English foil) · paper draft.

**Venue decision rule (decide after MVE, not now):** clean cross-script finding across ≥2 models → ACL/EMNLP main; benchmark/taxonomy is the stronger half → NeurIPS D&B; fastest document-community acceptance → ICDAR.
