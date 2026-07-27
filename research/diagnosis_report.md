# MarkFeed — Research-Readiness Diagnosis Report

**Scope:** read-only audit. No code was modified. All paths are repo-relative
(`F:\Nayan_Home\Research\Research\paper1\Product_Tools\MarkFeed`). Line numbers refer
to the code as it stood at the time of this audit (2026-07-02, branch `research-paper1`).

---

## 1. Repo map — entry points, modules, document flow

**Entry points**
- `run.py` — launcher; starts `uvicorn server.main:app` on port 8800 and opens a browser.
- `server/main.py` — FastAPI app; all HTTP routes.
- `worker.py` — isolated per-job subprocess entry point (`python worker.py <job_dir>`); this is
  where actual conversion happens, one OS process per job.
- `convert.py` — standalone CLI that calls the same converters directly (not traced further
  here; same converter code as the server path).

**Flow of one document (PDF case, the OCR-relevant path):**
1. `POST /api/jobs` (`server/main.py:62-111`) — validates file extension, writes
   `job.json`/`input.<ext>`, calls `JobManager.create_job` (`server/jobs.py:47-81`), which
   enqueues the job id on an `asyncio.Queue`.
2. `JobManager.worker_loop` → `_run_job` (`server/jobs.py:167-212`) pops the queue and spawns
   `subprocess.Popen([sys.executable, "worker.py", job_dir])`. This isolation exists because
   the layout-OCR pipeline can segfault (see CLAUDE.md "known crash history"); a crash here
   only kills the subprocess.
3. `worker.py:main()` (`worker.py:80-281`) reads `job.json` and dispatches on `file_type`:
   - `"pdf"` → `converters.pdf_converter.convert_pdf` (`worker.py:114-192`)
   - image types → `converters.image_converter.convert_image` (`worker.py:193-229`)
   - `"docx"` → `converters.docx_converter.convert_docx` (`worker.py:230-236`)
   - `csv`/`xls`/`xlsx` → `converters.csv_excel_converter.convert_csv_excel` (`worker.py:237-244`)
4. Inside `convert_pdf` (`converters/pdf_converter.py:174-382`), **per page**:
   - `page.get_text()` (PyMuPDF) decides digital vs. scanned (`pdf_converter.py:291`,
     threshold `DIGITAL_TEXT_THRESHOLD = 20` chars, `pdf_converter.py:52`).
   - Digital page → `pymupdf4llm.to_markdown()` (`pdf_converter.py:292-294`), `source="digital"`.
   - Scanned page → rendered to a PIL image, optionally enhanced
     (`converters/preprocess.py:enhance`, `pdf_converter.py:313`), then either:
     - `use_layout=True` → `converters.layout_ocr.process_page_image` (`pdf_converter.py:317-327`),
       with a `try/except` fallback to plain Tesseract on any exception.
     - `use_layout=False` → `converters.confidence.ocr_with_confidence` (`pdf_converter.py:329-330`).
   - Each page produces a markdown chunk + a stats `row` (`pdf_converter.py:352-374`) and is
     checkpointed to `pages/<i>.md` + `pages/<i>.row.json` via `page_callback`
     (`worker.py:158-169`) — this powers resumable/live-compare, not a research schema.
5. `worker.py:246-267` writes `converted.md` (joined markdown) and `result.json`
   (all rows minus markdown, `+ label_col`).
6. `server/main.py` exposes the finished job via `/markdown`, `/stats`, `/chunks.json`
   (`converters/chunker.py:build_chunks`), `/preview`, `/compare`, `/download` (zip bundling
   `converted.md`, `images/`, `searchable.pdf`, `chunks.json`, `converted.html`,
   `confidence_report.md` — `server/main.py:460-513`).

**Non-PDF paths** (`docx_converter.py`, `csv_excel_converter.py`) never touch OCR — pure format
converters (mammoth/markdownify, pandas→Markdown table) with no confidence/bbox concept at all;
noted for completeness, not part of the OCR exposure audit.

---

## 2. OCR engines wired

