"""MarkFeed OCR benchmark suite.

Compares the two production pipelines — Tesseract-only and Hybrid (Paddle layout +
Tesseract + img2table) — on CER, WER, runtime, peak memory, table-count detection and
reading-order, then emits CSV + Markdown reports with a keep/drop recommendation for the
Paddle dependency. Offline, pure-Python scoring, no LLM. See benchmark/README.md.
"""
