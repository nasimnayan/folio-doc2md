# BaFCo — read-only dataset audit

**Dataset:** BaFCo, *A Document Understanding Benchmark for Complex Bangla Form Comprehension* (ECCV 2026), arXiv:2607.05614. HF repo `Mausul/bafco`.
**Local path:** `data/bafco/` — **audited read-only; nothing in the dataset was modified, moved, or renamed.**
**Audit date:** 2026-07-28. All analysis scripts were run from the session scratchpad with `PYTHONDONTWRITEBYTECODE=1` so no `__pycache__` was written into the dataset tree. The upstream `release_loader.py` was read but never imported, and `stage_kie_flat_images()` (which copies files) was never called.

> **Headline finding, stated up front because it changes how this dataset can be used.**
> The BaFCo KIE images are **blank, unfilled printed form templates**. The gold `value_name`
> strings are overwhelmingly **annotator-authored synthetic fill-ins that are not physically
> present anywhere on the page**. This is verified three ways — a 20-page random sample, targeted
> key-vs-value crops, and a crop of the **highest-ink value boxes in the entire dataset** (§4).
> The one qualification: a minority of value boxes *do* contain real printed ink, but on
> inspection that ink is the form's own **printed sub-labels** (`জেলা:`, `Processor:`,
> `Chemical Name`), i.e. key-like template text recorded as a "value" — **not a filled entry.**
> Net: BaFCo **cannot supply a visually-grounded `gold_value`** for Paper 1, and no OCR or VLM
> can "read" these values off the image because there is nothing there to read.

---

## 1. Structure

### Totals

| Measure | Value |
|---|---|
| Files (excluding `.cache/`) | **718** |
| Total size (excluding `.cache/`) | **325.2 MiB** (341,021,777 bytes) |
| `.cache/` | 710 files, **0.4 MiB** (HF snapshot bookkeeping: 707 `.metadata`, 1 `.tag`, 1 `.json`, 1 no-ext — **pointer files only, images are not duplicated**) |

By file type (excluding `.cache/`):

| Extension | Files | Size |
|---|---|---|
| `.jpg` | 709 | 314.33 MiB |
| `.json` | 4 | 10.88 MiB |
| `.md` | 3 | 0.01 MiB |
| `.py` | 1 | ~3 KB |
| no extension (`.gitattributes`) | 1 | 2.5 KB |

### Directory tree (2 levels)

```
data/bafco/
├── .cache/                     (710 files — HF snapshot metadata, ignore)
├── bafco_dla/                  (471 files)
│   ├── images/                 (469 .jpg, partitioned by Bengali domain name)
│   ├── all_annotations.json    (7,913,416 B)
│   └── README.md
├── bafco_kie/                  (244 files)
│   ├── bn/                     (110 .jpg in 83 form folders)
│   ├── en/                     (130 .jpg in 73 form folders)
│   ├── all_annotations.json    (1,747,255 B)
│   ├── bn_annotations.json     (1,009,100 B)
│   ├── en_annotations.json     (738,158 B)
│   └── README.md
├── .gitattributes
├── README.md
└── release_loader.py           (upstream adapter for the eval pipeline)
```

### Where things live, and what the splits are

- **Images.** Two disjoint image pools. KIE images are under `bafco_kie/{bn,en}/form_<id>/<page>.jpg` (240 files). DLA images are under `bafco_dla/images/<Bengali domain>/form_<id>__<slug>/<page>.jpg` (469 files). Load paths come from each record's `local_images` field; `source_image_paths` is **provenance only and does not resolve locally**.
- **Annotations.** One JSON per subset at the subset root.
- **Splits.** There is **no train/val/test split at all.** The only partition is by **language** in KIE (`en_annotations.json` / `bn_annotations.json`), which I verified is an exact, non-overlapping partition of `all_annotations.json` (73 en + 83 bn = 156 forms, zero id overlap, union equals the full id set). DLA ships a single `all` split. **Do not sum `en_` + `bn_` + `all_` — that triple-counts.**

### Counts as released, vs. what the README claims

| | README / paper claim | Actually in this download |
|---|---|---|
| DLA forms | 200 forms, 316 pages | **273 forms, 399 pages** |
| DLA layout entities | 16,382 | **20,282 boxes** |
| DLA relations | 8,771 | **10,286** |
| KIE key–value pairs | 1,926 across 156 forms | **1,926 usable** (of 2,309 raw records) across **156 forms** ✓ |

