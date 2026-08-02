# Paper 1 — Execution Roadmap (phase-wise checklist)

**Program:** *The Transferability of Trust Signals* · **Artifact:** Paper 1.
**How to use this:** each phase ends with a concrete deliverable. Say "execute Phase N" and that deliverable gets built. Gates are hard — don't skip ahead.

**CURRENT STATUS (updated 2026-08-02):** **Phase 0 CLOSED · Phase 1 CLOSED — the OSF pre-registration is SUBMITTED and TIMESTAMPED.** The design is frozen; Phase 2 is unlocked, and departures from the registered plan are now logged per prereg §8 in `../Docs/paper1_deviation_log.md`. *Note: the in-repo `paper1_osf_prereg.md` is a stale copy still showing unfilled author/date brackets — the corrected registered version is held outside the repo. Do not read those brackets as "not yet submitted".*

**Phase 2 substantially complete.** Done: the 1-day Bangla sanity check (BaFCo, 15 pages / 467 gold keys); frozen-model capability verification (Qwen2.5-7B-Instruct 4-bit passes logprob access, full-vocab entropy with usable dynamic range, and seeded-sampling reproducibility); `content_list` schema v0.2 + first producer + MarkFeed `research_dump` mode persisting per-word OCR tokens. Still open: the L2 decision, the alternate-engine parser-diversity axis, and a power check against real per-condition counts. **Phase 3 (analysis pipeline on synthetic data) has been complete since 2026-07-02** — built early and simply never checked off here. The live blocker is no longer a gate: it is the Phase-2 remainder plus the BaFCo gold-value finding logged as **DEV-01**.

---

## Phase 0 — Novelty & positioning lock  ✅ CLOSED
**Goal:** confirm the gap is real and sharpen the claim so it can't be called incremental.
- [x] Full literature review across the 5 threads (deep-research report + triangulation of 3 AI-generated novelty reports).
- [x] **Four closest neighbors verified by primary source** — ExtractConf (2606.24420, full PDF), Jang et al. *Confidence is Not Universal* (ICML 2026, full PDF), Shared Doubt (2605.31220), MKA (2503.23687). All **real** (two were briefly mis-flagged as possibly fabricated, then confirmed from the actual PDFs).
- [x] **Positioning table** re-anchored on the verified four — clean empty cell at {doc/OCR + cross-lingual + signal-type decomposition + frozen + frozen-map transfer}; **none tests cross-SCRIPT**.
- [x] **Re-scope locked.** Dead: "multi-signal confidence engine w/ within-language cross-domain transfer" (ExtractConf) & "task-dependent confidence, reasoning-vs-evidence disentangle in text" (Jang). Alive: **cross-lingual/cross-SCRIPT transfer + frozen calibration map + causal signal-type decomposition.**
- [x] **Hypothesis sharpened** to survive ExtractConf's contrary evidence (their shift = same-script layout; ours = **script change**, where OCR confidence + coordinate grids are script-bound).
- [x] **Methodology correction:** parser-swap ≠ matched-mechanism control; parser diversity → a *separate* robustness axis.
- [x] **RAG-Anything** triaged: engineering substrate, not a novelty competitor.
- [x] **Data feasibility GREEN:** public Bangla bilingual/bounding-box document data + MarkFeed; English control = DocILE/CORD.
**Done when:** ✅ all of the above.
**Output:** `phase0_novelty_findings.md` (v2, verified).

