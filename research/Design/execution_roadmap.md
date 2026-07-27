# Paper 1 — Execution Roadmap (phase-wise checklist)

**Program:** *The Transferability of Trust Signals* · **Artifact:** Paper 1.
**How to use this:** each phase ends with a concrete deliverable. Say "execute Phase N" and that deliverable gets built. Gates are hard — don't skip ahead.

**CURRENT STATUS:** **Phase 0 CLOSED.** **Phase 1 steps 1.1–1.6 DONE** (design doc v0.3) + **1.7 pre-registration DRAFTED** (`paper1_osf_prereg.md`) — **awaiting your OSF submission** (that timestamp = design freeze = Phase 1 complete = Phase 2 unlock). Phase 2 prep can be lined up now but **no data/model analysis until OSF is timestamped**.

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

## Phase 1 — Design doc finalize + pre-registration  ◐ 1.1–1.6 DONE · 1.7 DRAFTED (awaiting your OSF submit)
**Goal:** freeze the *re-scoped* experiment on paper before any code.
**Done in dependency order (contribution framing → experiment structure → control + baselines → brackets → freeze).** Steps 1.1–1.6 were one clean pass over the design doc (now **v0.3**); 1.7 is the freeze.
- [x] **1.1 Propagated the re-scoped contribution** — cross-SCRIPT transfer of a *frozen* calibration map as the spine (design doc §0.1 framing anchor locks mechanism-claim framing).
- [x] **1.2 Restructured conditions** — same-script layout (DocILE→CORD) = foil reproducing **ExtractConf**; within-document cross-script (Latin↔Bengali) = novel core; split into **Mechanism test vs Ecological/deployment test** (§5.1).
- [x] **1.3 Reframed matched-mechanism control** as causal isolation (position vs value variant on identical instances, two minimally-different reads), distinct from Hunter–Mapper; **parser diversity moved to a separate robustness axis** (§5.2, §5.5).
- [x] **1.4 Inserted ExtractConf + Jang as explicit foils/baselines**; added discrimination **ROC AUC** + aligned ECE/Brier/AURC/risk–coverage for head-to-head comparability (§6/§8).
- [x] **1.5 Filled brackets** — English DocILE/CORD; bilingual Bangla + MarkFeed; **numeral-script clean stratum**; model shortlist seeded from MKA (Qwen2.5-7B · Gemma 2 9B · Aya Expanse 8B) + GPT-4o anchor; unverified datasets flagged (§6/§7).
- [x] **1.6 Finalized Predictions (§9) + Analysis Plan (§11)** — **per-signal = primary, fused-per-group = secondary**; primary test = the cross-script vs same-script **interaction**; convergence-across-strata standard; numeral cleanest-but-weakest caveat.
- [◐] **1.7 OSF pre-registration DRAFTED** (`paper1_osf_prereg.md`) with honest existing-data disclosure + sample-size-as-a-rule (power the interaction). **Awaiting YOUR action:** fill author/date brackets → paste into OSF → timestamp. *This freeze gates Phase 2 — no data/model analysis before it.*
**Done when:** design doc airtight *against the two verified foils* (✅) + registered/timestamped (**pending your submit**).
**Produced:** design doc v0.3 + OSF-ready pre-registration draft.

## Phase 2 — Data & model readiness (no experiment yet)  ☐
**Goal:** confirm every piece exists before building.
- [ ] **MarkFeed data inventory:** field-level correctness labels confirmed; layouts A/B identified; count of labeled fields per condition.
- [ ] **`content_list` JSON schema** (borrowed from RAG-Anything) adopted as the intermediate representation; wire MarkFeed output into it. *(engineering substrate, not novelty)*
- [ ] **Parser orchestration:** MarkFeed as one OCR source + ≥1 alternate engine — stand up the **parser-diversity robustness axis** (kept separate from the matched-mechanism control).
- [ ] **Power check:** labeled fields/condition needed for stable ECE/AURC + a detectable transfer-gap Δ; confirm each condition clears it.
- [ ] **L2 decision:** pick the low-resource language + confirm a public KIE set exists; **confirm exact specs of IndicDLP (claimed 2512.20236) and the Mendeley Bangla prescription set** (not yet verified).
- [ ] **Verified open-model shortlist** (from the MKA seed): per-model current Bangla support · local-GPU · logprob/sampling access · future-proof.
- [ ] **1-day Bangla sanity check:** chosen MVE model gives acceptable extraction on the Bangla source layout (else swap — measure signal transfer, not model incapacity).
**Done when:** data clears the power bar · L2 fixed · content_list + parser pipeline stubbed · 1 open MVE model chosen + sanity-checked.
**Claude produces:** verified model shortlist + power-check spec + L2 dataset options + content_list/parser scaffold note.

## Phase 3 — Analysis pipeline on synthetic data (still no real outputs)  ☐
**Goal:** validate the measurement code before real data touches it.
- [ ] Build metric + plot pipeline: adaptive ECE, Brier, AURC, risk–coverage curves, reliability diagrams, transfer gap Δ.
- [ ] Hand-build ~50 fake fields with known confidence properties; run the full pipeline on them.
- [ ] Verify every number/plot behaves correctly on inputs with known answers.
**Done when:** pipeline produces correct, sane outputs on synthetic data.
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
