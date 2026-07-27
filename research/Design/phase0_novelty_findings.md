# Phase 0 — Novelty & Positioning Findings (v2 · VERIFIED)

**Program:** *The Transferability of Trust Signals* · Paper 1.
**Status:** **Phase 0 CLOSED.** The four closest neighbors are now confirmed via primary sources (two by full PDF, two by arXiv/OpenReview). Re-scope locked. Data-substrate feasibility checked. Ready for Phase 1.

**Bottom line:** The program survives, but with eyes open. Two of the closest neighbors are **real and serious** (they were briefly mis-flagged as possibly fabricated during review and then confirmed real from the actual PDFs — provenance note in §A). "Multi-signal confidence for LLM document extraction with within-language cross-domain transfer" is **taken** (ExtractConf). "Confidence is task-dependent; disentangle reasoning vs evidence-localization" is **taken** in text (Jang et al.). What remains **unclaimed and defensible** is the intersection: **cross-lingual / cross-SCRIPT transfer of a *frozen* calibration map in an OCR→LLM document pipeline, with task-dependence isolated causally by a matched-mechanism control.** No verified neighbor occupies that cell.

---

## A. Verification log (what changed since v1, and why to trust v2)

v1 was written *before* primary-source verification and leaned on broad-survey anchors (an "IJDAR conformal-KIE" paper, `2510.05126`, etc.) that were **not individually re-verified**. v2 supersedes it. The novelty argument now rests only on papers checked against their actual text or arXiv/OpenReview records:

| Paper | How verified | Verdict |
|---|---|---|
| **ExtractConf** — *Beyond Logprobs: A Multi-Signal Confidence Engine for LLM-Based Document Field Extraction* (arXiv 2606.24420v1, 23 Jun 2026; N. Kumar, Perfios; **Oral, RobustifAI Workshop @ IJCAI-ECAI 2026**) | **Full PDF read** | **REAL.** Every number matched. Did not surface in web search because it is a brand-new, single-author June-2026 preprint. |
| **Jang et al.** — *Confidence is Not Universal: Task-Dependent Calibration and Emergent Behavior in LLMs* (**ICML 2026**, PMLR 306; Jang, Choi, Y. Kim, S. Lee, Juho Lee, Hyungi Lee; KAIST + Kookmin) | **Full PDF read** | **REAL.** NotebookLM Doc 1 cited the authors correctly ("Jang et al."); Doc 2's "Kim and Lee" was a sloppy summary, not evidence of fabrication. |
| **Shared Doubt** — *Zero-shot Cross-Lingual Confidence Estimation for LMs* (arXiv 2605.31220, May 2026; Athina Kyriakou + 2) | arXiv abstract/HTML | **REAL.** |
| **MKA** — *Leveraging Cross-Lingual Consensus for Model Abstention* (arXiv 2503.23687; S. Duwal; **ICLR 2025 BuildingTrust Workshop**) | arXiv + OpenReview | **REAL.** |

**Process lesson (kept on the record):** "absent from web search" is weak evidence of non-existence for new/obscure preprints. Verifying AI-generated novelty reports was correct; over-asserting fabrication from a search miss was not. Primary sources settled it.

---

## B. The four verified closest neighbors — exact overlap & our wedge

### B1. ExtractConf (2606.24420) — *closest on the document pipeline. The serious one.*
**What it is:** OCR→LLM field extraction confidence engine. Two asymmetric calls — **Hunter** (field-guided, schema-slot completion → hallucinates absent fields) and **Mapper** (document-guided, holistic scan → misses non-salient fields); their disagreement is informative. **40 features / 5 groups** fused by a **CatBoost** classifier: G1 LLM-internal uncertainty (logprob mean/min/P10/std, entropy mean/max/P90) [task-independent]; G2 OCR & value confidence [task-dependent]; G3 cross-call agreement; G4 spatial (centroid distance, bbox OCR conf, normalised Laplacian sharpness) [task-dependent]; G5 field-type. GPT-4o backbone (single), AWS Textract OCR. **DocILE** 0.928 AUC (logprob-mean 0.705, verbalized 0.692, self-consistency-5× 0.744; OCR-only 0.896 > logprobs-only 0.880; spatial-only 0.814). Zero-shot **DocILE→CORD** 0.858 AUC; **Lasso recalibration on target** ECE −89%, Brier −43%.
**Overlap with us:** same pipeline class; same task-dependent + task-independent signal menu; same metrics (ECE/Brier/AURC); already does cross-domain zero-shot transfer; identical "silently wrong > visibly absent" framing.
**Our wedge (4 distinct axes):**
1. **English-only** — verbatim limitation: *"Evaluation covers English-language business documents."* No cross-lingual, **no cross-script**.
2. **Fuses, does not decompose transfer by signal type** — it shows in-domain feature importance, not *which signal type survives a shift*.
3. **Does NOT transfer a frozen map** — it *recalibrates* on the target (Lasso, ~165 target samples). Our claim is frozen-map transfer *without* target recalibration.
4. **Hunter–Mapper ≠ matched-mechanism control** (see §F).
**⚠️ It also partially contradicts our hypothesis** (see §E): it found OCR/spatial signals *do* transfer across English layouts.