The KIE headline number reproduces **exactly** once empty records are dropped. The DLA release is **larger** than the paper's stated benchmark, and **I could not reproduce the 200-form figure.** I computed the obvious exclusion sets rather than hand-waving at them: 23 forms carry a `skip_non_form` flag (9 `Duplicate`, 5 `Should be split into multiple`, 4 `Need Expert Advice`, 3 `Skip, don't want to annotate`, 2 `Corrupted`) and 63 have `form_type: None`; their **union is 85**, leaving **188** — which overshoots 200 rather than landing on it. So the release is not simply "the benchmark plus a discard pile", or at least not by this filter. **The discrepancy is unexplained** (see unknowns).

---

## 2. Annotation format

### KIE schema — exactly as found

Top-level keys per form (union over all 156): `id`, `language`, `source_image_paths`, `local_images`, `annotations`.
Page-block keys: `page`, `annotations`.
KV-record keys (union over all 2,309): `key_id`, `key_type`, `key_text`, `key_bbox_pixel`, `val_id`, `value_type`, `value_name`, `value_bbox_pixel`, `page_number`.

### One real key–value record, verbatim

Dumped straight from `bafco_kie/all_annotations.json` with `ensure_ascii=False` (form `id=2`, `language="bn"`, page 0) — this is the file's own bytes, not the README's illustration:

```json
{
  "key_id": "BapMLtAeHt",
  "key_type": "Key",
  "key_text": "নাম",
  "key_bbox_pixel": {
    "x": 271.79548472775565,
    "y": 1284.4528552456838,
    "width": 679.4887118193892,
    "height": 87.6759628154052
  },
  "val_id": "2Fwe570Aub",
  "value_type": "Value",
  "value_name": "আলভী সরকার",
  "value_bbox_pixel": {
    "x": 981.9707835325366,
    "y": 1293.2204515272244,
    "width": 679.4887118193892,
    "height": 87.6759628154052
  },
  "page_number": 0
}
```

Note the two bboxes have **identical width and height** — a recurring pattern, suggesting value boxes were often produced by duplicating and translating the key box rather than drawn to fit actual value content. This matters for using them as tight `value_bbox` (see §7).

### Bounding boxes — yes, per key *and* per value

| | Count |
|---|---|
| Records with `key_bbox_pixel` | 2,308 / 2,309 |
| Records with `value_bbox_pixel` | 1,926 / 2,309 |

Sub-keys are `{x, y, width, height}` — **absolute pixels**, top-left origin (KIE only; DLA boxes are percentages of page dimensions, a different convention — do not mix them). I independently verified the pixel scaling is correct by cropping `key_bbox_pixel` regions and confirming the crop contains exactly the printed `key_text` (see §4 method).

### Entity / field type labels — effectively absent in KIE

`key_type` and `value_type` are **role markers, not semantic field types**, and they are noisy:

- `key_type`: `Key` 2,089 · `Value` 220
- `value_type`: `Value` 1,859 · `None` 392 · `Key` 58

That is the entire type vocabulary in KIE: two tokens, `Key` and `Value`, applied inconsistently (220 records mark the key slot as "Value"; 58 mark the value slot as "Key"; 392 have no value type at all). **There is no `field_type` such as date / amount / name / ID anywhere in the KIE annotations.**

### The 26 entity types — they are in DLA, not KIE

The paper's 26-entity schema is the **DLA box-label vocabulary**. I enumerated it and it is **exactly 26 distinct labels**, confirming the claim:

| # | Label | Boxes | | # | Label | Boxes |
|---|---|---|---|---|---|---|
| 1 | Form Key | 5,222 | | 14 | Header | 252 |
| 2 | Form Value | 4,620 | | 15 | Table | 245 |
| 3 | Table Col PKey | 1,721 | | 16 | Tick Mark | 228 |
| 4 | Table Col Value | 1,652 | | 17 | Section Title | 195 |
| 5 | Table Row Value | 1,328 | | 18 | Table Caption | 157 |
| 6 | Inline Value | 795 | | 19 | Table Index | 83 |
| 7 | Text Block | 648 | | 20 | Figure/Diagram/Logo | 77 |
| 8 | Signature Val | 638 | | 21 | Gibberish, Mark for removal | 60 |
| 9 | Signature Key | 632 | | 22 | Photo Field | 51 |
| 10 | Checkbox | 478 | | 23 | Page Num | 46 |
| 11 | Table Row PKey | 465 | | 24 | Footer | 35 |
| 12 | Inline Key | 363 | | 25 | Table Section Title | 12 |
| 13 | Title of Form | 269 | | 26 | Others | 10 |

Total 20,282 boxes, all `origin: "manual"`. Plus 10,286 relations (`direction`: `right` 10,208, `left` 78) linking boxes by id. Note these are **structural/layout** categories (is this a key cell? a table column header? a signature slot?), **not semantic field types** — none of them tells you a field holds a date or a monetary amount.

DLA also carries form-level metadata: `form_type`, `language`, `difficulty_rating` (1–3), `form_state`, `skip_non_form`, `unclear_flag`, and a Bengali `domain` across 16 domains (largest: চাকুরি_সংক্রান্ত 91, লাইসেন্স_সংক্রান্ত 38, সিটি_কর্পোরেশন 29).

### Page and form ids — present, but the two subsets do not share an id space

- Form id: `id` (KIE range 2–1122; DLA range 1253–2279). **Intersection of the id sets is zero** — ids are not a join key.
- Page id: `page` in each page block, and `page_number` duplicated inside each KV record; both index into `local_images`.
- **A partial join does exist via `source_image_paths`:** 240 unique KIE paths, 471 unique DLA paths, **108 exact-string overlap** (identical by basename too). So **108 of 240 KIE pages (45%)** have a corresponding DLA-annotated page. That is the only bridge between the subsets, and it covers under half of KIE.

---

## 3. Images

| | KIE (240 images) | DLA (469 images) |
|---|---|---|
| Format | JPEG (240/240) | JPEG (469/469) |
| Colour mode | **RGB (240/240)** | **RGB (469/469)** |
| Width min/median/max | 2055 / 2550 / 4200 | 750 / 2530 / 5325 |
| Height min/median/max | 1921 / 3391 / 4262 | 1000 / 3508 / 7309 |
| Megapixels min/max | 4.77 / 10.87 | 0.75 / 38.92 |
| Distinct (w,h) pairs | 52 | 68 |
| File size min/med/max | 129 / 449 / 873 KB | 129 / 426 / 1948 KB |
| **JFIF DPI metadata** | **absent — `None` for all 240** | **absent — `None` for all 469** |
| **EXIF** | **absent — 0/240** | **absent — 0/469** |

**DPI: there is none.** No JFIF density and no EXIF on any of the 709 images. Physical resolution cannot be read from metadata and must not be guessed. (I do not know *why* it is absent — only 65 of 240 KIE files carry a `_converted` marker, so I cannot attribute it to a single re-encoding step.) What *can* be said is that the dominant pixel dimensions are consistent with **300 DPI A4/Letter renders**: the two most common KIE sizes are 2550×3301 (71 images ≈ 8.5″×11″ @ 300 DPI) and 2481×3508 / 2480×3509 (80 images ≈ A4 @ 300 DPI). That is an inference from geometry, not a metadata reading.

**Scans vs photos vs digital renders — mixed, and both kinds are present.** From opening 20 pages plus targeted crops:

- **Digital renders / born-digital PDF exports** are the largest group — perfectly straight, pure-white background, crisp vector-like glyph edges, no sensor noise. Many filenames carry an `Editable_…_converted` marker (65 of 240 page files), and one page even has the source path `C:\Users\user\Downloads\Scholarship.doc` printed in its footer — i.e. a Word document exported to image.
- **Genuine flatbed scans** are a real minority: visible page skew, paper texture, speckle, bleed-through from the reverse side, and in one case (form 52 p1) a page scanned on **green paper** with a scanner-lid edge. Forms 79, 109, 216 and 601 show classic scan artefacts.
- **Camera photos: I saw none** in the sample — no perspective distortion, no uneven lighting, no shadows.

The DLA pool is more heterogeneous than KIE (0.75–38.9 MP vs 4.8–10.9 MP), so DLA contains both very small and very large pages that KIE does not.

---

## 4. PRINTED vs HANDWRITTEN — the critical question

### What I did

Sampling frame: all **240** KIE page images (every `(form, page_index)` pair with an image). Plain random sample of **20**, `random.seed(42)`, no stratification — the resulting language mix was 11 en / 9 bn, close to the 130/110 population split. For each page I rendered the **full page** plus native-resolution crops of that page's annotated **value** regions, and opened every one.

### The verdict, plainly

**Every one of the 20 sampled pages is a printed, machine-typeset form. Zero are handwritten. Zero contain handwritten field entries.**

**And a second finding that matters more: all 20 pages are BLANK — unfilled templates.** Not one sampled page has any value filled in, by hand or by machine.

| # | Form | Lang | Page | Printed / handwritten / mixed | Filled? | Note |
|---|---|---|---|---|---|---|
| 1 | 16 | bn | 0 | printed | no | BUTEX exam application, dotted leaders |
| 2 | 16 | bn | 1 | printed | no | blank subject table |
| 3 | 19 | bn | 0 | printed | no | Shramik Kalyan Foundation |
| 4 | 31 | en | 0 | printed | no | IGCRT STA requisition, empty cells |
| 5 | 32 | en | 0 | printed | no | XRD requisition |
| 6 | 35 | en | 0 | printed | no | BET/Gas sorption |
| 7 | 37 | en | 0 | printed | no | TEM requisition |
| 8 | 52 | en | 1 | printed | no | real scan, green paper |
| 9 | 79 | bn | 0 | printed | no | CUFL scholarship, scan + show-through |
| 10 | 84 | bn | 0 | **mixed** | no | UGC housing form — **one handwritten signature scribble** at the foot of a pre-printed page; all data fields empty, and the signature is not an annotated value |
| 11 | 90 | en | 1 | printed | no | Bangladesh Scouts, page 2 |
| 12 | 109 | bn | 0 | printed | no | TCB vehicle repair, scan |
| 13 | 216 | bn | 0 | printed | no | Social Services allowance, scan |
| 14 | 278 | en | 0 | printed | no | JDPC training form |
| 15 | 314 | en | 0 | printed | no | Seeds Ordinance Form of Order |
| 16 | 435 | bn | 0 | printed | no | Cantonment road-cutting permit |
| 17 | 493 | en | 0 | printed | no | BTRC ISP licence application |
| 18 | 601 | bn | 1 | printed | no | blank travel table, scan |
| 19 | 614 | bn | 0 | printed | no | GPF advance application |
| 20 | 880 | en | 1 | printed | no | Associate membership, PART-B |

**Counts: printed 19, mixed 1, handwritten 0. Filled 0, unfilled 20.**

The single "mixed" (#10) is mixed only in the weak sense that a pre-printed page carries one handwritten signature; no *field value* is handwritten there. If you require handwriting in an annotated value region to count, then it is **printed 20, mixed 0, handwritten 0**.

**Am I unsure about any of this?** No — not about printed-vs-handwritten, and not about the pages being blank. Both were read directly off the images at native resolution. What I am *not* claiming is that these 20 pages are representative of the DLA pool, which I did not sample (see below).

### Why the gold values exist even though the pages are blank — verified, not assumed

This looked contradictory (form 19 is visually blank yet carries 20 non-empty gold values), so I tested it rather than guessing. **Method:** for six of the value-richest forms, crop the `key_bbox_pixel` region (green outline) directly above the `value_bbox_pixel` region (red outline) at native resolution.

- **The key crops contain exactly the printed `key_text` from the JSON** — `নাম`, `পিতার নাম`, `মাতার নাম`, `জন্ম তারিখ`, `Date Received`, `Application No`, `Membership No.`, `Name of Upazila`, `Total Union (nos)`. This proves the bboxes are correctly placed and correctly scaled as absolute pixels; the coordinates are not broken.
- **The value crops are empty** — dotted leader lines (forms 19, 85, 880), blank ruled cells (form 103), or empty yellow-shaded table cells (form 934). No glyphs, printed or handwritten.

So the bboxes are sound and the values genuinely are not on the page. The gold strings are **annotator-authored synthetic content marking where a value *would* go**. Three independent lines of evidence corroborate this:

1. **Content that cannot be transcription.** Form 32's gold email is `arif.rahman@gmail,com` (a typed comma-for-dot slip); form 493's golds are `ad@da.com`, `affa.com`, `asd@das.com`, `1//A Banani, Dhaka` (keyboard-mash test data); form 52 uses `Rahim`/`Karim` as both candidate and father name; form 190's gold is the literal template string `XXXXRCYYYYMMDD########`.
2. **Anachronism.** Form 32's gold `Date` is `05/05/2026` and form 35's sample mark is `FA-2026-001` — dates in the annotation year, on forms whose scans predate them.
3. **Duplicated box geometry.** Value boxes frequently share the key box's exact width and height (see §2), which is what you get from copying a box, not from fitting one to real ink.

