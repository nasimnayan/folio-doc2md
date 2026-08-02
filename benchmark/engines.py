"""Engine adapters for the benchmark — thin wrappers over the production OCR code.

Two engines, matching exactly what a MarkFeed user runs:
  * `tesseract`  — plain whole-page OCR (the `use_layout=False` path):
                   converters.confidence.ocr_with_confidence.
  * `hybrid`     — Paddle LayoutDetection + Tesseract per region + img2table tables
                   (the `use_layout=True` path): converters.layout_ocr.process_page_image.

No converter code is modified. Page rendering reuses pdf_converter's capped-matrix logic
so we never trip Tesseract's max-dimension limit.
"""

from __future__ import annotations

import io
from pathlib import Path

import fitz
from PIL import Image

from converters import tesseract_config  # noqa: F401  (sets tesseract cmd + PATH)
from converters import confidence, layout_ocr
from converters.pdf_converter import _capped_matrix

ENGINES = ("tesseract", "hybrid")

DEFAULT_DPI = 300


def render_page(src_path: str, page_index: int, dpi: int = DEFAULT_DPI) -> Image.Image:
    """Render one PDF page (or load a standalone image file) to a PIL RGB image."""
    path = Path(src_path)
    if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
        return Image.open(path).convert("RGB")

    doc = fitz.open(src_path)
    try:
        page = doc[page_index]
        matrix = _capped_matrix(page.rect, fitz.Matrix(dpi / 72, dpi / 72))
        pix = page.get_pixmap(matrix=matrix)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    finally:
        doc.close()


def load_model(engine: str) -> None:
    """Warm up an engine's heavy model so per-page timing excludes one-time load cost.

    Only `hybrid` has a model to load (the ~2 GB Paddle LayoutDetection). Tesseract is a
    shelled-out binary with negligible warm-up.
    """
    if engine == "hybrid":
        layout_ocr._get_layout_model()


def run(engine: str, img: Image.Image, lang: str, images_dir: Path) -> dict:
    """Run one engine on one rendered page. Returns text/markdown + per-page signals.

    `confidence` is only available for the tesseract arm (Tesseract exposes per-word conf);
    hybrid does its own region OCR and returns None.
    """
    images_dir.mkdir(parents=True, exist_ok=True)
    if engine == "tesseract":
        text, mean_conf, _low, _html = confidence.ocr_with_confidence(img, lang)
        return {
            "text": text,
            "markdown": text,
            "table_count": 0,
            "confidence": mean_conf,
        }
    if engine == "hybrid":
        markdown, counts = layout_ocr.process_page_image(img, lang, images_dir, 0)
        return {
            "text": markdown,
            "markdown": markdown,
            "table_count": int(counts.get("table_count", 0)),
            "confidence": None,
        }
    raise ValueError(f"unknown engine: {engine!r}")