Two engines, used in three configurations. **No PaddleOCR text recognizer is used anywhere** —
PaddleOCR contributes only `LayoutDetection` (a region/box detector), never `PPStructureV3`,
never PaddleOCR's own text-recognition model. All actual character recognition, in every
configuration, is Tesseract via `pytesseract`.

| Config | Trigger | Exact API calls |
|---|---|---|
| **Plain Tesseract** (whole page) | `use_layout=False`, or layout mode's exception fallback | `pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)` — `converters/confidence.py:25`. **Not** `image_to_string`; `image_to_data` is used specifically because it returns per-word `text`+`conf` (and, unused, `left/top/width/height`) in one pass (docstring, `confidence.py:1-10`). |
| **Hybrid layout** (region-aware) | `use_layout=True` | Region detection: `paddleocr.LayoutDetection(model_name="PP-DocLayout_plus-L", enable_mkldnn=False, cpu_threads=1)` (`layout_ocr.py:46-54`), called as `model.predict(np.array(img), threshold=0.3)` (`layout_ocr.py:87`). Per-region text: `pytesseract.image_to_data(...)` again, inside `_ocr()` (`layout_ocr.py:158`) — same API as the plain arm, just called once per cropped region instead of once per page. Tables: `img2table.document.Image(...).extract_tables(ocr=TesseractOCR(...), borderless_tables=True)` (`layout_ocr.py:190-204`), itself backed by Tesseract. |
| **Searchable-PDF text layer** (optional, `make_searchable`) | any mode | `pytesseract.image_to_pdf_or_hocr(embed, extension="pdf", lang=lang)` (`converters/searchable.py:29`) — a third, independent Tesseract call producing its own hidden text layer; not derived from the `image_to_data` results above. |

**Is PaddleOCR's recognition score kept?** N/A — there is no PaddleOCR recognition step. The
only Paddle output consumed is `LayoutDetection`'s per-region **detection** score
(`b.get("score")`, `layout_ocr.py:290`, used solely to rank/deduplicate overlapping boxes,
`_dedup`, `layout_ocr.py:287-297`) and `label`/`coordinate`. That detection score is discarded
after dedup — never propagated to output (see §3).

**`image_to_data` vs `image_to_string`:** confirmed `image_to_data` in both `confidence.py:25`
and `layout_ocr.py:158` — the richer call is used everywhere; the code just doesn't retain most
of what it returns (§3).

---

## 3. Exposure audit — the key question

Target structure: `research/Docs/paper1_contentlist_schema.md` §2-3 (a `document.ocr.tokens[]`
list with `text`/`bbox`/`ocr_confidence`/`recognition_score`/`script`, plus page/engine/reading
order). Below, each quantity is checked against what MarkFeed's code actually keeps through to
`result.json` / `converted.md` / the download bundle (the only durable outputs — nothing else
is a "final output").