### A dataset-wide ink measurement — used to find counter-examples, not to prove the claim

I measured the fraction of pixels darker than 160 inside every key box and every value box across all 1,926 usable pairs:

| Region | mean | p10 | median | p90 |
|---|---|---|---|---|
| KEY | 0.1163 | 0.0593 | 0.1144 | 0.1752 |
| VALUE | 0.0224 | 0.0000 | 0.0198 | 0.0455 |

**91.4% of value boxes have ink < 0.05, versus 7.0% of key boxes**; 36.8% of value boxes are essentially pure white (< 0.002). Value regions carry roughly a fifth the ink of key regions.

**The metric is confounded and I am not resting the finding on it:** it counts dotted leader lines, table borders and background shading as "ink". It ranks form 19 as "20/20 value boxes inked" when I have visually confirmed those boxes hold nothing but dotted leaders, and form 934 as the *most* inked when its value cells are empty yellow-shaded table cells. So instead of generalising from it, I used it only to *locate* the boxes most likely to falsify the finding — see next.

### The falsification test: cropping the highest-ink value boxes in the whole dataset

The distribution above has a long right tail (max 0.2359, comparable to the KEY p90 of 0.1752). If any value box anywhere contains a real filled entry, it is in that tail. So I ranked **all 1,926 individual value boxes** by ink fraction — not per-form counts, which is a different and misleading ordering — and cropped the **top 15** at native resolution.

**Result: none of the 15 contains a filled-in value.** They split into exactly two kinds:

