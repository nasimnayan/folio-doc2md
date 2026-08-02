<!-- Hugging Face Spaces reads this front-matter. Harmless on GitHub. -->
---
title: MarkFeed
emoji: 📄
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# 📄 MarkFeed — Documents to clean Markdown, fully offline

MarkFeed converts **scanned PDFs, digital PDFs, Word (.docx), and spreadsheets
(CSV / Excel)** files into clean **Markdown** — with extracted images, tables, a
per-page accuracy stats table, and a **live** side-by-side **verify** view
(original scan vs converted text, updating as each page is read).

It runs **100% offline. No LLM. No cloud APIs.** Built with open-source OCR
(Tesseract), layout detection (PaddleOCR), and table extraction (img2table). It
has first-class support for **Bengali + English** scanned books.

> Best for digitising scanned textbooks and documents where you need the text out,
> want to keep tables/figures, and need to *verify* OCR quality page by page.

## 🔬 This checkout is research-only

**This working copy is the research fork.** It backs Paper 1, *The Transferability of Trust
Signals* (see [`research/`](research/)). **The commercial MarkFeed codebase lives
elsewhere**, and the two must not be merged casually — this copy carries third-party
research corpora and artifacts derived from them, under licences the product cannot
inherit.

`data/` holds third-party corpora, each under its own licence, each fetched from its own
source. **They are gitignored and are not redistributed through this repository** — see
[`data/ACQUIRE_DATASETS.md`](data/ACQUIRE_DATASETS.md) to obtain them and
[`data/DATA_CARD.md`](data/DATA_CARD.md) for the verified per-dataset terms.

| Corpus | Licence | Note |
|---|---|---|
| **BaFCo** | **CC-BY-NC-4.0** (dataset; code MIT) | **Non-commercial only**, attribution required |
| **CORD** | CC-BY-4.0 | Attribution required; commercial use permitted |
| **DocILE** | Per its access terms | Terms sit inside an access-request flow that is **not yet complete** — treat as unverified; do not redistribute |

> ⚠️ **BaFCo is CC-BY-NC. Nothing derived from BaFCo may be copied into the commercial
> MarkFeed codebase** — not the images, not the annotations, not the rendered stimuli built
> on BaFCo template pixels (`data/markfeed_bangla/rendered/`), and not any model or
> artifact produced from them. Research outputs here that quote BaFCo annotations as
> evidence (e.g. `research/bangla_sanity_check.json`, which carries gold key text and boxes
> for 467 key regions) stay in this fork.

**BaFCo attribution**, as CC-BY-NC requires: Mausul Azad et al., *"BaFCo: A Document
Understanding Benchmark for Complex Bangla Form Comprehension"*, ECCV 2026,
[arXiv:2607.05614](https://arxiv.org/abs/2607.05614), Hugging Face `Mausul/bafco`, licensed
CC-BY-NC-4.0. Its limits as a gold-value source are recorded in
[`research/Docs/paper1_deviation_log.md`](research/Docs/paper1_deviation_log.md) (DEV-01).

Bundled Bengali typefaces under [`research/fonts/`](research/fonts/) are SIL OFL 1.1, each
directory carrying its own `OFL.txt`.

## ✨ Features

- **Three inputs:** scanned PDF (OCR), digital/text PDF, and DOCX.
- **Two scan modes:**
  - *Plain text* — fast, stable whole-page OCR.
  - *Extract diagrams & tables* — detects figures → embedded images, tables →
    Markdown tables, headings, and reading order. No page limit; for very long
    books a page range is gently recommended (slower + higher crash risk), but
    you can run the whole document.
- **Verify view** — original page image on the left, converted Markdown on the
  right, page-by-page, with a Rendered/Raw toggle.
- **Per-page stats** — word / character / image / table / formula counts + totals.
- **Downloads** — `.md` file or a `.zip` with Markdown + extracted images.
- **Recent jobs** sidebar to revisit past conversions.
- **Crash-isolated & resumable** — each conversion runs in its own process, so a
  failure never takes down the server. Pages finished before a crash are saved;
  you can view the partial result and **Resume** to continue from where it stopped
  (or one-click retry without layout mode).

## 🧰 Tech

FastAPI · PyMuPDF / pymupdf4llm · Tesseract OCR · PaddleOCR (PP-DocLayout) ·
img2table · mammoth + markdownify · vanilla HTML/CSS/JS (no framework, no CDN).

## 🚀 Quick start (local)

### 1. Install Tesseract OCR
- **Windows:** `winget install tesseract-ocr.tesseract`
- **macOS:** `brew install tesseract tesseract-lang`
- **Linux:** `sudo apt install tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng`

For Bengali, ensure `ben.traineddata` is in your Tesseract `tessdata` folder
(the high-quality version is in [tessdata_best](https://github.com/tesseract-ocr/tessdata_best)).

### 2. Install Python deps
```bash
pip install -r requirements.txt
```

### 3. Run
```bash
python run.py
```
Open **http://localhost:8800**. Upload a file, pick options, and convert.

> First run of *Extract diagrams & tables* downloads the PaddleOCR layout model
> (~hundreds of MB) once.

## 📁 Project layout

| Path | Purpose |
|------|---------|
| `run.py` | Launcher (opens browser, starts the server) |
| `convert.py` | Standalone CLI (`python convert.py file.pdf -o out`) |
| `worker.py` | Isolated per-job conversion subprocess |
| `converters/` | The conversion engine (PDF, DOCX, layout OCR, stats) |
| `server/` | FastAPI app + static single-page UI |

See [CLAUDE.md](CLAUDE.md) for full architecture and design notes.

## ⚠️ Known limitations

- **Math / equations** OCR is rough (Tesseract struggles with subscripts and
  chemistry notation). Prose and tables come through well.
- **Low-quality scans** reduce table/figure detection accuracy — use the verify
  view to check.

## 🌐 Hosting

MarkFeed is a **local/self-hosted** tool by design (it needs the Tesseract binary,
PaddleOCR models, long-running processes, and a writable disk). It **cannot run on
serverless platforms like Vercel/Netlify.** The recommended free host is **Hugging
Face Spaces (Docker SDK), set to Private** — 2 vCPU / 16 GB RAM is enough for the
PaddleOCR layout model. Because the app has no built-in login and the recent-jobs
list is shared, **do not host it publicly without adding auth** (or keep the Space
private). See `DEPLOY.md` for step-by-step GitHub → Hugging Face instructions.

## 🤝 Contributing

Contributions welcome! Good first areas:
- Better math/formula handling (e.g., an optional formula-recognition model)
- More table layouts and languages
- A Dockerfile + hosted demo
- UI polish and accessibility

Please open an issue to discuss substantial changes first.

## 📜 License

MIT (suggested — update as you prefer).
