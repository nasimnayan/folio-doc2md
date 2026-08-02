# Paper 1 — Deviation Log

Implements **§8 (Deviations Policy)** of the pre-registration: *"Any departure from this
document (added/removed conditions, changed metrics, changed analysis, descoping under §3.3)
will be logged with date and rationale and reported in the paper's deviations section. The
frozen predictions (§6) are not edited post hoc; a failed prediction is reported as such."*

The OSF pre-registration is **submitted and timestamped**; the registered version is held
outside this repo (the in-repo `../Design/paper1_osf_prereg.md` is a stale pre-submission
copy with unfilled brackets, banner-marked as such). Everything below post-dates the freeze.
Entries are append-only: correct an entry by adding a superseding one, never by rewriting
history.

> **OWED — registration identifier.** The freeze date is the baseline every entry here is
> measured against, and it is currently unverifiable from inside this repository. Record the
> **OSF registration DOI/URL and its timestamp date** on this line. Each entry below asserts
> it post-dates the freeze; that assertion cannot be checked until this is filled in.
> *(DEV-01's underlying evidence is dated 2026-07-28, so the registration must predate that
> for DEV-01 to be a genuine post-freeze deviation rather than a pre-freeze design choice.)*

| ID | Date | Area | One-line |
|---|---|---|---|
| DEV-01 | 2026-08-02 | Data sourcing — cross-script corpus (§7) | BaFCo gold values are not visually grounded; BaFCo is re-scoped to layout/key-OCR benchmark + rendered mechanism-test substrate, and is **not** a KIE gold source |

---

## DEV-01 — BaFCo cannot serve as a KIE gold source

**Date logged:** 2026-08-02
**Affects:** pre-registration §7 (data sources — the "Cross-script corpus" and "Cross-script
clean stratum" rows) and §9 (exact public Bangla dataset specs, explicitly deferred to Phase 2
as a rule rather than a commitment).
**Does NOT affect:** the frozen hypotheses/predictions (§6), the signal-type taxonomy, the
metrics, or the analysis plan. No prediction is edited.

### What was registered

§7 listed the cross-script corpus as "bilingual Bangla-English documents (prescriptions/forms)
— MarkFeed corpus + public bilingual sets", with **public specs to confirm**, and the
cross-script clean stratum (numeric/date fields, Bengali vs Western numerals) as "drawn from
the above". §9 registered the confirmation of exact public Bangla dataset specs as a Phase-2
*rule*, not a named dataset. BaFCo (*A Document Understanding Benchmark for Complex Bangla Form
Comprehension*, ECCV 2026, arXiv:2607.05614, HF `Mausul/bafco`, CC-BY-NC) was evaluated under
that rule.

### What was found

A read-only audit of the local copy (`../bafco_audit.md`, 2026-07-28; 718 files, 325.2 MiB,
709 page images) established that **the BaFCo KIE images are blank, unfilled printed form
templates**, and that the gold `value_name` strings are overwhelmingly **annotator-authored
synthetic fill-ins that are not physically present anywhere on the page**.

Verified three independent ways:
1. a 20-page random sample;
2. targeted key-box vs value-box crops;
3. a crop of the **highest-ink value boxes in the entire dataset** — the strongest available
   counter-evidence, and it did not overturn the finding.

The one qualification: a minority of value boxes *do* contain real printed ink, but on
inspection that ink is the form's own **printed sub-labels** (`জেলা:`, `Processor:`,
`Chemical Name`) — key-like template text recorded as a "value", not a filled entry.

Corroborated by the Bangla sanity-check pilot (`../bangla_sanity_check.json`; 15 pages,
467 annotated gold key boxes): **84 gold boxes (18.0%) are blank paper** by the <1% dark-pixel
test — regions no OCR engine can read, reported separately there from genuine recognition
failures.

### Why this matters

No OCR engine and no VLM can "read" these values off the image, because there is nothing on
the page to read. Any accuracy or correctness label computed against BaFCo `value_name` would
therefore measure *annotator invention*, not extraction. Since Paper 1's dependent variable is
per-field extraction correctness — the thing every trust signal is calibrated against — using
BaFCo as a KIE gold source would silently corrupt the primary measurement.