| Quantity | Plain Tesseract | Hybrid layout | Verdict / line |
|---|---|---|---|
| **Text** (word/line) | Native-exposed | Native-exposed | Both write the recognized text straight into the markdown (`confidence.py:46-66`, `layout_ocr.py:175`). |
| **Per-word confidence** | Computed-but-discarded | Computed-but-discarded | `pytesseract.image_to_data` returns `data["conf"][i]` per word; both call sites read it (`confidence.py:36`, `layout_ocr.py:166`) **only** to (a) build a mean+low-count aggregate and (b) flag a word `<span class="lc">` in an HTML string for the verify view. The individual (word, confidence) pair is never written as a structured record anywhere — collapsed to `row["mean_conf"]`/`row["low_conf_count"]` at `pdf_converter.py:363-373` (plain/hybrid-partial) or discarded once the HTML span is built (`confidence.py:56-62`). Per-word values are recoverable only by re-parsing the `conf/<i>.json` HTML string, not as data. |
| **Per-word bounding box** | Computed-but-discarded (never even read) | Computed-but-discarded (read only for one internal fallback, still not persisted) | `image_to_data`'s dict also contains `data["left"]/["top"]/["width"]/["height"]` for every word. In `confidence.py:32-44` these keys are **never indexed at all** — the loop only reads `data["text"]`, `data["conf"]`, `data["block_num"]`, `data["par_num"]`, `data["line_num"]`. In `layout_ocr.py`'s main `_ocr()` (lines 158-176) they are likewise never indexed. The **only** place word-level x/y/w/h are read is `_ocr_table_grid` (`layout_ocr.py:216-221`), and there only to cluster words into a markdown table grid (`layout_ocr.py:225-266`) — the coordinates themselves are thrown away once the grid is built. **No word bbox ever reaches `result.json` or any exported file.** |
| **Region-level bounding box** (layout mode only: text/title/table/figure block boxes from `LayoutDetection`) | N/A | Computed-but-discarded | `b.get("coordinate")` (`layout_ocr.py:97-99`, `179-187`) is used to crop the region image and (`layout_ocr.py:300-307`) to compute a reading-order sort key — then dropped. Not written to `result.json`; not recoverable from the markdown output (the crop this bbox described isn't even saved for text regions, only for figure crops, and even those PNGs carry no coordinate metadata beyond a running figure counter, `layout_ocr.py:114-118`). |
| **Recognition score** (a score distinct from detection, e.g. per-character recognizer confidence) | Missing | Missing | Never computed. Tesseract's `conf` is the closest analog and is itself discarded as above; PaddleOCR's *recognizer* is never invoked (§2), so there is no separate recognition-vs-detection score anywhere in the pipeline. |
| **Page index** | Native-exposed | Native-exposed | `row["page"] = i` (`pdf_converter.py:352`), carried into `result.json["pages"]` and into `<!-- page N -->` markers in `converted.md` (`pdf_converter.py:349`), and into `chunks.json`'s `source_page` (`converters/chunker.py:96`, 1-based). |
| **Reading order** | N/A (whole page, one blob) | Computed-but-discarded | `_reading_order()` (`layout_ocr.py:300-307`) sorts detected regions top-to-bottom/left-to-right and that sort **order** governs the concatenation order of `md_parts` (`layout_ocr.py:137`) — so reading order is implicitly encoded as text sequence in the markdown, but no explicit per-block index/order field is ever stored. There is no way to recover "this text came from region 7 of 12" from the output; only "this text appears before that text." |
| **Engine tag** (which OCR engine/config produced this page/token) | Missing (as an explicit field) | Missing (as an explicit field) | No row ever gets an `"engine"` key. It is only *indirectly* reconstructable per page from `row["conf_scope"]` (`"full_page"` = plain Tesseract vs. `"text_regions"` = hybrid partial, `pdf_converter.py:277,323,330`) combined with `row["source"]` (`"digital"`/`"ocr"`/`"skipped"`) and the **job-level** (not per-page) `job.json["use_layout"]` flag. A digital page has no engine tag at all (correctly — no OCR ran) and is indistinguishable in `result.json` from a page that used a hypothetical third engine, since there is no explicit Paddle/Tesseract label either way. |
| **Script tag** (Bengali vs. Latin vs. numeral, per the schema's stratification field) | Missing | Missing | No script-detection code exists anywhere in `converters/`. `lang="ben+eng"` is a Tesseract *input* parameter (which trained models to run), not an output label per token — Tesseract's mixed-language output doesn't tag which language a given word matched. |
| **Aggregate page confidence (mean, low-count)** | Native-exposed | Native-exposed (partial-page only) | `row["mean_conf"]`, `row["low_conf_count"]`, `row["conf_scope"]` written at `pdf_converter.py:363-373`, persisted in `result.json`. For hybrid mode this is word-weighted **across all text regions on the page**, explicitly documented as excluding table/figure regions (`layout_ocr.py:73-81`) — i.e. even the aggregate is scoped to a subset of the page, and that scope is only recorded as the string `"text_regions"`, not as which regions. |
| **Highlighted low-confidence HTML** (visual, not structured) | Native-exposed (as markup) | Not produced (`html` field hardcoded to `""`, `layout_ocr.py:143`) | `conf/<i>.json` stores `{"mean","low","html"}` where `html` embeds `<span class="lc" title="NN% confidence">word</span>` per low-conf word (`confidence.py:56-62`; example below). This is presentation markup for the verify UI (`server/main.py:316-326`), not a machine-readable per-token record — extracting (word, conf) pairs back out would require re-parsing HTML, and only *low-confidence* words carry a score at all (high-confidence words are plain escaped text, `confidence.py:61`). |
| **Bbox / confidence for digital (non-OCR) pages** | Missing (by design — no OCR ran) | Missing (by design) | Digital pages go through `pymupdf4llm.to_markdown()` (`pdf_converter.py:292`), which has no confidence concept; PyMuPDF's own word-level bboxes (`page.get_text("words")`) are never called for this purpose. |

**One-line summary:** MarkFeed's OCR layer computes rich per-word signal (text + confidence +
implicit x/y/w/h from `pytesseract.image_to_data`, plus region boxes + reading order from
PaddleOCR `LayoutDetection`) and then **immediately collapses almost all of it** to either (a)
plain markdown text, or (b) a single page-level mean/low-count pair, or (c) throwaway HTML
markup. Of the schema's required per-token fields (`text`, `bbox`, `ocr_confidence`, `script`,
`recognition_score`), only `text` survives to any output file; `ocr_confidence` survives only
as a page-level aggregate; `bbox`, `script`, `recognition_score`, explicit `engine`, and
explicit `reading_order` index do not survive at all. Filling the `content_list` schema from
MarkFeed today requires **code changes to the OCR call sites themselves**
(`confidence.py:32-44`, `layout_ocr.py:158-176`, `layout_ocr.py:97-136`) to capture and persist
what Tesseract/Paddle already compute internally — it cannot be done by post-processing
existing output files, because the needed data is discarded before any file is written.

