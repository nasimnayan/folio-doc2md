# Paper 1 — Parser Capability Verification (Implementation-Readiness)

**Purpose.** Verify what each parser **actually exposes as raw outputs**, so Paper 1's **task-dependent** signals (design doc §3.1) can be computed. This is an **implementation-readiness audit only** — no hypothesis, condition, signal, or analysis is added or changed. The single question: **does MarkFeed already provide every raw quantity Paper 1 needs? If not, what is the smallest engineering change?**

**Boundary (committed).** This is the **last preparation document.** After it: OSF submission → power analysis → Phase 2 execution. **No more design-related documents, no design expansion.** Each task-dependent signal below maps to a raw quantity a parser must expose; nothing new is introduced.

**Scope decision (my call).** Paper 1's parser-diversity axis (§5.5) is **MarkFeed's two configs only** — Tesseract-only and hybrid PaddleOCR+Tesseract. MinerU / Docling / standalone PaddleOCR are *future* integration (not used in Paper 1), so they get a one-line forward-compat status, not a full audit — to avoid re-expanding scope.

---

## 1. Raw quantities Paper 1 actually needs (derived from §3.1)

| Task-dependent signal (§3.1) | Raw quantity the parser must expose |
|---|---|
| TD1 OCR confidence over field span | **token/word-level OCR confidence** + token text (to map to the field) |
| TD2 bbox geometry / layout | **bounding boxes** (word/line/char) + page dimensions |
| TD3 positional agreement across two reads | **bounding boxes** (to compare two reads' localisations) |
| TD4 local image quality (Laplacian) | **bounding box** only — the Laplacian is computed by us from the source image; *not a parser requirement* |
| TD5 OCR detection/recognition score | **per-token recognition (and, if available, detection) score** |
| *(grounding / stratification)* | **token text**, **page index**, **reading order** (to reconstruct field spans + tag script) |

*Note:* TD4 needs no parser feature beyond the bbox (image crop + Laplacian is our downstream compute). Table structure and image-region cropping are **not required** for the core numeral/free-text strata; noted below only for completeness.

---

## 2. Capability matrix — MarkFeed's two configs

Legend: **Native** = engine produces it directly · **Derived** = obtainable from other outputs we already have · **Missing** = not produced · **NV** = *Needs Verification in MarkFeed's own output* (the engine may compute it, but whether MarkFeed **exposes** it must be checked in the app).

| Raw quantity | Needed by | Tesseract-only (MarkFeed) | Hybrid PaddleOCR+Tesseract (MarkFeed) |
|---|---|---|---|
| Token/word OCR confidence (0–1) | TD1 | Native (Tesseract `conf` via `image_to_data`) · **NV: MarkFeed exposes it?** | Native (Paddle rec-confidence; Tess `conf`) · **NV: which engine's conf per token + exposure** |
| Bounding boxes (word/line/char) | TD2/3/4 | Native (word/line/char boxes) · **NV exposure** | Native (Paddle line quad; Tess word box) · **NV: box granularity + exposure** |
| Recognition / detection score (separable) | TD5 | Partial — Tesseract `conf` *is* the recognition score; **no separate detection score** → treat conf as TD5 | Native-ish — PaddleOCR has separable detector + recogniser scores · **NV exposure** |
| Token text | grounding/script | Native · **NV exposure** | Native · **NV exposure** |
| Page index (multi-page) | metadata | Native · **NV exposure** | Native · **NV exposure** |
| Reading order | field-span reconstruction | Native (block/par/line/word hierarchy) · **NV exposure** | Derived (line order) · **NV** |
| Output format (machine-readable) | pipeline | Native (TSV / hOCR / ALTO) · **NV what MarkFeed emits** | Native (JSON) · **NV MarkFeed format** |
| Bengali recognition + confidence | all TD on Bengali fields | **NV** (Tesseract `ben` exists; **quality/availability verify**) | **NV** (PaddleOCR multilingual/Bengali — **availability + quality verify**) |
| License | legal | Apache-2.0 (Tesseract) · verify MarkFeed's own | Apache-2.0 (both) · verify MarkFeed's own |
| Speed / hardware | feasibility | CPU, moderate · verify | GPU-accelerated · verify |
| Image-region crop (for Laplacian) | TD4 | **Derived** (we crop source image by bbox — not a parser feature) | **Derived** (same) |
| Table structure | *not core* (invoice line-items only) | Missing (not native) | Native-ish (PP-Structure) · **NV whether MarkFeed uses it** — *not required for Paper 1* |

**Future parsers (forward-compat only, not audited):** MinerU — rich layout + boxes, maps into `ocr.tokens` later; Docling — structure-focused; standalone PaddleOCR — same engine as the hybrid. All are **out of scope for Paper 1**; listed so the `content_list` schema stays parser-agnostic.

---

## 3. Gap verdict — does MarkFeed already provide everything?

**The underlying engines provide every core raw quantity Paper 1 needs.** Token confidence, bounding boxes, token text, page index, and reading order are all **Native** in Tesseract and in the PaddleOCR+Tesseract hybrid. TD4 (Laplacian) needs only the bbox + source image — **derived by us**, no parser feature required.

**The one real uncertainty is exposure, not existence.** Whether **MarkFeed surfaces** these intermediate per-token fields (confidence + boxes + recognition score + engine tag) in its output — rather than emitting only the final extracted JSON value — is the thing to verify. This is exactly the `content_list` `ocr.tokens[]` array from the schema.

**Two config-level differences (expected, not problems):**
- **TD5 separability:** Tesseract exposes a single `conf` (recognition ≈ confidence; no separate detection score); the hybrid can separate detector vs recogniser. This is a per-config capability *difference* — and the parser-diversity axis (§5.5) *expects* configs to differ. **No design change; both are recorded per-engine.**
- **Bengali quality** differs by engine and must be verified per config (NV). If one config's Bengali OCR is materially weaker, that is *data* the parser-diversity axis measures, not a defect to fix.

---

## 4. Smallest engineering modification (if MarkFeed doesn't already expose the raw layer)

**Add a verbose/debug output mode to MarkFeed** that emits the **intermediate OCR layer** — a list of `{token_id, text, bbox, ocr_confidence, recognition_score?, engine}` per document — alongside the final extracted JSON. That is precisely the schema's `document.ocr.tokens[]`. Nothing else is needed: the engines already compute these values; the change is only to **stop discarding them** at MarkFeed's output boundary.

- **Effort:** small — surface existing intermediate values; no new model, no new signal, no re-architecture.
- **Acceptance test:** the emitted per-token records validate against `paper1_contentlist_schema.json` (§7 validity rules), for both a Latin field and a Bengali field.

---

## 5. Blocking-issue check (the only thing that could touch the freeze)

Escalate to you (stop, don't work around) **only if**: **both** MarkFeed configs prove unable to produce Bengali OCR with token confidence at all (i.e., Bengali is genuinely unsupported in both), which would make the Bengali task-dependent signals uncomputable. *Not expected* — Tesseract `ben` and PaddleOCR multilingual both exist; this is marked **NV** to confirm, not a predicted failure. Anything less (one config weaker, exposure needs the §4 change, TD5 single-vs-separable) is handled within the frozen design.

---

## 6. Verification checklist (run in Phase 2)

- [ ] Run each MarkFeed config on 1 Latin field + 1 Bengali field; inspect the raw output.
- [ ] Confirm exposure of: token text, token confidence, bbox, page index, reading order, engine tag (mark Native/NV/Missing per config).
- [ ] Confirm Bengali recognition works and returns confidence in both configs (record quality qualitatively).
- [ ] Check recognition/detection separability per config (TD5).
- [ ] Validate emitted per-token records against `paper1_contentlist_schema.json`.
- [ ] If any core field is not exposed → implement the §4 verbose-mode change → re-validate.
- [ ] Record license + speed/hardware per config.

---

## 7. Phase 2 verification results (2026-07-26)

**What changed.** `converters/confidence.py`, `converters/layout_ocr.py`,
`converters/pdf_converter.py`, and `worker.py` were given an opt-in **research-dump mode**
(`job.json["research_dump"]: true`, overridable by `MARKFEED_RESEARCH_DUMP=1`) that persists the
raw per-word OCR tokens both configs already compute but previously discarded — this is §4's
"smallest engineering modification," now built. When off (the default), behavior/outputs are
unchanged: the same job (`medical-question-2000.pdf` p0, both configs) was run with and without
the change and `converted.md`/`result.json` diffed byte-for-byte identical in both cases.

**Test pages.** The same two samples `research/dump_raw.py` uses — `chemistry-1.pdf` p50 (mixed
Bengali/Latin, formula-dense) and `medical-question-2000.pdf` p0 (Bengali MCQ text + one English
MCQ) — run through a real `research_dump` job in both Tesseract-only and hybrid configs (4 runs
total), plus a synthetic digital PDF to exercise the forced-OCR path (§ requirement below).

### §6 checklist — ticked with findings

- [x] Run each MarkFeed config on 1 Latin field + 1 Bengali field; inspect the raw output. — Done:
  both sample pages contain Bengali + Latin fields (chemistry_p50's English subheading/math
  notation; medical_p0's English MCQ #9); both configs ran cleanly on both.
- [x] Confirm exposure of: token text, token confidence, bbox, page index, reading order, engine
  tag. — **All now Native+Exposed** (upgraded from Native/NV in §2's table) via
  `jobs/<id>/tokens/<page>.json`: `text`, `conf` (raw Tesseract 0–100), `bbox` (full-page px,
  translated from crop-relative for hybrid regions), `page`, `engine` ("tesseract" always — see
  the dated correction below), and — hybrid only — a `region.reading_order` index (0-based, taken
  directly from `_reading_order()`'s sort order). Empirically confirmed across all 4 runs: 422
  tokens (chemistry_p50 plain), 535 (chemistry_p50 hybrid), 317 (medical_p0 plain), 283
  (medical_p0 hybrid) — 0 tokens with non-finite confidence, 0 tokens with a bbox outside page
  bounds, in every run.
- [x] Confirm Bengali recognition works and returns confidence in both configs. — Yes, e.g.
  chemistry_p50 token `"৩০"` conf 96.0 (plain), `"উচ্চ"` conf 86.0 (hybrid); medical_p0's page is a
  genuinely hard scan and returns low confidence throughout (mean_conf ~21–25%, matching the
  pre-existing `result.json` aggregate) — a realistic hard case, not a script-handling bug.
- [x] Check recognition/detection separability per config (TD5). — **Confirmed NOT separable as
  §2 described; see the dated correction below.**
- [x] Validate emitted per-token records against `paper1_contentlist_schema.json` (§7 validity
  rules). — **Partial pass, documented gap.** The raw fields map cleanly in principle (`text`→
  `text`; `conf/100`→`ocr_confidence`; `[left,top,width,height]`→a `bbox` format conversion), but
  the raw dump does **not** validate as-is against the schema's `additionalProperties: false`
  token object: `token_id` is an int here (schema requires a string), there is no per-token
  `script` tag (schema requires one — the same gap `diagnosis_report.md` §3 already flagged as
  missing, out of scope for this research-dump step), and the raw dump carries extra fields the
  schema rejects (`block_num`/`par_num`/`line_num`/`word_num`/`region`). A small transform layer
  (id-to-string, conf normalization, script detection, field pruning) is needed between this raw
  dump and the schema — not a blocker, but "already validates" would be an overclaim.
- [x] If any core field is not exposed → implement the §4 verbose-mode change → re-validate. —
  Implemented as the `research_dump` opt-in mode described above; re-validated per the bullets
  above.
- [ ] Record license + speed/hardware per config. — **Not covered by this pass** (unchanged from
  the general Apache-2.0/CPU-vs-GPU knowledge already in §2's table); throughput timing belongs to
  the `benchmark/` suite, not this token-exposure check.

**Additional finding beyond the checklist (requirement 4 of the research-dump task):** digital
pages can now be forced through the OCR path in research-dump mode so a research run always
produces tokens, even for pages that would otherwise skip OCR entirely. Verified on a synthetic
one-page digital PDF: with `research_dump` off, `source="digital"`, no `tokens/` directory. With it
on, `source="ocr"`, `row["forced_ocr"] = true`, and `tokens/0.json` is written.

### Dated correction to §2 (2026-07-26): "no Paddle recognition anywhere"

§2's recognition/detection-score row characterizes the hybrid config as **"Native-ish — PaddleOCR
has separable detector + recogniser scores."** This is corrected, per `research/diagnosis_report.md`
§2 and confirmed empirically in this pass: **there is no PaddleOCR text-recognizer in this pipeline
at all.** PaddleOCR's `LayoutDetection` contributes only a per-**region** detection/layout score
(captured here as `region.paddle_det_score`, e.g. 0.899, 0.684 in the runs above) — a confidence
that a *box* is a text/title/table/figure region, not a confidence that the *characters inside it*
were read correctly. All character recognition, in both configs, is Tesseract's `image_to_data`
`conf` (0–100), captured per-token as `conf`. So TD5 is **not separable** in either config: there is
exactly one recognition score (Tesseract's), plus — hybrid only — one *additional, different-kind*
signal (Paddle's region-detection score), not a second recognition score to separate it from. The
original §2 text above is left as-is; this note supersedes it.

### Record-integrity note (2026-07-27): what persists vs. what was asserted

A follow-up audit checked §7's claims against artifacts actually surviving on disk. The
original §7 text above is left as-is; this note corrects two overclaims and records fresh
verification.

- **Byte-identical `research_dump`-OFF diff — now reproduced for BOTH configs (was
  assertion-only for hybrid).** §7 states the OFF-mode outputs "diffed byte-for-byte
  identical" but persisted no diff artifact. Re-run 2026-07-27 by checking out the
  pre-change code in a detached `git worktree` at `HEAD` (`e6b213c`, which has no
  `research_dump` parameter) and diffing its `convert_pdf` output against the current tree
  called with `research_dump=False`, same input page:
  - **plain** (`medical-question-2000.pdf` p0): `converted.md` `sha256 5e1d76fe…a8d582b`,
    `result.json` `sha256 8d853f0b…b4bef91b` — identical before/after.
  - **hybrid** (`chemistry-1.pdf` p50): `converted.md` `sha256 90dc0f85…c14f37c`,
    `result.json` `sha256 91b43acd…40b56f` — identical before/after.
  In both, the pre-change tree reported `has_research_dump=False` and the current tree
  `True`, and neither wrote a `tokens/` directory when OFF — i.e. genuinely different code,
  identical durable output.
- **Only 2 of the 4 token dumps persist on disk (was implied to be 4).** §7 reports 4 runs
  with specific token counts. `research/make_sample_research_dump.py` persists exactly one
  config per sample doc, so only **`medical_p0` plain (317 tokens)** and **`chemistry_p50`
  hybrid (535 tokens)** exist under `research/contentlist_samples/jobs/` — both counts
  matching §7. The **`chemistry_p50` plain (422)** and **`medical_p0` hybrid (283)** runs
  were transient during the original audit and have **no surviving artifact**; they are
  regenerable (add both configs to `make_sample_research_dump.py`) but are not currently on
  disk. The Phase-2 checklist's "one Latin + one Bengali field, both configs" is still
  satisfied by the two persisted dumps (each covers both scripts).
- **`research/` is now tracked.** Previously untracked (no baseline to diff against); the
  research scripts + schema v0.2 were committed to `research-paper1` on 2026-07-27 so future
  audits have a git baseline.

---

*This is the final Paper-1 preparation document. Order from here: **OSF submission → power analysis (Phase 2 first task) → Phase 2 execution.** No further design-related documents.*