1. **Empty structured cells.** The single highest-ink box in the dataset (#1, form 898, `Date of Birth` → gold `16/12/1989`, ink 0.2359) is an **empty date-entry grid** — a row of ruled boxes with two blue-shaded cells. The ink is the grid, not a date.
2. **Printed template sub-labels** (13 of 15). The gold string is a nested key printed on the form: form 103 `৮. ঠিকানা:` → `জেলা:`; `ঘ) খামার/প্রতিষ্ঠানের অবস্থান:` → `উপজেলা:` / `ইউনিয়ন:`; form 204 → `Processor:` / `RAM:`; form 85 → `ডাকঘর`; form 112 → `(ক) রেজিঃ নং`; form 138 → printed body prose (`জ্ঞাত করা যাইতেছে যে, আপনার নিকট`). Form 29 is the clearest case: `key_text` and `value_name` are **the identical string** `Chemical Name`.

So there **is** a third category of KIE record in which `value_name` is genuinely present in the pixels — but what is present is the **printed form template**, a key recorded in the value slot, not data anyone filled in. **The highest-ink value regions in the entire dataset are all non-entry artefacts.** That makes the finding dataset-wide rather than six anecdotes, and it also means the grounded subset is grounded on the wrong thing (see §7).

### Cross-checking against DLA's `form_type` — and why that label cannot be trusted

DLA records a `form_type` per form, including `Handwritten (filled by hand and scanned)`. KIE has no such field, but the 108 pages that overlap by `source_image_paths` let me borrow it. Joining:

| DLA `form_type` for the KIE page | Pages |
|---|---|
| no DLA match | 132 |
| `Digital (pure)` | 49 |
| `Printed (digitally filled, printed, then scanned)` | 34 |
| `None` | 23 |
| `Handwritten (filled by hand and scanned)` | **2** |

That looks alarming — 36 of the 108 matched pages carry a label implying a *filled* document, including 2 handwritten. **I checked those 2 directly and the label is wrong.** Both are form 216 (pages 0 and 1). Page 0 was already in my random sample (#13) and is blank; I then opened page 1, which is also a blank printed form — the faint grey marks are bleed-through from the reverse side, not handwriting.

Crucially, **the KIE and DLA files for a matched page are byte-identical** — I md5-compared them for forms 7, 84, 138, 208 and 216 and every pair matched exactly. So there is no second, filled rendition hiding in the DLA pool that KIE lacks; there is one image per source, and for form 216 that one image is blank. **`form_type` therefore describes something other than the state of the released page** — plausibly the original document's provenance class — and **must not be used to locate filled forms.** This also retires my earlier assumption that filled Bangla forms might be sitting in DLA: for the overlapping 45% they demonstrably are not.

### Scope limits on this finding

- **The 132 KIE pages with no DLA match, and the DLA-only images, remain unsampled by eye.** The byte-identity result means the 108 overlapping pages are fully covered by the KIE evidence above; the remainder is not.
- 20 of 240 pages is an 8% eyeball sample. But it is now backed by a whole-population tail check (top-15 ink boxes) that specifically hunted for counter-examples and found none, so "KIE pages are blank templates" is on much firmer ground than the sample size alone suggests. I still have not opened all 240 pages, and I am not claiming zero filled pages exist — only that none survived a targeted search for them.

---

## 5. Numeral systems in the gold values

Computed over `bafco_kie/all_annotations.json` only (never summing the language splits). Bengali digits = U+09E6–U+09EF; Western digits = ASCII 0–9.

### Per key–value pair

| Bucket | All 2,309 records | Non-empty values only (1,928) |
|---|---|---|
| Bengali digits only | 498 | 498 |
| Western digits only | 361 | 361 |
| **Both in the same value** | **0** | **0** |
| Neither | 1,450 | 1,069 |

**381 of the 2,309 records have an empty/whitespace `value_name`** and all of them land in the "neither" bucket — which is why the two columns differ. The non-empty column is the meaningful one. (2 records also have empty `key_text`; no record has both empty.)

**Zero values mix the two numeral systems within a single string.** This is a clean, absolute result, and it is the single most consequential number here for Paper 1: **BaFCo contains no intra-value numeral-mixing at all.** I also scanned for Arabic-Indic (U+0660–0669), Extended Arabic-Indic (U+06F0–06F9) and Devanagari (U+0966–096F) digits — **none found**, so this is genuinely a two-system dataset and not a partial check.

### Per form

| | Forms |
|---|---|
| Contain **both** numeral systems somewhere in their gold values | **6** |
| Bengali digits only | 79 |
| Western digits only | 60 |
| No digits at all | 11 |
| **Total** | **156** |

Split by language:

| Language | Forms | Both | Bengali only | Western only | No digits |
|---|---|---|---|---|---|
| bn | 83 | 5 | 74 | 0 | 4 |
| en | 73 | 1 | 5 | 60 | 7 |

**Why 6 forms are "both" when 0 values are:** these two numbers are consistent, and the reason is worth stating because it looks contradictory. Since no single value mixes systems, the only way a form qualifies is by holding **separate** values in different systems — e.g. one field written in Bengali digits and another in Western digits on the same form. There is no third path.

Numeral system tracks the form's language almost perfectly: no Bangla form uses Western digits exclusively, and only 5 English forms use Bengali digits exclusively. **Only 6 of 156 forms (3.8%) mix numeral systems at document level, and none at value level.** For a study whose manipulation is Bengali-vs-Latin script and whose stratification is the numeral system, BaFCo offers a near-zero mixed-numeral stratum.

---

## 6. Licence and terms of use

**There is no `LICENSE` or `LICENSE.txt` file in the download.** The only licence statements are in `data/bafco/README.md`, quoted verbatim:

From the YAML frontmatter (line 2):

```yaml
license: cc-by-nc-4.0
```

From the body (final line of the file):

> ## License
>
> Code: MIT, Dataset: CC-BY-NC-4.0.

Also quoted, on provenance:

> BaFCo curates **200 complex multi-page government forms** across 316 pages and 15 domains.

**What this permits.**

- **Research use: permitted.** CC-BY-NC-4.0 explicitly allows use, adaptation and analysis for non-commercial purposes, which covers academic research and the Paper 1 benchmark.
- **Redistribution: permitted, with conditions** — attribution to the creators, a link to the licence, an indication of any changes made, and the redistribution must remain non-commercial. Derived files (e.g. a converted `content_list` corpus) are adaptations and inherit the same NC obligation.
- **Commercial use: NOT permitted.** This is a hard constraint worth flagging for this project specifically: **MarkFeed is a product.** BaFCo may be used to *evaluate* it in a research context, but BaFCo data must not be shipped inside MarkFeed, bundled with it, or used in any revenue-generating capacity. Keep BaFCo-derived artefacts out of any product build.
- The `release_loader.py` adapter is MIT and may be reused freely, including commercially.

**Caveats I cannot resolve from the download.** These are real Bangladeshi government forms scraped from public sources; the upstream licence is the curators' declaration, and I have not verified they held redistribution rights over every source document. I also did not check for personal data — but since §4 establishes the pages are blank and the values are synthetic, the PII exposure here appears to be nil, which is a genuine advantage of this dataset.

---

## 7. Mappability onto `paper1_contentlist_schema.md`

Target: `extractions[]` in `research/Docs/paper1_contentlist_schema.md` (schema_version 0.2). Verdict field by field.

### Supplied directly (needs only renaming / restructuring)

| Our field | BaFCo KIE source | Notes |
|---|---|---|
| `field_name` | `key_text` | Raw printed surface string, unnormalised (`'০১। গাড়ীর রেজিস্ট্রেশন নং'`, `"Father's Name"`), sometimes with embedded `\n`. Usable as-is; not a canonical field name. |
| `gold_value` | `value_name` | Present for 1,926 records — **but see the blocking caveat below.** |
| `document.doc_id` | `f"bafco_kie_{id}_p{page}"` | Composable from `id` + `page`. |
| `document.image.path` | `local_images[page]` | Resolves directly. |
| `document.image.width/height` | — | Not in the JSON, but readable from the JPEG in one line. Trivial. |
| `document.languages` | `language` | `"bn"` / `"en"`, form-level. |

### Needs deriving (mechanical, deterministic, no new judgement)

| Our field | How | Cost |
|---|---|---|
| `extractions[].script` | Run the **existing** `research/contentlist_producer.py::classify_token` Unicode-range classifier over `value_name`. **Do not write a second classifier** — schema v0.2 already fixed this rule and a divergent one would silently break the numeral stratification. | Low |
| `numeral_system` | Same classifier (`bengali`/`western`/`mixed`/`none`). §5 pre-computes the distribution: 498 bengali, 361 western, 0 mixed, 1,069 none. | Low |
| `reads[].value_bbox` | Convert `value_bbox_pixel` `{x,y,width,height}` → our `[x0,y0,x1,y1]` as `[x, y, x+width, y+height]`. Verified as absolute pixels with correct scaling (§4). **But these boxes are frequently the key box duplicated and translated (identical w/h), so they are slot markers, not tight value bounds.** Anything measuring bbox geometry or local image quality at the value region will be measuring an approximate rectangle over blank paper. | Low to compute, **low fidelity** |
| key bbox | `key_bbox_pixel`, same conversion. **These are accurate and tight** — verified by cropping (§4). Better grounded than the value boxes. | Low |
| `document.corpus` / `role` / `condition` | Ours to assign (`bafco`, source/target, condition label). Not BaFCo's job. | Low |
| `document.image.capture_meta.source` | Inferable per-page (scan vs digital render) but only by eye or a heuristic; **`dpi` must be `null`** — §3 shows no image carries DPI metadata. Do not invent 300. | Medium, partly unavailable |

### Missing entirely

| Our field | Status |
|---|---|
| **`extractions[].field_type`** | **Missing.** KIE's only type vocabulary is `Key`/`Value` role markers (§2), which carry no semantic field type, and they are noisy (220 + 58 mislabelled, 392 null). The 26 DLA labels do **not** rescue this: they are structural (`Form Key`, `Table Col Value`, `Signature Val`), not semantic — none distinguishes a date from an amount. A DLA join is possible in principle for the **108 of 240 KIE pages (45%)** that overlap by `source_image_paths`, but it would only add layout roles, still not `field_type`. **`field_type` must be derived by us** — by rule/regex over `key_text` + `value_name`, or by hand-labelling — and that is a real annotation task with its own error rate, not a mapping. |
| `ocr.tokens[]` (text, bbox, `ocr_confidence`, `recognition_score`, `detection_score`, reading order) | Missing. BaFCo ships no OCR layer whatsoever. We must generate it by running MarkFeed over the images — which is fine and is exactly the parser-diversity axis, but it is work, not a mapping. |
| `is_correct`, `label_source` | Missing (expected — these are produced by our labelling protocol). |
| `reads[]` — `extracted_value`, `token_logprobs`, `token_entropies`, `verbalized_confidence`, `attended_region`, `field_ocr_token_ids` | Missing (expected — these come from our LLM runs). |
| `samples` | Missing (expected). |
| `template_id` | Missing. Loosely approximable from the DLA `domain` or the source filename slug, but there is no template identifier and KIE has no `domain` field at all. |
| `difficulty_rating`, `form_state`, `form_type` | Present in **DLA only** — unavailable for 55% of KIE pages even after the `source_image_paths` join. |

### The blocking caveat on `gold_value`

Mechanically, yes: `extractions[]` can be populated, and 1,926 records with `field_name` + `gold_value` + key/value bboxes + derivable script is a real, non-trivial resource. **But `gold_value` here is not visually grounded** (§4). The value does not exist in the pixels. Consequences for Paper 1 as designed:

- **`is_correct` cannot be established by reading the page.** No OCR engine and no VLM can produce `আলভী সরকার` from form 19, because it is not there. Every extraction would score as wrong, and the correctness label would measure nothing.
- **Every trust signal anchored to the value region is measuring blank paper.** TD 3.1.1 (OCR confidence over the field span) has no tokens to aggregate; TD 3.1.4 (Laplacian sharpness at the value region) measures a dotted line; `field_ocr_token_ids` has nothing to map to.
- **The numeral stratification is empty anyway** — 0 values mix numeral systems, and 6 of 156 forms mix at document level (§5).

**One partial exception, and it does not help.** §4's tail check found a real subset of records where `value_name` *is* physically on the page — but only because the annotator recorded a **printed nested sub-label** in the value slot (`৮. ঠিকানা:` → `জেলা:`, `Chemical Name` → `Chemical Name`). Those pairs are visually grounded and would survive an OCR check, but they are **key→key pairs, not key→data pairs**: extracting them tests nothing about information extraction, and mixing them into `extractions[]` would silently inflate apparent accuracy. If BaFCo KIE is used at all, these need identifying and separating — a `value_name == key_text`-style filter catches the blatant cases but not `৮. ঠিকানা:` → `জেলা:`. **I have not counted how many records fall in this category**; the top-15 tail is not a basis for extrapolating a rate.

**What BaFCo *is* good for, honestly.** (a) The **DLA subset** is a strong, genuinely manual layout resource — 20,282 hand-drawn boxes over 26 categories with 10,286 relations, on real Bangla government forms; that is directly useful for benchmarking MarkFeed's layout stage and needs no gold text. (b) The **`key_text` + `key_bbox_pixel`** pairs *are* visually grounded and verified accurate (§4) — 2,308 real Bengali/English printed strings with tight boxes, which is a usable **OCR accuracy** benchmark for the key side. (c) The images are a realistic Bangla form corpus for OCR stress-testing. What it cannot do is supply a read-off-the-page `gold_value` for a KIE trust-calibration study.

**Recommendation (flagging, not deciding).** Treat BaFCo as a **layout + key-text OCR benchmark**, not as the KIE gold source for Paper 1. If a Bangla KIE gold set with grounded values is required, either (i) render the synthetic values into the blank templates ourselves — which makes them grounded and gives exact ground truth, but produces synthetic documents, changing the ecological claim; or (ii) find/build a corpus of genuinely filled Bangla forms. Both are decisions for you, not for this audit.

---

## 8. Honest unknowns

1. **Whether *all* 240 KIE pages are blank, or only those I checked.** I opened 20 at random and separately cropped the 15 highest-ink value boxes in the whole dataset — a targeted hunt for counter-examples that found none. That is much stronger than an 8% sample, but it is still not exhaustive: a filled page whose value boxes happen to fall below the top-15 ink threshold would have been missed. A glyph-detection pass (connected components inside value boxes, discounting dotted leaders and rules) would settle it definitively; I did not run one.
2. **How many KIE records are "printed sub-label" pairs rather than synthetic fill-ins.** §4/§7 establish the category exists and §7 explains why it matters, but I only observed it in the top-15 ink tail. **I did not count it**, and the rate could be anywhere from a handful to a substantial minority. This is the number needed to decide whether any grounded subset of BaFCo KIE is salvageable, and it is the highest-value follow-up.
3. **The DLA-only images (the 361 not shared with KIE) are unsampled by eye.** The 108 shared pages are settled — the files are byte-identical to their KIE counterparts, so §4's evidence covers them. The rest is unexamined. Note this is now a weaker lead than it looked: `form_type` proved unreliable (below), so it cannot be used to target the search.
4. **What DLA's `form_type` actually describes.** It labels form 216 `Handwritten (filled by hand and scanned)` when both its pages are demonstrably blank, and the KIE/DLA files are byte-identical so no filled rendition exists. My guess is that it classifies the *source document's provenance* rather than the released render, but that is a guess. Until it is understood, treat all `form_type` counts in this audit as descriptive of the metadata, not of the pixels.
5. **I have not read the paper.** Everything attributed to "the paper" here comes from the bundled `README.md` and its arXiv link. The paper may state the synthetic-value design openly, in which case §4 is a documented property rather than a discovery. **Read arXiv:2607.05614 before citing this audit's interpretation** — I may be reporting an intended design as though it were a defect.
6. **The DLA count discrepancy is unexplained** (273 released forms vs 200 claimed; 20,282 boxes vs 16,382). I tested the obvious filter and it does not work: excluding `skip_non_form` ∪ `form_type: None` leaves 188, not 200 (§1). Some other selection rule is in play.
7. **Why 392 records have `value_type: None` and 381 have empty `value_name`.** Whether these are annotation drop-outs, deliberately-unfilled fields, or a pipeline bug is unknown. The upstream README only says "downstream eval drops them".
8. **The `key_type`/`value_type` role inversions** (220 keys typed `Value`, 58 values typed `Key`) — annotation noise or meaningful, I cannot tell. Since neither carries semantic type, it may not matter. It may be the same phenomenon as the "printed sub-label" category in unknown 2.
9. **Provenance and rights of the underlying government forms.** Unverified beyond the curators' CC-BY-NC-4.0 declaration.
10. **Whether the synthetic gold values were LLM-generated.** Their fluency and the anachronistic 2026 dates hint at it, but this is speculation and I have no evidence either way. It would matter if we used BaFCo values as reference text.
11. **True capture DPI.** Unrecoverable — absent from every image (§3). The 300-DPI reading is geometric inference from page dimensions, not metadata, and I do not know why the metadata is missing.
12. **Whether the same gold value recurring across forms is systematic.** The verbatim record in §2 (form 2) has gold `আলভী সরকার`, and form 19 carries the identical name — I noticed this incidentally and did not check for wider reuse of a synthetic-persona pool. Note I never opened form 2's page; §2 quotes its JSON only, and its blankness is not among my verified claims.

---

*Audit performed read-only. No file under `data/bafco/` was created, modified, moved, or deleted; all scratch outputs were written to the session scratchpad.*

---

## 9. Appendix — Bangla OCR readability pilot (Phase-2 feasibility check)

*Added 2026-07-28. Produced by `research/bangla_sanity_check.py`.*

> **Study type: DESCRIPTIVE FEASIBILITY PILOT / preregistered Phase-2 sanity check.**
> This establishes feasibility and power parameters only. It is **not hypothesis
> testing**: no calibration maps, no transfer analysis, no per-signal AUC or ECE, no
> task-dependent vs task-independent comparison, and **no plain-vs-hybrid winner is
> claimed**. The two configs are reported side by side as raw descriptive numbers.

> Sections 1–8 above are the original read-only dataset audit (2026-07-28) and are
> unchanged; this appendix is new work appended on the date shown.

**Why the key side.** BaFCo's value regions are blank (§4), so there is nothing to read
there. `key_text` + `key_bbox_pixel` were verified visually grounded and tight (§4),
so readability is measured on keys.

**Method (no tuning, no retries, no extra preprocessing).**

- Pipeline: MarkFeed's image path mirrored from `converters/image_converter.py` (`_load_image` → `preprocess.enhance` → OCR), lang `ben+eng`, both configs.
  `convert_image` does not plumb the research-dump `collect_tokens` flag, so the two OCR
  functions are called directly (the precedent set by `research/dump_raw.py`); **no
  converter was modified**. The hybrid arm does *not* apply `convert_image`'s
  fallback-to-plain, so hybrid failures stay visible.
- **No DPI assumed** — BaFCo carries none (§3). Images passed at native resolution; the exact pixel dimensions used are recorded per page.
- Matching: OCR tokens with IoU > 0.3 against the gold key box, or whose centre falls inside it. Both sides converted to `[x0,y0,x1,y1]` with the existing `contentlist_producer._bbox_xywh_to_xyxy` (token boxes are xywh — mixing formats would have produced near-zero matches and read as OCR failure).
- `script` / `numeral_system` from the existing `contentlist_producer.classify_token` (no second classifier written).
- Normalised match = NFC + strip whitespace (BaFCo `key_text` contains embedded `\n`) + strip Unicode punctuation. **No case folding** — a deliberate choice, since folding would flatter the Latin numbers.
- CER over NFC-normalised strings, whitespace collapsed, gold-length denominator. Keys matching **zero** tokens are excluded from the CER mean and counted separately, so CER is not silently inflated by misses.
- Each (page × config) ran in its own subprocess (PaddleOCR can segfault, CLAUDE.md); crashes are recorded as rows.

- **Deskew check.** `preprocess.enhance` may rotate up to 15°, which would misalign tokens against unrotated gold boxes. Measured per page: non-zero on 1 of 15 page(s): {'85p0': -0.5}. For those pages the same affine transform was applied to the gold box corners (axis-aligned bbox of the rotated quadrilateral), which inflates those boxes slightly.

**Sample.** 15 pages, stratified 8 bn + 7 en, preferring pages whose **key** text contains Bengali digits.
Usable pages in BaFCo KIE (≥1 annotated key with a bbox): 186; of those, 60 have ≥1 Bengali-digit key.
*deterministic (not random): within each language stratum, rank pages by (number of keys containing Bengali digits DESC, total annotated keys DESC, form_id ASC, page ASC) and take the top N. Preferring Bengali-digit keys is required by the task, which makes this a purposive not a random sample — so these pages are NOT representative of BaFCo as a whole.*

| form_id | lang | page | annotated keys | keys w/ Bengali digits | image px |
|---|---|---|---|---|---|
| 16 | bn | 0 | 48 | 22 | 2550×3301 |
| 85 | bn | 0 | 30 | 20 | 2491×3508 |
| 601 | bn | 0 | 16 | 16 | 2550×3513 |
| 155 | bn | 0 | 20 | 13 | 2480×3509 |
| 426 | bn | 0 | 15 | 12 | 2481×3508 |
| 16 | bn | 1 | 57 | 11 | 2550×3301 |
| 110 | bn | 0 | 45 | 11 | 4200×2550 |
| 304 | bn | 0 | 13 | 11 | 2481×3508 |
| 90 | en | 0 | 18 | 3 | 2481×3508 |
| 42 | en | 0 | 9 | 1 | 2550×3301 |
| 934 | en | 0 | 62 | 0 | 3301×2550 |
| 190 | en | 0 | 40 | 0 | 2481×3510 |
| 892 | en | 0 | 38 | 0 | 2550×4200 |
| 22 | en | 0 | 34 | 0 | 2481×3509 |
| 292 | en | 0 | 22 | 0 | 2480×3509 |

### A confound found during the probe, and how it is handled

On the probe page, half the gold key boxes matched no OCR token — yet an overlay of token boxes showed Tesseract had read the page densely and well (293 tokens, mean confidence 88.6). Measuring the ink inside each gold box showed the misses split into two genuinely different causes, in roughly equal numbers:

1. **the gold box is blank paper** — nothing was ever there to read; or
2. **the box contains ink but OCR missed it** — a genuine recognition failure.

Merging them would report OCR failure where the real cause is annotation placement. Every key therefore also records the ink fraction inside its gold box (same >160 threshold as §4), and the two causes are reported separately. This is a diagnostic covariate, not tuning — no threshold was adjusted to improve any number.

- Gold key boxes that are **blank paper**: 84 of 467 (18.0%) across the sampled pages.
- **This qualifies audit §4.** That section verified key boxes as tight and containing exactly the printed `key_text` on 6 forms. Across these 15 pages a material share of `key_bbox_pixel` boxes instead fall on blank paper. §4's claim holds for the forms it checked but **does not generalise to all of BaFCo** — key-box quality is uneven, and any downstream use should filter on box ink rather than trusting every box.
- The remaining zero-token keys have ink in the box but produced no overlapping token: a genuine recognition miss. Those are counted in the 'true miss' column and are the honest readability signal.

### Results — match rate and CER by (config) × (language) × (numeral system)

All-keys columns use every annotated key as denominator. The **inked-only** columns restrict to keys whose gold box actually contains ink — i.e. the readability of what is genuinely on the page. Both are given; neither is 'the' answer.

| config | lang | numeral | keys | exact | norm. | inked keys | exact (inked) | norm. (inked) | zero-tok: blank box | zero-tok: inked² | median CER¹ | mean CER¹ | CER≤0.3 | mean conf |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hybrid | bn | bengali | 116 | 0.9% | 9.5% | 81 | 1.2% | 13.6% | 20 | 3 | 0.971 | 2.366 (93) | 29 | 77.5637 |
| hybrid | bn | none | 128 | 16.4% | 32.8% | 105 | 20.0% | 40.0% | 15 | 20 | 0.182 | 1.616 (93) | 50 | 69.6275 |
| hybrid | en | bengali | 4 | 0.0% | 0.0% | 1 | 0.0% | 0.0% | 3 | 0 | 0.989 | 0.989 (1) | 0 | 0.0 |
| hybrid | en | none | 194 | 10.3% | 16.0% | 187 | 10.7% | 16.6% | 6 | 42 | 1.040 | 1.309 (146) | 39 | 88.1418 |
| hybrid | en | western | 25 | 4.0% | 4.0% | 9 | 11.1% | 11.1% | 14 | 7 | 0.583 | 1.917 (4) | 2 | 58.75 |
| plain | bn | bengali | 116 | 7.8% | 26.7% | 81 | 11.1% | 38.3% | 26 | 5 | 0.158 | 1.291 (85) | 58 | 78.7895 |
| plain | bn | none | 128 | 15.6% | 29.7% | 105 | 19.1% | 36.2% | 15 | 31 | 0.168 | 1.521 (82) | 47 | 67.2111 |
| plain | en | bengali | 4 | 0.0% | 0.0% | 1 | 0.0% | 0.0% | 3 | 0 | 0.989 | 0.989 (1) | 0 | 0.0 |
| plain | en | none | 194 | 17.5% | 25.8% | 187 | 18.2% | 26.7% | 6 | 30 | 0.365 | 0.775 (158) | 73 | 86.6116 |
| plain | en | western | 25 | 4.0% | 4.0% | 9 | 11.1% | 11.1% | 14 | 7 | 0.583 | 1.917 (4) | 2 | 58.75 |

¹ CER computed only over keys that matched ≥1 token; the count in brackets is the number entering the mean. **Read the median, not the mean** — see the caveat below.
² "zero-tok: inked" = the gold box contains ink but no OCR token matched. For the **hybrid** arm this is *not* a recognition-failure count — see the next section.

### Why the mean CER is not the headline number

Mean CER exceeds 1.0 in most cells, which would naively read as "the OCR output is worse than empty". It is an artefact of the prescribed match rule, not a recognition result, and it is driven by a small number of pathological pairs. Real examples from the plain arm:

| gold key | OCR text captured in the box | CER |
|---|---|---|
| `ভ্রমন` | `------------------------------------` | 16.4 |
| `২` | `ঃ..............` | 15.0 |
| `৫` | `8..........` | 11.0 |

BaFCo forms are full of **dotted leader lines**, which Tesseract reads as long runs of `.` or `-`. When a short gold key (often a single Bengali digit) sits in a box that also covers part of a leader, the captured string is an order of magnitude longer than the gold, and CER — whose denominator is the gold length — explodes. A handful of such keys dominates the arithmetic mean.

The distribution is far more informative: **180 of 330 matched keys in the plain arm have CER ≤ 0.30**, i.e. the majority of keys that matched anything were read reasonably. Median CER per cell is given above for this reason. No threshold or rule was changed to improve these numbers — the match rule is exactly the one specified (IoU > 0.3 or centre-inside); this is a description of what that rule produces on this data.

### Per-key OCR confidence distribution

| config | n keys | min | p10 | median | p90 | max | mean |
|---|---|---|---|---|---|---|---|
| plain | 330 | 0.0 | 29.5 | 92.5 | 96.0 | 96.25 | 79.1759 |
| hybrid | 337 | 0.0 | 34.0 | 92.0 | 96.0 | 96.0 | 79.5029 |

### Failures, crashes and zero-token pages

- No crashes: all (page × config) runs completed.
- No page produced zero tokens overall.
- Keys matching zero OCR tokens: 137 (plain), 130 (hybrid).

### A hybrid-arm artefact that was found here and then fixed in the converter

The **first** run of this pilot showed the hybrid arm collapsing on table-heavy pages (form 934: 46 tokens vs plain's 239). An earlier draft blamed "PaddleOCR dropping regions". **That was wrong.** The real cause was in `layout_ocr.process_page_image`: when a table region was parsed successfully the Markdown grid was appended and `_emit` was never called, so **the region emitted no per-word tokens at all**. Every gold key inside a table therefore had ink in its box, matched zero tokens, and was being mislabelled a recognition failure.

Confirmed by asking which region labels actually produced tokens on form 934: `text` 39, `paragraph_title` 7, and **nothing from any table region** despite `table_count = 3`.

**This has since been fixed** (`converters/layout_ocr.py`): in research-dump mode only, table regions are additionally OCR'd word-by-word purely to populate the token layer. The markdown still uses the parsed table, `counts` is unchanged, and those words are kept out of the confidence pool, so `converted.md` and `result.json` are byte-identical with the flag off — verified by an OFF-diff over 5 pages × 2 configs. **The numbers in this appendix are from a re-run after that fix.** Effect:

| page | tables | hybrid tokens before → after | zero-token inked keys before → after |
|---|---|---|---|
| 934 (en) | 3 | 46 → **367** | 62 → **8** |
| 90 (en) | 1 | 28 → **253** | 15 → **0** |
| 892 (en) | 1 | 55 → **192** | 24 → **6** |
| 304 (bn) | 1 | 109 → **211** | 11 → **0** |
| 292 (en) | 2 | 79 → **114** | 11 → **4** |
| 22 (en) | 1 | 363 → **378** | 2 → **0** |
| 42 (en) | 1 | 75 → **168** | 0 → **0** |
| 190 (en) | 1 | 85 → **98** | 33 → **31** |

Across the whole hybrid arm, keys matching ≥1 token rose **228 → 337** and zero-token keys fell **239 → 130**. Fields inside tables now carry token-level confidence and bbox, which was the point.

**Form 190 is the one page the fix did not help** (33 → 31 zero-token inked keys). Its table apparently is not being detected as a table region at all, so it is a different problem from the one fixed here. Not diagnosed — flagged.

Hybrid token coordinates were separately verified as correctly translated to full-page space (`'Form'` at x=1313, y=360 on a 3301×2550 page), so the pre-fix zeros were genuinely "no tokens produced", not "tokens at wrong coordinates".

**Residual caveat:** figure/diagram regions still emit no tokens (they hold no field text). And the remaining hybrid `zero-tok: inked` counts are now a mix of genuine misses and any region type that still produces nothing — this pilot does not separate those, because `process_page_image` does not return the geometry of non-token-producing regions.

### Power parameter: two of the four design cells barely exist in BaFCo

This is the pilot's most consequential output, and it is a property of the **corpus**, not of the sample. Counting every annotated key with a bbox across all 156 forms / 186 usable pages, by (form language × key numeral system):

| language | numeral system | keys (whole corpus) | pages |
|---|---|---|---|
| bn | bengali | **388** | 58 |
| bn | none | **929** | 87 |
| bn | western | **3** | 2 |
| en | bengali | **4** | 2 |
| en | none | **742** | 80 |
| en | western | **240** | 44 |

Total annotated keys: 2306.

The off-diagonal cells are effectively empty **dataset-wide**:

- `en × bengali` = **4 keys total** (on 2 pages). The pilot's n=4 is not a small sample — it is the entire population. Both pages were selected, so no larger sample is possible.
- `bn × western` = **3 keys total** (on 2 pages), which is why that row does not even appear in the results table above.
- `mixed` numerals = **0 keys**, consistent with §5's finding of zero intra-value numeral mixing on the value side.

**Consequence for Paper 1, stated plainly:** in BaFCo the numeral system is almost perfectly collinear with form language — Bangla forms use Bengali digits, English forms use Western digits, and the crossed cells are 4 and 3 keys respectively. **A script × numeral-system factorial cannot be powered from this corpus at any sample size.** Isolating a numeral-system effect from a language effect requires a different or additional corpus. That is a feasibility finding, which is what this pilot was for.


### What this pilot does and does not establish

**Establishes (feasibility):** the plumbing works end to end — BaFCo pages can be driven through both MarkFeed configs at native resolution with per-token output, and OCR tokens can be matched to gold key boxes in a verified-shared coordinate space (both arms). Per-key confidence, token counts, script and numeral system are all recoverable. That was the question, and the answer is yes.

**Establishes (power):** the script × numeral-system factorial **cannot be run on BaFCo** — the crossed cells hold 4 and 3 keys corpus-wide. See the power-parameter section above. This is the finding most likely to change Paper 1's corpus plan.

**Does not establish:** any claim about Bangla-vs-Latin OCR quality, any config comparison, or any calibration property. Reasons, stated plainly:

- **The sample is purposive, not random** — pages were chosen to over-represent Bengali digits in keys, so these rates are not BaFCo-representative and must not be quoted as such.
- **The hybrid arm's zero-token counts are still not clean error rates.** The dominant artefact (table regions emitting nothing) was found by this pilot and fixed, and these numbers are post-fix — but the residual counts still mix genuine misses with any other region type that produces no tokens. Treat plain-vs-hybrid differences as leads, not as a recognition comparison.
- **The match rule is over-inclusive**, capturing leader-line tokens along with the key, which is what inflates mean CER. A tighter rule would give different numbers; surfacing that is this pilot's job, and it has.
- **18% of gold key boxes are blank paper**, so the all-keys columns understate readability by construction; the inked-only columns are the fairer view, and both are shown rather than picking one.
- **A `mean OCR confidence` of 0.0** (the `en × bengali` cells) is a real measured value from a single token Tesseract scored 0, not a missing value — `tokens_from_data` only discards `conf < 0`.
- **The `preprocess.enhance` caveat is now closed, not outstanding.** `enhance` swallows exceptions and returns its *input object* on failure but a new `Image` on success, so object identity is an exact discriminator. Every page now records `enhance_succeeded`, and all 15 report `True`. Form 85 (the only page with non-zero skew, −0.5°) is confirmed genuinely enhanced and rotated — not assumed. Its impact was also bounded by scoring it both ways: **identical either way** (26/30 matched, 6 exact, 12 normalised, and zero keys changed token count with the gold-box rotation disabled).
- **No significance testing, no effect sizes, no winner.**

Full per-key records, including every gold/OCR string pair: `research/bangla_sanity_check.json`.