### 3.1 Empirical confirmation (`research/dump_raw.py`)

The table above was derived from reading the source. It was then checked empirically:
`research/dump_raw.py` imports and calls the same functions (`converters.confidence.
ocr_with_confidence`, `converters.layout_ocr.process_page_image`, and
`converters.pdf_converter.convert_pdf` restricted to one page) on two real scanned pages
and serializes their **literal, complete return values** to
`research/raw_dump/<doc_id>_<config>.json` — no core code was modified, and no field was
computed by the script itself beyond what each function actually returned (per-word
fields are written as explicit `null` with a `reachability_note`, not fabricated).

Sample pages used (both from existing repo test fixtures, both confirmed scanned —
`get_text()` < 65 chars and a single embedded image covering ~100% of page area, so
neither would be silently routed to the no-OCR "digital" path):
- `chemistry_p50` — `chemistry-1.pdf`, page index 50: Bengali prose with an embedded
  Latin-script field (English subheading "Mathematical solution by the application of
  Dalton's Law of Partial Pressure" + Latin math notation).
- `medical_p0` — `medical-question-2000.pdf`, page index 0: Bengali MCQ text whose list
  markers are Bengali numerals (১, ২, ৩, ৪, ৫ …) plus one fully
  English MCQ (question 9). No Bengali-numeral **date** field (e.g. `১৫/০৩/২০২৬`)
  was found in either sample document, so none is claimed — see
  `research/raw_dump/manifest.json`.

Result, all 4 runs (2 docs × 2 configs) completed without crashing:

| doc × config | `direct_call` return keys present | `per_word_*` / `per_region_*` fields | mean confidence |
|---|---|---|---|
| chemistry_p50 × tesseract | `text`, `mean_confidence`, `low_confidence_count`, `highlighted_html` | `null` (absent from the 4-tuple `ocr_with_confidence` returns) | 79.0 |
| chemistry_p50 × hybrid | `markdown`, `counts`, `conf_mean`, `conf_low_count`, `conf_html` | `null` (absent from the 3-tuple `process_page_image` returns) | 73.8 |
| medical_p0 × tesseract | `text`, `mean_confidence`, `low_confidence_count`, `highlighted_html` | `null` | 30.1 |
| medical_p0 × hybrid | `markdown`, `counts`, `conf_mean`, `conf_low_count`, `conf_html` | `null` | 23.7 |

(`medical_p0`'s low confidence, ~24-30%, reflects a genuinely hard page — light text on a
dark stylized background — not a script bug; its `pipeline_call.row` in
`research/raw_dump/medical_p0_tesseract.json` matches this, `mean_conf: 24.7`,
`low_conf_count: 285` of ~319 words, i.e. this is realistic worst-case OCR output, not a
sanitized example.)

**Finding, stated plainly:** in all four runs, `per_word_confidence_list`,
`per_word_bbox_list`, `per_region_bbox_list`, `per_region_label_list`, and
`reading_order_index_list` are `null` in every output file — not because the script failed
to look for them, but because the functions being called genuinely do not return them.
This empirically confirms §3's read-from-source conclusion: token-level OCR data is
**not reachable from any existing MarkFeed function return**, in either config, for either
script (Latin or Bengali). Reaching it requires editing `confidence.py`/`layout_ocr.py`
themselves.

---

## 4. Final output format today

Three durable per-job artifacts (`jobs/<job_id>/`), plus derived exports:

- **`converted.md`** — one big markdown string, pages joined by `\n\n`, each prefixed with an
  HTML comment marker `<!-- page {i} -->` (`pdf_converter.py:349`) that `converters/chunker.py`
  later regex-splits on (`PAGE_SPLIT_RE`, `chunker.py:17`). No JSON structure inside it.
- **`result.json`** — `{"pages": [ {row}, ... ], "label_col": "page", "page_count": N}` for
  PDFs/images (`"sections"` instead of `"pages"`, `label_col="label"`, for docx/csv/xlsx).
  Real example, one row from an actual hybrid-layout job already on disk in this repo
  (`jobs/41e0364e89c04f41b1c13042741ac068/result.json`, page 1):
  ```json
  {
    "page": 1, "source": "ocr", "preview": "page_0001.jpg",
    "word_count": 52, "char_count": 272, "char_count_no_spaces": 213,
    "image_count": 1, "table_count": 0, "formula_count": 0,
    "mean_conf": 76.0, "low_conf_count": 12, "conf_scope": "text_regions"
  }
  ```
  A real plain-OCR per-page confidence file (`jobs/8f470845.../conf/0.json`):
  ```json
  {"mean": 55.5, "low": 1,
   "html": "<p><span class=\"lc\" title=\"17% confidence\">০০০০০০০০০০০</span></p><p>n+</p>"}
  ```
  (Illustrates the exposure-audit finding directly: the number `17` only exists inside an HTML
  `title` attribute string, next to one specific word, for one specific page — not as
  `{word, bbox, confidence}` structured data.)
- **`chunks.json`** (`converters/chunker.py:build_chunks`, generated on request, not persisted
  between requests) — `{"document": {...}, "chunks": [{"chunk_id", "source_page"|
  "source_section", "text", "word_count", "char_count", "image_count", "table_count",
  "images": [...]}]}`. This is the closest thing to a "content list" MarkFeed produces today,
  and it is page/section-granularity, not token-granularity — no bbox/confidence per chunk.
- **Download bundle** (`server/main.py:460-513`): `converted.md`, `images/`, `searchable.pdf`
  (optional), `chunks.json`, `converted.html` (self-contained, images base64-embedded),
  `confidence_report.md` (page-level table, `_build_confidence_report`, `server/main.py:329-405`).

None of these formats is the `content_list` schema in
`research/Docs/paper1_contentlist_schema.md`; none carries token-level bbox, script, or engine
tags. That schema doc and its companion `.json` exist in the repo as a **target** design for
Paper 1, not as something any converter currently populates.

---

## 5. LLM step in current code?

**None.** Grepped the whole tree (case-insensitive) for
`openai|anthropic|import torch|transformers|llama|gpt|completion|chat\.completions|ollama|
langchain|genai` — the only hit was an unrelated docstring word ("completion", inside a comment
in `server/main.py:301` about job completion state, not an LLM call). No API keys, no HTTP
calls to any model provider, no local LLM (no `torch`/`transformers`/`llama.cpp`/`ollama`
imports anywhere in `converters/`, `server/`, `worker.py`, or `benchmark/`). This matches
CLAUDE.md's stated "no-LLM by default" principle — confirmed true in the code, not just the docs.

---

## 6. Data folders (paths only)

Referenced in or shipped with the repo:
- `benchmark/dataset/manifest.csv` — tracked, the benchmark's document manifest.
- `benchmark/dataset/groundtruth/` (incl. `groundtruth/_suspect/`) — tracked, hand-typed +
  validated ground truth (`benchmark/groundtruth.py:34-37`).
- `benchmark_data/` — gitignored, holds the actual source PDFs/images the benchmark scores
  against (referenced in `benchmark/dataset/manifest.csv` and `benchmark/README.md`; not
  present in the tracked tree). **Confirmed present on this checkout** (previously flagged as
  unconfirmed below): 20 files, 19 PDFs + 1 PNG, ~189 MB — see §8.
- `benchmark/results/` — gitignored, benchmark run outputs (`report.md`/`.csv`).
- `jobs/` — gitignored, runtime per-job working dirs; **10 real jobs currently on disk**
  (`server/jobs.py:25` caps history at `MAX_HISTORY=10`), used above as real-output examples.
- `research/new_1/synthetic_fields_50.csv` — tracked, synthetic validation data for
  `research/new_1/synthetic_validation.py` / `trust_transfer_metrics.py`.
- `output/` — **not gitignored by name but flagged "Do NOT commit" in CLAUDE.md** — a large
  legacy prototype OCR dump (14,836 files: `output/images/page_*.png` +
  `output/pages/page_*.txt` + `output/viewer.html`) sitting at repo root. Predates the current
  architecture and is not read by any current converter/server code (no references found in
  `converters/`, `server/`, or `worker.py`).
- `chemistry-1.pdf`, `medical-question-2000.pdf` — test PDFs at repo root; CLAUDE.md flags
  `chemistry-1.pdf` specifically as copyrighted (pdfcorner.com watermark), test-only,
  do-not-commit.

---

## 7. Environment

- `python --version` → **Python 3.13.13**
- `nvidia-smi` → GPU present: **NVIDIA GeForce RTX 5070 (8151 MiB)**, driver 582.05, CUDA
  **13.0** (driver-reported). No processes currently using it.
- Installed package versions (`pip show`):
  - `pytesseract` **0.3.13**
  - `paddleocr` **3.6.0**
  - `paddlepaddle` **3.3.1**
  - `torch`, `transformers`, `bitsandbytes` — **not installed** (`pip show` reported "not found"
    for all three; also absent from `requirements.txt`).
- **Is CUDA visible to Python?** No, for the one deep-learning framework that is installed:
  `paddle.device.is_compiled_with_cuda()` → **False** — the installed `paddlepaddle` build is
  CPU-only, despite the GPU driver being present. Consistent with CLAUDE.md's
  `enable_mkldnn=False, cpu_threads=1` CPU-pinning in `layout_ocr.py:52` (a segfault-avoidance
  measure, not a CUDA-availability decision, but the net effect is the same: nothing in this
  pipeline currently runs on the GPU). No PyTorch is installed at all, so a GPU check for it is
  moot.

---

## Unknowns (honest list)

- **Whether `output/`'s 14,836-file dump was produced by current or prior converter code.**
  It looks like an older prototype (per-page `.txt`/`.png` pairs, a `viewer.html` — not the
  current `jobs/<uuid>/` layout at all), but I did not diff its content against current output
  to confirm it's stale rather than a still-used fixture.
- ~~Whether `benchmark_data/` even exists on this checkout~~ — **resolved in §8**: yes, 20 files
  (19 PDF + 1 PNG), confirmed by `research/inventory.py`.
- **Whether `pymupdf4llm.to_markdown()` (digital pages) exposes per-word bbox internally.**
  I did not read into the `pymupdf4llm` package source — only confirmed the call site
  (`pdf_converter.py:292-294`) doesn't request or use anything beyond the markdown string it
  returns. It's plausible PyMuPDF's own `page.get_text("words")`/`"dict"` API could supply
  digital-page bbox cheaply, but nothing in the current code calls it.
- **PaddleOCR's `LayoutDetection.predict()` full return shape.** I read `layout_ocr.py`'s
  consumption of it (`res.json["res"]["boxes"]`, each with `label`/`coordinate`/`score`) but
  did not enumerate every key the raw API result object (`res`) exposes — there may be
  additional per-region signal (e.g. a class-confidence distribution) sitting unused beyond
  what `layout_ocr.py` currently reads out of `data.get("boxes", [])`.
- **Whether any research-side script (`research/new_1/*.py`) already consumes MarkFeed's
  `result.json`/`chunks.json`.** I read the schema/design docs but did not trace
  `trust_transfer_metrics.py`/`synthetic_validation.py` internals — they may already assume a
  richer schema than what MarkFeed currently emits, which would matter for scoping the code
  changes needed in §3.
- **GPU utility for this project's actual future need.** The RTX 5070 is visible to the OS/
  driver but unused by any installed framework right now; I did not assess whether a CUDA
  build of `paddlepaddle` (or adding `torch`) is planned/wanted — out of scope for a read-only
  audit, flagged here only because §7 was asked for literally.

---

## 8. Corpus inventory (`research/inventory.py`)

Counting + metadata only (file counts, extensions, byte sizes, PDF page counts/sizes, image
pixel resolutions, label-file presence) — no document text was read, parsed, rendered, or OCR'd.
Full machine-readable results: `research/corpus_inventory.json`.

**Scope.** §6 listed several candidate "data folders" without saying which ones count as
*corpus*; this was ambiguous (a runtime cache and a stale prototype dump are also "data
folders" in a trivial sense), so scope was confirmed with the user before writing the script.
**Included:** `benchmark_data/`, `benchmark/dataset/groundtruth/`, and the two root test PDFs.
**Excluded** (reasons recorded in `inventory.py`'s `EXCLUDED_SOURCES` and in
`corpus_inventory.json["scope"]["excluded"]`): `jobs/` (ephemeral runtime cache, gitignored,
capped + auto-pruned — not curated), `output/` (stale legacy dump, CLAUDE.md flags do-not-commit),
`research/new_1/synthetic_fields_50.csv` (synthetic tabular data, not documents).

**`benchmark_data/`** — 20 files, 19 PDF + 1 PNG, ~189 MB total (`benchmark_data/complex
pdf/Biology 1st Paper-New Edition(Educationblog24.Com).pdf` alone is 445 pages / ~163 MB — by
far the largest item). Page counts otherwise range 1–16. The one PNG (`Jugantor-২৪
জুন ২০২৬.png`) is 1324×3362 px. **This resolves the prior "does
`benchmark_data/` even exist" unknown from §6/Unknowns: yes, it does, on this checkout.**

**`benchmark/dataset/groundtruth/`** — only **1 of 11 manifest case_ids has any hand-typed
label file** (`research_paper/{p00,p01,p02}.txt` — the 3 pages that were `gt_type=auto`-eligible
anyway, since `research_paper` is clean digital English; see `manifest.csv`'s own comment).
Cross-checking every `benchmark/dataset/manifest.csv` row against the files on disk: **19
manifest rows total, 3 have a matching label file, 16 are missing one** — every missing row is
`gt_type=manual` (gadget1, gadget3, gadget2 ×2, jugantor4 ×2, jugantor1, jugantor7,
jugantor_png, biology ×2, scanned1 ×2, bangla_english ×2, scanned2). `groundtruth/_suspect/`
exists but is currently empty (0 files) — no auto-extracted GT has been quarantined yet. In
other words: **the benchmark's ground truth is largely not built yet** — the corpus and its
manifest exist, but the hand-typing step `benchmark/groundtruth.py`'s docstring describes is,
per this inventory, ~16% done by row count. This was not visible from reading source alone; it
required actually walking the groundtruth folder and diffing it against the manifest.

**Root test PDFs** — `chemistry-1.pdf`: 718 pages, ~27 MB. `medical-question-2000.pdf`: 7
pages, ~9.5 MB. Both already used as `research/dump_raw.py`'s OCR-config test cases.

**Not attempted (by design, per the task's "counting and metadata only" instruction):** no
language/script detection, no OCR quality assessment, no verification that a given PDF's
content actually matches its manifest `category`/`lang` label — this inventory only confirms
*that* files and label files exist, not whether their contents are correct.