### Deviation adopted

BaFCo is **retained** in two roles and **removed** from a third:

- **(a) Layout / key-OCR benchmark — RETAINED.** The *key* boxes are genuinely visually
  grounded, so BaFCo remains valid for layout detection and key-text recognition measurement.
  The pilot uses it in exactly this way.
- **(b) Rendered mechanism-test substrate — RETAINED, and this role is new.** Because the pages
  are blank templates with marked value boxes, we can fill them ourselves rather than transcribe
  them: `../render_stimuli.py` renders invented values (`../stimulus_values.json` — all
  fabricated; no real person's data) into the value boxes of 20 selected bn templates, each
  rendered twice (A/B) with every numeric field's numeral system flipped. Ground truth is exact
  **by construction** because we author the pixels. This supplies the within-document numeral
  stratum of design doc §5.3, with numeral system orthogonal to content, field position,
  template and scan condition, and with both digit sets drawn from a single font face
  (Nirmala UI) so the manipulation is not confounded with typeface.
- **(c) KIE gold source — REMOVED.** BaFCo supplies no `gold_value`. A visually-grounded Bangla
  KIE set is still owed for the ecological/deployment arm (RQ4); that is now the open Phase-2
  data item, tracked in `../Design/execution_roadmap.md`.

### Consequences to carry into the paper

1. **The mechanism stratum is now rendered rather than naturally occurring.** This strengthens
   causal isolation (exact ground truth, exact counterbalancing) and weakens ecological
   validity: rendered pages lack real print/scan degradation, so OCR-confidence distributions
   on them are cleaner than in deployment. The mechanism test (RQ2/RQ3) and the ecological test
   (RQ4) must therefore stay reported separately, and **RQ4 must not be run on rendered
   stimuli** — it requires real documents. The design already separates these two tests (§5.1);
   this deviation makes that separation load-bearing rather than stylistic.
2. **The registered "numeral stratum is cleanest but weakest" caveat** (§9 / analysis plan) now
   cuts both ways, and should be restated in the paper with the rendering disclosed up front.
3. **Licensing.** BaFCo is **CC-BY-NC-4.0** (dataset; accompanying code MIT) — non-commercial
   use only, attribution required. Source: Mausul Azad et al., *"BaFCo: A Document Understanding
   Benchmark for Complex Bangla Form Comprehension"*, arXiv:2607.05614, HF `Mausul/bafco`.
   Neither the corpus nor the rendered stimuli (which contain BaFCo template pixels) are
   redistributed through this repository — `data/` is gitignored and the stimuli are
   regenerated with `python research/render_stimuli.py`. Any public release ships the generator
   and the value pool, not the derived images.

   **Disclosure of what IS tracked.** `../bangla_sanity_check.json` (committed, and on a public
   branch) contains BaFCo-derived annotation content: the **`gold_key_text` string and
   `gold_bbox_xyxy` for 467 gold *key* boxes across 15 pages**, alongside our own OCR output and
   per-key metrics. It does **not** contain BaFCo's `value_name` strings — the synthetic gold
   values that DEV-01 is about are absent. Retained rather than redacted because `gold_key_text`
   is what makes every per-key CER in that file interpretable and checkable; removing it would
   leave unverifiable numbers. This is an excerpt (467 of BaFCo's 1,926 KV pairs / 16,382 layout
   entities) reproduced for research evidence with attribution as above. **Open question for the
   PI:** MarkFeed is a potentially commercial product, and CC-BY-NC restricts commercial use —
   if that reading is a concern, the mitigation is a field-level redaction of `gold_key_text`
   (keeping CER, confidence, ink fraction and bbox) and a regeneration note, at the cost of the
   file's self-verifiability.

### Evidence

- `../bafco_audit.md` — the read-only audit; §4 in particular (ink analysis + top-ink crops).
- `../bangla_sanity_check.json` — `blank_box_finding` (84/467, 18.0%).
- `../render_stimuli.py` + `data/markfeed_bangla/rendered/manifest.json` — stimulus generation
  log, including the box-selection ink threshold and its provenance.
