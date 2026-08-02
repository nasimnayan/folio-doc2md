> ⚠️ **STALE COPY — NOT THE REGISTERED VERSION.** This is the pre-submission draft. The
> pre-registration **has been submitted to OSF and timestamped**; the corrected registered
> version (author list and dates filled in) is held **outside this repository**. The empty
> `[fill]` brackets below are an artefact of this copy — they do **not** mean the study is
> unregistered. Use this file as reference text only; the OSF record is authoritative.
> Post-freeze departures are logged in `../Docs/paper1_deviation_log.md`.

# Pre-Registration — Does Confidence Survive a Change of Script?
### A Diagnostic Benchmark for Trust-Signal Transfer in Frozen-LLM Document Extraction

**Authors:** `[author list — fill before submission]`
**Date drafted:** `[fill]` · **OSF registration date:** `[fill on submission]`
**Associated design document:** `paper1_design_document.md` v0.3 (full reasoning; this pre-registration is its committed subset).
**Registration type:** Prospective pre-registration of a computational study on partly-existing data (see §3.2 disclosure). Predictions in §6 are committed before any calibration-transfer analysis is run.

> **How to use this file:** this is the standalone, registry-ready document. It is written so a reader who has *not* seen the design doc can evaluate the study. Paste into an OSF registration (e.g., the OSF "Preregistration" template, mapping the sections below) and timestamp. **Registration is the freeze**; after it, changes are reported as logged deviations (§8).

---

## 1. Study Information

### 1.1 Research questions
- **RQ1 (control).** Under same-script layout/domain shift, do both trust-signal types transfer (reproducing prior within-script results)?
- **RQ2 (core mechanism).** When source and target differ in **script**, holding content constant, do *task-independent* trust signals keep their frozen-map calibration while *task-dependent* signals collapse?
- **RQ3 (specificity).** Is any signal-type gap specific to *script change* rather than to *any* distribution shift?
- **RQ4 (ecological/deployment).** In a realistic English-corpus→Bangla-corpus setting with a frozen source-fit map, which signal type yields better selective prediction (accuracy at a fixed human-deferral budget)?
- **RQ5 (asymmetry, secondary).** Is transfer symmetric (Latin→Bengali vs Bengali→Latin)?

### 1.2 Hypotheses
Signals are classified by the evidence their computation consumes: **task-dependent** = references pixel/image, OCR-internal scores, glyph-recognition, or layout/position; **task-independent** = references only the frozen LLM's distribution over / samples of the extracted *value*.

| ID | Hypothesis | Prediction |
|---|---|---|
| **H1 (primary)** | In an OCR→LLM extraction pipeline on a **frozen** LLM, a calibration map (signal → P(correct)) fit on a source script and **frozen** retains calibration and selective-prediction quality on a **different-script** target for **task-independent** signals, but degrades for **task-dependent** signals. | task-independent: small transfer gap; task-dependent: large transfer gap |
| **H1a (control)** | Under **same-script** layout/domain shift, **both** signal types transfer. | both gaps small |
| **H1b (the result)** | The signal-type transfer gap appears **specifically under script change**, not under same-script layout shift. | `gap_diff(cross-script) ≫ gap_diff(same-script) ≈ 0`, where `gap_diff = Δ(task-dependent) − Δ(task-independent)` |
| **H1c (causal isolation)** | Holding the mechanism fixed (agreement across two minimally-different reads) and varying only inspected evidence — value string vs. position — the value variant survives script change and the position variant does not. | position-agreement gap ≫ value-agreement gap, cross-script only |
| **H1d (generality, optional)** | The divergence is a property of *script change*, not of Bengali specifically. | reproduces for ≥1 additional non-Latin script *(deferred; see §9)* |

**Two separately-tracked failure modes (do not conflate):** (i) **discrimination collapse** — the signal stops separating correct from incorrect extractions (ROC AUC drops); (ii) **calibration-only failure** — ranking preserved (AUC stable) but the frozen probability mapping is mis-scaled (ECE rises), recoverable by target recalibration. Task-dependent signals are predicted to show **both** cross-script; task-independent signals **neither**.