### B2. Jang et al. — *Confidence is Not Universal* (ICML 2026) — *closest on the taxonomy. Conceptually overlapping.*
**What it is:** Verbalized-confidence calibration does **not** generalize across task families. Two incompatible families — **Cluster 1 reasoning** (GSM8K/MATH/MMLU/ARC; confidence = reasoning stability) vs **Cluster 2 retrieval/copy** (RULER NIAH/CWE; confidence = evidence localization). Within-family transfer works; cross-family fails. Remedy: disentangle **reasoning_confidence** vs **evidence_confidence**, which restores generalization — via **CSFT (LoRA / full fine-tuning)**. Models: LLaMA-3.2-3B, Qwen2.5-1.5B, Qwen3-8B. Emergent effects: confidence-dependent CoT length, self-verification, number-token smoothing.
**Overlap with us:** the reasoning-vs-evidence-localization split *mirrors* our task-independent vs task-dependent contrast; both argue confidence is not a universal scalar.
**Our wedge (4 distinct axes):**
1. **Text-only** — no documents, no OCR, no vision, no spatial. Their "evidence localization" = finding a span in long *text* (NIAH); ours = reading a degraded *image* region. Different construct.
2. **Fine-tuning, not frozen** — CSFT changes weights (LoRA/full FT). We keep the LLM **frozen** (API-only deployment).
3. **No cross-lingual / cross-script.** Evaluated in English.
4. **No frozen post-hoc calibration-map transfer.** Their transfer is across task-families via tuned models; ours is across layout/language via a frozen map.
**Use it as:** prior conceptual grounding to cite and extend — *not* a killer. NotebookLM overstated "documents = trivial application"; that's a reviewer's rhetorical move, not a fact (the modality + frozen + cross-script gaps are substantive).

### B3. Shared Doubt (2605.31220) — *closest on cross-lingual confidence transfer.*
**What it is:** A **white-box linear probe** on intermediate hidden layers predicts answer correctness; trained monolingually, it generalizes **zero-shot across typologically diverse languages**. Confidence features concentrate in middle layers ("shared confidence subspace"). Text QA.
**Overlap with us:** directly supports "task-independent signals transfer across languages."
**Our wedge:** (1) **white-box** (needs internal activations) vs our **black-box, output-only** signals — practical for API/proprietary models; (2) **text QA**, not document KIE / OCR; (3) **single internal signal**, no task-dep vs task-indep contrast; (4) a **probe**, not a transferred post-hoc calibration *map*; (5) no cross-**script** document setting.

### B4. MKA (2503.23687) — *closest on cross-lingual + Bengali.*
**What it is:** Inference-time **cross-lingual consensus** abstention — translate the question to auxiliary languages → prompt → translate back → semantic-similarity consensus → abstain. Multilingual MMLU (**MCQA**). Bengali among 6 targets (**+71.2%**). Frozen models (Aya Expanse 8B, Gemma 2 9B/2B/27B, Qwen 2.5 7B; NLLB-200 for translation).
**Overlap with us:** consensus-based trust signal, evaluated on Bengali, on frozen models.
**Our wedge:** (1) **text MCQA**, not document extraction; (2) cross-lingual **prompting** (translate to many languages) vs our **monolingual double-reads under script shift**; (3) **no OCR/spatial/layout**; (4) **no frozen-map transfer** (per-instance consensus, not a fitted map carried to a shifted target); (5) no signal-type decomposition.
**Bonus:** validates exactly the open backbones we'd use (Gemma 2 9B, Qwen 2.5 7B, Aya Expanse 8B) **on Bengali** → seeds the Phase 2 model shortlist.

---

## C. Positioning table (re-anchored on verified neighbors)

Columns: `acc` extraction accuracy · `cal` calibration/UQ · `shift` distribution shift · `x-ling` cross-lingual · `doc/OCR` document+OCR modality · `decomp` task-dependent vs task-independent *evidence* decomposition · `frozen` frozen LLM (no FT) · `map-xfer` transfers a **frozen** calibration map source→target (no target recalibration).

