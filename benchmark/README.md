# OCR Benchmark Suite

Compares MarkFeed's two **production** OCR pipelines on the same pages:

- **`tesseract`** — plain whole-page Tesseract (the `use_layout=False` path).
- **`hybrid`** — Paddle `LayoutDetection` + Tesseract per region + img2table tables
  (the `use_layout=True` path).

It scores **CER, WER, runtime (load vs per-page), peak memory, table-count detection,
reading-order**, then writes CSV + Markdown reports with a **KEEP / DROP** recommendation
on whether PaddleOCR's ~2 GB dependency earns its place. Offline, pure-Python scoring, no
LLM. Paddle is treated here as a *layout* engine, not a text-recognition engine (full
Paddle recognition segfaults on this box — see the project CLAUDE.md).

## Quick start

```bash
pip install -r requirements.txt          # adds jiwer, psutil

# 1. Build automatic ground truth for digital pages (PyMuPDF sorted text + NFC).
python -m benchmark.groundtruth --build-digital

# 2. GATE: eyeball the auto GT before trusting it (catches font-encoding garbage).
python -m benchmark.groundtruth --validate-gt
#    -> open benchmark/results/gt_validation.html ; check 2-3 pages per category.

# 3. Pilot run (first few pages, both engines).
python -m benchmark.run --limit 4

# 4. Full run once manual ground truth is typed (see below).
python -m benchmark.run
#    -> benchmark/results/report.md  +  report.csv
```

## How ground truth works (read this — it's the whole foundation)

| `gt_type` | Source | Trust |
|---|---|---|
| `auto` | digital PDF text layer, `get_text(sort=True)` + NFC | **validated** — implausible pages are quarantined to `groundtruth/_suspect/` and excluded until fixed |
| `manual` | a hand-typed `dataset/groundtruth/<case>/pNN.txt` | required; the run errors with the exact path to create if missing |

- **`sort=True`** is used so the baseline is PyMuPDF's *sorted* (≈reading) order, not
  content-stream order. The digital baseline means **"agreement with PyMuPDF sorted
  order," not absolute truth** — fine for relative engine A/B.
- The auto plausibility check flags **legacy Bijoy/ASCII-mapped Bangla** (e.g. `gadget2.pdf`
  extracts garbage that still renders fine) — a Bangla-ratio check alone misses this.

### Adding / fixing a page
1. Add a row to `dataset/manifest.csv`:
   `case_id,src_path,page,category,lang,gt_type,n_tables`.
2. `gt_type=auto` (digital, trustworthy text) → `--build-digital` writes the `.txt`.
3. `gt_type=manual` (scanned, or a quarantined digital page) → create
   `dataset/groundtruth/<case_id>/p<NN>.txt` (UTF-8) with the correct text by hand.
4. For table pages, set **`n_tables`** to the true table count so table-count detection is
   meaningful (it defaults to 0).

`category` values: `digital_en`, `digital_bn`, `digital_mix`, `scanned_bn`,
`scanned_mix`, `difficult`. `lang`: `EN` (→ tesseract `eng`) or `BN`/`MIX` (→ `ben+eng`).

## Reading the report (`results/report.md`)

1. **Per-category comparison** — CER `micro` (total-dist/total-chars, the accuracy figure)
   and `macro` (mean of per-page rates), WER, load vs per-page time, peak MB, success%,
   tables det/ann, reading-order. Cells with **n < 6 are flagged ⚠ "indicative only."**
2. **Paired win-counts** — on the same pages, how often Hybrid beats Tesseract on CER.
   More honest than mean-of-means on thin cells.
3. **Worst pages** — highest-CER pages per engine, plus any crashes.
4. **Confidence ↔ CER** — Tesseract-arm correlation (auto-quality seed).
5. **Recommendation** — KEEP / DROP, with the Bangla deltas (absolute *and* relative)
   behind it, penalizing Hybrid if it crashes materially more.

## Notes
- Each page × engine runs in its own subprocess, so a Paddle crash is a `crashed` row, not
  a dead suite, and peak RSS is attributable to one engine.
- Results and the source `benchmark_data/` are gitignored; the manifest, hand-typed ground
  truth, and these scripts are tracked.
- Out of scope (later): TEDS table-structure scoring; alternative engines (Surya, Indic
  `ben` tessdata) on this same harness.