**Directional commitment.** All predictions above are directional and committed before analysis. The study is designed to be **publishable whether H1 is confirmed or falsified** (§7): the contribution is the measurement instrument and what it reveals.

### 1.3 Background & positioning (brief)
Two verified prior works bound the novelty. **ExtractConf** (Kumar, arXiv 2606.24420) built a multi-signal confidence engine for OCR→LLM document extraction and showed within-language cross-domain transfer (English invoices→receipts), but is **English-only**, **fuses** signals rather than decomposing transfer by type, and **recalibrates** on the target. **Jang et al.** (*Confidence is Not Universal*, ICML 2026) established a task-dependent confidence dichotomy but **in text, via fine-tuning**. This study's unclaimed intersection: **cross-script transfer of a *frozen* calibration map, per-signal, with task-dependence causally isolated.** (Full positioning: `phase0_novelty_findings.md` v2.)

---

## 2. Design Plan

### 2.1 Study type
Computational benchmark study on document images; observational (no intervention on human participants). The manipulated factors are properties of the data/pipeline, not of human subjects.

### 2.2 Two-test structure
The design runs two complementary tests that answer different questions and are **reported separately**; neither is inferred from the other:
- **Mechanism test (clean causal identification — the core):** a **within-document** script contrast on bilingual documents, content held constant.
- **Ecological/deployment test (external validity — RQ4):** a **cross-corpus** English→Bangla transfer, field-type stratified, realistic but script-confounded-with-domain.

### 2.3 Factors and conditions
- **Factor 1 — Signal type:** {task-dependent, task-independent}, analysed **per individual signal** (primary).
- **Factor 2 — Shift condition:**
  - **ID** (source = target) — baseline.
  - **Same-script layout shift (FOIL / positive control)** — English invoices → English receipts (DocILE→CORD).
  - **Within-document cross-script (NOVEL, mechanism)** — Western↔Bengali glyphs within the same bilingual documents.
  - **Cross-corpus cross-script (ecological)** — English corpus → Bangla corpus, field-type stratified.
- **Factor 3 — OCR engine (robustness axis)** — two engines (Tesseract-only; hybrid PaddleOCR+Tesseract), kept separate from the matched-mechanism control.

### 2.4 Calibration-transfer protocol
1. Fit calibration map **M** on the **source** condition; **freeze M**.
2. Evaluate each signal on each **target** under frozen **M** (the transfer setting).
3. Fit an **oracle target map M\*** on the target (recalibration ceiling).
4. **Transfer gap** Δ = metric(target, M) − metric(source, M); the gap to M\* = the cost of non-transfer.

---

## 3. Sampling / Data Plan

### 3.1 Data sources
| Role | Content | Source | Status |
|---|---|---|---|
| Same-script source | English invoices | DocILE | public |
| Same-script target (foil) | English receipts | CORD | public |
| Cross-script corpus | Bilingual Bangla-English documents (prescriptions/forms) | MarkFeed corpus + public bilingual sets | MarkFeed in hand; public specs to confirm |
| Cross-script clean stratum | Numeric/date fields, Bengali vs Western numerals | drawn from the above | — |

Ground truth = **field-level correctness labels** (is each extracted field correct?).

### 3.2 Existing-data disclosure (integrity — read before registering)
This is **not** a fully prospective-from-zero study, and that is disclosed:
- **DocILE / CORD** are public benchmarks and may have been viewed previously at an aggregate level. **No calibration-transfer analysis (the analyses in §5) has been run on them for this study.**
- **MarkFeed** Bangla/English data is being produced by the research team; field-level correctness labels are in progress.
- **No frozen-map transfer measurement, per-signal transfer gap, or the H1b interaction has been computed** on any dataset at the time of registration.
The predictions in §6 are therefore committed before the outcome is known. Any data already inspected is disclosed here rather than concealed.