## Phase 1 — Design doc finalize + pre-registration  ✅ CLOSED (registered + timestamped)
**Goal:** freeze the *re-scoped* experiment on paper before any code.
**Done in dependency order (contribution framing → experiment structure → control + baselines → brackets → freeze).** Steps 1.1–1.6 were one clean pass over the design doc (now **v0.3**); 1.7 is the freeze.
- [x] **1.1 Propagated the re-scoped contribution** — cross-SCRIPT transfer of a *frozen* calibration map as the spine (design doc §0.1 framing anchor locks mechanism-claim framing).
- [x] **1.2 Restructured conditions** — same-script layout (DocILE→CORD) = foil reproducing **ExtractConf**; within-document cross-script (Latin↔Bengali) = novel core; split into **Mechanism test vs Ecological/deployment test** (§5.1).
- [x] **1.3 Reframed matched-mechanism control** as causal isolation (position vs value variant on identical instances, two minimally-different reads), distinct from Hunter–Mapper; **parser diversity moved to a separate robustness axis** (§5.2, §5.5).
- [x] **1.4 Inserted ExtractConf + Jang as explicit foils/baselines**; added discrimination **ROC AUC** + aligned ECE/Brier/AURC/risk–coverage for head-to-head comparability (§6/§8).
- [x] **1.5 Filled brackets** — English DocILE/CORD; bilingual Bangla + MarkFeed; **numeral-script clean stratum**; model shortlist seeded from MKA (Qwen2.5-7B · Gemma 2 9B · Aya Expanse 8B) + GPT-4o anchor; unverified datasets flagged (§6/§7).
- [x] **1.6 Finalized Predictions (§9) + Analysis Plan (§11)** — **per-signal = primary, fused-per-group = secondary**; primary test = the cross-script vs same-script **interaction**; convergence-across-strata standard; numeral cleanest-but-weakest caveat.
- [x] **1.7 OSF pre-registration SUBMITTED and TIMESTAMPED** — with honest existing-data disclosure + sample-size-as-a-rule (power the interaction). **This is the freeze; Phase 2 is unlocked.** The registered version lives outside the repo; the in-repo `paper1_osf_prereg.md` is a stale pre-submission copy (unfilled brackets) kept for reference. Post-freeze changes are logged as deviations per §8 → `../Docs/paper1_deviation_log.md`.
**Done when:** design doc airtight *against the two verified foils* (✅) + registered/timestamped (✅).
**Produced:** design doc v0.3 + OSF-ready pre-registration draft.

## Phase 2 — Data & model readiness (no experiment yet)  ◐ SUBSTANTIALLY COMPLETE (2026-08-02)
**Goal:** confirm every piece exists before building.
- [◐] **MarkFeed data inventory:** **changed by DEV-01.** BaFCo cannot supply field-level correctness labels — its KIE pages are blank printed templates whose gold values are annotator-authored and not present in the pixels (`../bafco_audit.md`). BaFCo is retained as a layout/key-OCR benchmark and as the rendered mechanism-test substrate; a visually-grounded KIE gold source is still needed. See `../Docs/paper1_deviation_log.md`.
- [x] **`content_list` JSON schema** (borrowed from RAG-Anything) adopted as the intermediate representation — schema **v0.2** (`../Docs/paper1_contentlist_schema.json/.md`) + `../contentlist_producer.py`, fed by MarkFeed's opt-in `research_dump` mode (per-word OCR text/conf/bbox). *(engineering substrate, not novelty)*
- [ ] **Parser orchestration:** MarkFeed as one OCR source + ≥1 alternate engine — stand up the **parser-diversity robustness axis** (kept separate from the matched-mechanism control). *Not started. Note the pilot result: on BaFCo forms MarkFeed's hybrid config is far worse than plain (median CER 0.97 vs 0.21), so the two in-house configs are not an interchangeable pair.*
- [◐] **Power check:** the pilot supplies feasibility + power parameters; `../Docs/paper1_power_analysis.md` remains **illustrative Monte-Carlo only**. Still owed: real per-condition labeled-field counts checked against stable ECE/AURC + a detectable transfer-gap Δ.
- [ ] **L2 decision:** pick the low-resource language + confirm a public KIE set exists; **confirm exact specs of IndicDLP (claimed 2512.20236) and the Mendeley Bangla prescription set** (not yet verified).
- [◐] **Verified open-model shortlist** (from the MKA seed): **Qwen2.5-7B-Instruct (4-bit) verified** — finite per-token logprobs, exact full-vocabulary entropy with demonstrated dynamic range, and seeded sampling that reproduces on repeat and varies across seeds (`../new_1/model_capability_check*.json`; harness `../new_1/model_capability_check.py`). A 0.5B run serves as the cheap control. Remaining shortlist members (Gemma 2 9B, Aya Expanse 8B) not yet run.
- [x] **1-day Bangla sanity check:** run on BaFCo — 15 pages, 467 gold key boxes, `ben+eng`, no tuning (`../bangla_sanity_check.py/.json`). Plain-OCR median CER 0.21 on matched keys; 18% of gold key boxes (84/467) are blank paper and unreadable by any engine, reported separately from genuine recognition failures.
**Done when:** data clears the power bar · L2 fixed · content_list + parser pipeline stubbed · 1 open MVE model chosen + sanity-checked.
**Claude produces:** verified model shortlist + power-check spec + L2 dataset options + content_list/parser scaffold note.