| Verified neighbor | acc | cal | shift | x-ling | doc/OCR | decomp | frozen | map-xfer |
|---|---|---|---|---|---|---|---|---|
| **ExtractConf** (2606.24420) | ✅ | ✅ | ✅ layout (same script) | ❌ | ✅ | ❌ (fuses) | ✅ | ❌ (Lasso on target) |
| **Jang et al.** (ICML 2026) | ✅ | ✅ | ✅ task-family | ❌ | ❌ (text) | ✅ | ❌ (CSFT) | ❌ (fine-tunes) |
| **Shared Doubt** (2605.31220) | ✅ | ✅ | ✅ language | ✅ | ❌ (text) | ❌ | ✅* | ❌ (white-box probe) |
| **MKA** (2503.23687) | ✅ | ✅ | ❌† | ✅ | ❌ (text) | ❌ | ✅ | ❌ (per-instance) |
| **Paper 1 (this work)** | (uses) | ✅ | ✅ layout **+ language + script** | ✅ | ✅ | ✅ | ✅ | ✅ |

\* Model frozen, but a probe is trained on internal activations → white-box, not output-only.
† Tests many languages, but each is a fresh consensus decision — not a fitted map carried under shift.

**The empty cell:** No verified neighbor is ✅ across **{doc/OCR + x-ling + decomp + frozen + map-xfer}** at once. ExtractConf has doc+frozen but no x-ling, no decomposition, recalibrates. Jang has decomposition but text + fine-tunes. Shared Doubt has x-ling but text + white-box. MKA has x-ling but text + no map transfer. **And none tests cross-SCRIPT (Latin→Bengali) document calibration transfer at all** — the sharpest part of the wedge.

*(Broader survey context exists beyond these four; treat any un-verified ID as indicative only and re-check before citing.)*

---

## D. Dead vs. alive (post-verification)

**Dead (claim it and a reviewer cites the paper):**
- "A multi-signal confidence engine for LLM document extraction, with within-language cross-domain transfer" → **ExtractConf**.
- "Confidence is task-dependent; disentangle reasoning vs evidence-localization to restore transfer" (in **text**) → **Jang et al.**

**Alive (defensible after the above):**
1. **Cross-lingual / cross-SCRIPT transfer** in an OCR→LLM document pipeline. Untouched by all four. ExtractConf is explicitly English-only → this is now **essential to novelty, not optional.**
2. **Causal decomposition of transfer *by signal type, under script change.*** ExtractConf fuses (no decomposition); Jang decomposes but in text by task-family. The script-change document regime is open.
3. **Frozen** (vs Jang's fine-tuning) **+ matched-mechanism control** reframed as causal isolation (distinct from Hunter–Mapper, §F).

---

## E. The hypothesis under ExtractConf's contrary evidence (sharpened)

ExtractConf is not just a novelty neighbor — it is **evidence against our hypothesis**, within English. Verbatim: *"OCR confidence, spatial centroid divergence, and logprob entropy bear a document-agnostic monotone relationship to extraction correctness."* I.e., **task-dependent signals (OCR/spatial) DID transfer** across English layouts.

**Resolution (this is the sharpening, not a patch):** their shift was **layout, same script**. OCR confidence and coordinate grids are **script-bound** — Latin→Bengali changes the OCR engine's reliability profile and the geometry of bounding boxes fundamentally, while the model's internal uncertainty is not script-bound. **ExtractConf never tested script change.** So:

> **Sharpened hypothesis:** Multi-signal confidence (incl. OCR/spatial) transfers across same-script layouts (ExtractConf). We ask whether it survives **script change**, and predict the **task-dependent** half collapses (OCR confidence + coordinate grids are script-bound) while the **task-independent** half (model-internal uncertainty / value-distribution) survives — a regime ExtractConf never probed.

This makes ExtractConf a **baseline / foil**, not a killer. **Safety net intact:** if everything transfers cross-script too, the hypothesis is falsified but the result is still publishable ("multi-signal confidence transfers even across scripts — good news for low-resource deployment").

---

## F. Methodology correction: parser-swap ≠ matched-mechanism control

A tempting suggestion (from the RAG-Anything analysis) was: *Parser A vs Parser B on the same document = clean mechanism isolation.* **This is wrong and would let a reviewer break the causal claim.** Swapping parsers changes OCR engine + tokenization + bounding-box coordinates + layout segmentation + OCR-confidence *simultaneously* — many confounds at once, the **opposite** of a controlled comparison.

- **Matched-mechanism control (correct):** take **one** mechanism — two-reads agreement — on **identical instances**, and split it into a **position/coordinate variant** (task-dependent: do the boxes overlap?) vs a **value/semantic variant** (task-independent: do the strings match?), holding model, prompt, data, and instance constant. Only task-dependence varies → causal isolation.
- **Parser diversity (correct placement):** a **separate external-robustness axis** ("does the finding survive a different OCR engine?") **and** a complementary stress test (task-dependent signals should swing hard under parser swap; task-independent logprob/entropy should stay stable). **Keep it out of the matched-mechanism control.**

---

## G. RAG-Anything: substrate, not competitor

Its question is "how do we *retrieve* multimodal content"; ours is "*which trust signal survives* when the document distribution changes." No novelty overlap. **Borrow engineering only:** the `content_list` JSON schema as an intermediate representation (lets MarkFeed output drop in cleanly) and the parser-orchestration pattern. **Do not import** its knowledge graph / hybrid retrieval / RAG / QA — irrelevant to Paper 1 and focus-destroying. Re-check only if RAG-Anything later adds trust/calibration-under-shift sections.

---

## H. Data-substrate feasibility (cross-lingual axis): GREEN

- **Bangla document data with bounding boxes / bilingual Bangla-English prescriptions is real and public** (e.g., a ScienceDirect prescription set: 400 prescriptions, 75% handwritten, ~90% bilingual Bangla-English; plus CMATERdb, BanglaWriting, etc.). The classic Bangla-OCR pain (handwritten Bangla failing on Tesseract/EasyOCR) is itself documented — useful as natural OCR-noise.
- **MarkFeed** (own Bangla/English OCR + Tesseract-vs-hybrid benchmark) supplies a controlled, instrumented two-reads engine.
- **English control:** DocILE / CORD — the *same* benchmarks ExtractConf used, so we position head-to-head.
- **To confirm exact specs in Phase 2** (not asserting verified yet): IndicDLP (claimed arXiv 2512.20236) and the specific Mendeley prescription set NotebookLM cited.

---

## I. Sharpened one-sentence novelty claim (re-scoped — for the intro)

> We present the first study of whether a **frozen** LLM's trust signal — captured as a **post-hoc calibration map** in an **OCR→extraction** pipeline — transfers across **script change (Latin→Bengali)** without recalibration, and we **causally isolate**, via a **matched-mechanism control on identical document instances**, whether **task-dependent** evidence (OCR confidence, bounding-box coordinates, position) fails to transfer while **task-independent** evidence (the model's own uncertainty / value-distribution) survives. ExtractConf showed multi-signal confidence transfers across English **layouts** (same script); we test the regime it never did — **script change** — and predict the task-dependent half collapses because OCR confidence and coordinate grids are script-bound while model-internal uncertainty is not.