### 3.3 Sample size & stopping rule (registered as a rule, not yet a fixed N)
Exact per-condition sample sizes depend on a Phase-2 power analysis that has not yet been run; we register the **decision rule** instead:
- Power the **primary interaction** (`gap_diff(cross-script) − gap_diff(same-script)`, a difference-of-differences) to detect a pre-specified effect size at **power ≥ 0.80, α = 0.05 (two-sided)**, using paired-bootstrap simulation on synthetic data with known properties.
- If a condition — especially the sparse numeral stratum — cannot reach the interaction bar, **descope to the strongest single pre-specified contrast** and report the interaction as **exploratory** (this fallback is registered here, so it is not a post-hoc choice).
- Data collection/labeling stops when the powered N per condition is reached; no peeking at outcome metrics to decide when to stop.

### 3.4 Data exclusion rules (pre-specified)
- Fields with no ground-truth label are excluded.
- Documents where OCR returns total failure (no recoverable tokens) are excluded and counted.
- No exclusion based on the signal values or on whether a field was extracted correctly.

---

## 4. Variables

### 4.1 Manipulated / independent
Signal type; shift condition; script (Latin / Bengali); transfer direction; OCR engine (as listed in §2.3).

### 4.2 Measured signals (per-signal; the taxonomy)
- **Task-dependent:** aggregated OCR confidence over the field span; bounding-box/layout geometry; positional agreement across two reads; local image quality (normalised Laplacian sharpness); OCR detection/recognition score.
- **Task-independent:** sequence uncertainty (length-normalised log-prob, token entropy); value self-consistency across N samples; semantic-entropy-style clustering; verbalized confidence; value-string agreement across two reads.
- **Matched-mechanism pair:** positional-agreement (task-dependent) vs value-agreement (task-independent) across **two stochastic reads of the same frozen LLM over the same OCR output** (minimally different; **not** two different OCR engines).

### 4.3 Calibration maps
Temperature scaling (primary); isotonic regression and Lasso-logistic (robustness). Frozen source map **M** vs oracle target map **M\***.

### 4.4 Outcome metrics
- **Discrimination:** ROC AUC of each signal (comparability with prior work).
- **Calibration:** adaptive-binned ECE (primary; vanilla ECE not used alone) and Brier score.
- **Selective prediction:** risk–coverage curves, AURC (primary routing metric), accuracy@fixed-coverage, coverage@fixed-risk.
- **Primary dependent variable:** transfer gap Δ (on AUC, ECE, AURC) per signal, and the **`gap_diff` interaction** (cross-script minus same-script).

---

## 5. Analysis Plan

### 5.1 Primary analysis (per-signal)
Each individual signal's transfer gap is estimated and reported **on its own** — the core question is *which specific signals transfer across script and which break*. The **primary statistical test** is the interaction `gap_diff(cross-script) − gap_diff(same-script)` (difference-of-differences), tested via **paired bootstrap / permutation test**.

### 5.2 Matched-mechanism contrast
The positional-agreement vs value-agreement variants are tested as a **paired contrast** within the same fields, cross-script vs same-script.

### 5.3 Secondary analysis (fused-per-group)
As a deployment-style comparison with ExtractConf, one calibration map is fit over the task-independent group and one over the task-dependent group, and their transfer is compared. **Secondary/supplementary only — not the core claim.**

### 5.4 Uncertainty, effect sizes, corrections
Bootstrap CIs (≥1000 resamples) on AUC, ECE, Brier, AURC, and every gap; effect sizes reported alongside any significance test; multiple-comparison correction across the {condition × signal × model × OCR-engine} grid (Holm).

### 5.5 Stratified reporting & the convergence standard
The three cross-script strata — numeral (clean, content-controlled), free-text/name (fuller script change, noisier), and cross-corpus (ecological) — are reported **separately**. **H1b is considered supported only if the strata converge** (same signal-type divergence direction); no single stratum is treated as standalone proof.

### 5.6 Positive control / outcome-neutral gate
**H1a is a registered positive control.** If task-dependent signals fail to transfer even under the **same-script** foil (i.e., we cannot reproduce prior within-script transfer), the pipeline/implementation is presumed broken and **cross-script results are treated as uninterpretable** until the control passes. This gate is checked before any cross-script claim. Reproduction is defined at the **regime level** — both signal types transfer under same-script shift — not as matching ExtractConf's exact reported values, since our backbone models and OCR engines differ from theirs.