## Phase 3 — Analysis pipeline on synthetic data (still no real outputs)  ✅ COMPLETE since 2026-07-02
*Built ahead of Phase 2 and simply never checked off here; artifacts all live in `../new_1/` and are dated 2026-07-02.*
- [x] Build metric + plot pipeline: adaptive ECE, Brier, AURC, risk–coverage curves, reliability diagrams, transfer gap Δ → `../new_1/trust_transfer_metrics.py`.
- [x] Hand-build ~50 fake fields with known confidence properties; run the full pipeline on them → `../new_1/synthetic_fields_50.csv` + `../new_1/synthetic_validation.py`.
- [x] Verify every number/plot behaves correctly on inputs with known answers → `../new_1/phase3_validation_plots.png` (gitignored as regenerable from the tracked script + CSV).
**Done when:** pipeline produces correct, sane outputs on synthetic data. ✅
**Claude produces:** analysis code + synthetic test harness.

## Phase 4 — Minimal Viable Experiment (make-or-break)  ☐
**Goal:** cheapest real test of the contrast.
- [ ] 1 open model · 2 Bangla layouts (source→L1) · 1 cross-lingual target (L2).
- [ ] 2 task-dependent + 2 task-independent signals, **including the matched pair** (position-agreement vs value-agreement).
- [ ] Fit source calibration map, freeze, measure transfer gap on targets.
- [ ] **GO/NO-GO gate:** contrast present → scale. Absent → diagnose (model? signal? metric?) before scaling — do not brute-force.
**Done when:** the go/no-go call is made with evidence.
**Claude produces:** MVE runner + first-results read + the go/no-go decision.

## Phase 5 — Scale-up  ☐
**Goal:** turn the MVE into the full benchmark + finding.
- [ ] Add 2nd open model (different family) + GPT-4.1 (frontier robustness anchor).
- [ ] More layouts / the full L2 (+ English high-resource control track).
- [ ] Full signal set + baselines (incl. ExtractConf-style fusion as a comparison point).
- [ ] Full statistics: bootstrap CIs, effect sizes, paired significance tests, multiple-comparison correction.
**Done when:** results tables + figures complete with uncertainty quantified.
**Claude produces:** full experiment harness + results tables/figures.

## Phase 6 — Write + release  ☐
**Goal:** the paper and the public artifact.
- [ ] **Venue decision** via the rule (clean cross-lingual finding across ≥2 models → ACL/EMNLP main · benchmark/taxonomy stronger → NeurIPS D&B · fastest doc-community → ICDAR).
- [ ] Write paper to that venue's format.
- [ ] Release dataset (Bangla low-resource + English control) + code.
- [ ] Related work / positioning straight from the Phase 0 table.
**Done when:** submission-ready draft + released artifact.
**Claude produces:** paper draft sections + dataset card + repo README.

---

**The discipline (from the program map):** universal method, low-resource validation — never the reverse · frozen open LLMs · public benchmark = headline, proprietary data = bonus · the instrument is the contribution, the finding is what it reveals.