---

## J. Residual novelty risks (sharper now) + defense

1. **"Conceptually = Jang et al."** Defense: text→reasoning-vs-evidence-copy is not document→OCR/spatial-vs-internal; they **fine-tune**, we're **frozen**; they have **no cross-lingual/script** and **no frozen-map transfer**. The contribution is the *cross-script document regime*, not the abstract dichotomy.
2. **"ExtractConf already shows internal beats surface and transfers."** Defense: within **same script**, and it **recalibrates** on target; we test **script change** and **frozen** map, and we **decompose transfer by signal type** (it only fuses + reports in-domain importance). See §E.
3. **"Your value-vs-coordinate split = Hunter–Mapper / SIEVES correctness-vs-localization."** Defense: those **fuse** or **train a selector** to *boost* confidence; we hold the model **frozen** and use the split as a **controlled variable** to *identify the cause* of map degradation under shift. Different purpose (§F).
4. **"Cross-lingual confidence transfer is done (Shared Doubt / MKA)."** Defense: both **text**, no documents/OCR; Shared Doubt is **white-box**, MKA is **translation-prompting + per-instance consensus** — neither transfers a **frozen post-hoc map** under **layout+script** shift, neither decomposes by signal type.

---

## K. What Phase 1 inherits

- **Two explicit foils/baselines** to design experiments against: **ExtractConf** (same pipeline, English-only, recalibrates) and **Jang et al.** (text, fine-tuned, task-family). Reproduce ExtractConf's English DocILE→CORD as the same-script reference point; our novelty lives in the script-change extension.
- **Core axis = cross-lingual/cross-script**, promoted from "a condition" to "the contribution."
- **§7 reframe (design doc):** matched-mechanism control as causal isolation, explicitly distinguished from Hunter–Mapper; parser diversity moved to a separate robustness axis.
- **Brackets to fill:** document types A/B; L2 language; **open-model shortlist seeded from MKA** (Gemma 2 9B, Qwen 2.5 7B, Aya Expanse 8B — all shown to run on Bengali).
- **Metrics aligned with ExtractConf** (adaptive ECE, Brier, AURC, risk–coverage) so numbers are directly comparable.