### 5.7 Analysis-code validation before real outputs
The entire metric-and-plot pipeline (AUC, ECE, Brier, AURC, reliability diagrams, risk–coverage, transfer gap, interaction) is validated on **~50 hand-built synthetic fields with known confidence properties** before any real model output is analysed.

---

## 6. Predictions (committed BEFORE analysis)

Predictions are stated at the signal-**type** level but **evaluated per individual signal** (§5.1). A type-level prediction passes only if its member signals move as predicted, not merely their average.

**Transfer gap on calibration (ECE), frozen source-fit map M:**

| Signal type | ID | Same-script layout (FOIL) | Within-doc cross-script (NOVEL) |
|---|---|---|---|
| Task-dependent (OCR/spatial/position) | low | ≈ small gap *(transfers)* | ↑↑↑ large gap *(collapses)* |
| Task-independent (value-distribution) | low | ≈ small gap | ≈ small gap *(survives)* |

**Discrimination (ROC AUC):** task-dependent AUC drops sharply cross-script; task-independent AUC roughly preserved; both roughly preserved under the same-script foil.

**Matched pair:** position-agreement collapses cross-script (large gap); value-agreement survives (small gap); both small under the same-script foil.

**Key quantitative prediction (H1b/RQ3):** `gap_diff(cross-script) ≫ gap_diff(same-script) ≈ 0`.

---

## 7. Confirmation & Falsification Outcomes (all publishable)

- **Confirms:** cross-script signal-type divergence holds across both models and both OCR engines; same-script foil shows no such divergence; matched pair separates; task-independent signals give better cross-script selective prediction — with bootstrap CIs and effect sizes.
- **Falsifies but still publishable:**
  - *Task-independent also fails cross-script* → trust signals are fundamentally non-transferable across scripts in document extraction; per-script recalibration is mandatory (a clean negative + the benchmark proving it).
  - *Task-dependent also survives cross-script* → cheap surface signals survive script change — surprising, practically valuable for low-resource deployment.
  - *Same-script foil fails* (H1a control fails) → implementation problem, **not** a scientific finding; diagnose before proceeding.
- **Either substantive way:** taxonomy + benchmark + transfer-gap protocol stand; the **instrument is the contribution**.

---

## 8. Deviations Policy
Any departure from this document (added/removed conditions, changed metrics, changed analysis, descoping under §3.3) will be **logged with date and rationale** and reported in the paper's deviations section. The frozen predictions (§6) are not edited post hoc; a failed prediction is reported as such.

---

## 9. Explicitly NOT Pre-Registered Here / Deferred to Phase 2 (registered as rules)
These depend on pre-analysis checks and are committed as **rules**, to be finalized before data analysis and disclosed:
- **Exact model versions.** ≥2 frozen open LLMs of different families (shortlist seed: Qwen2.5-7B / Qwen3-8B, Gemma 2 9B, Aya Expanse 8B — all previously shown to run on Bengali), plus GPT-4o as a frontier comparison anchor in scale-up (if GPT-4o is vendor-retired by scale-up time, the closest available frontier model exposing token-level logprobs is used instead and logged as a deviation). **Rule:** a model that cannot expose token-level logprobs/sampling cannot host the task-independent signals and is swapped. Final list fixed before analysis.
- **Exact per-condition N** — fixed by the §3.3 power rule before analysis.
- **Exact public Bangla dataset specs** (e.g., candidate IndicDLP, Mendeley prescription sets) — confirmed in Phase 2; MarkFeed + verified bilingual data are sufficient to begin.
- **A second non-Latin script (H1d)** — deferred to scale-up; excluded from the core Paper-1 claim to avoid scope creep.
- **End-to-end VLM extraction** — out of scope for Paper 1 (changes which signals exist).

---

*This pre-registration commits the hypotheses, design, primary/secondary analyses, predictions, exclusion and stopping rules, and outcome-neutral controls for Paper 1. Full reasoning and alternatives considered are in `paper1_design_document.md` v0.3.*
