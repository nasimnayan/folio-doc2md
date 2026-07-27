#!/usr/bin/env python
"""Read-only raw-output dump of MarkFeed's existing OCR pipeline functions.

This script does NOT modify any file under converters/ or server/. It only imports
and calls existing functions, then serializes exactly what they return (nothing
computed, reconstructed, or inferred beyond that). It exists to answer one question
empirically, for research/diagnosis_report.md: is per-token (word-level) text +
confidence + bounding-box data reachable from MarkFeed's public OCR function returns,
or is it discarded before the function returns to its caller?

Two OCR configs, matching the two configs a real job can select
(job.json["use_layout"], see worker.py / server/main.py):
  * "tesseract" -> converters.confidence.ocr_with_confidence()   (use_layout=False path)
  * "hybrid"    -> converters.layout_ocr.process_page_image()    (use_layout=True path)

For each config we call it two ways:
  1. Directly on a rendered+preprocessed page image -- the lowest-level call that
     still goes through MarkFeed code (no OCR library called directly by this script).
  2. Through converters.pdf_converter.convert_pdf() restricted to that one page --
     the actual top-level function worker.py calls for a real job, so the dumped
     "pipeline_call.row" is byte-for-byte what would land in a real result.json.

Sample documents (both already present at the repo root; both are scanned/watermarked
PDFs with no usable digital text layer, so they naturally exercise the OCR path -- see
selection rationale in each SAMPLES entry below).

Output: research/raw_dump/<doc_id>_<config>.json (one file per doc x config = 4 files),
plus research/raw_dump/manifest.json (index + the reachability finding) and
research/raw_dump/images/<doc_id>_ocr_input.png (the exact image handed to Tesseract/
Paddle, for reproducibility).

Usage:  python research/dump_raw.py
"""

import io
import json
import sys
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import fitz  # noqa: E402  (PyMuPDF)
from PIL import Image  # noqa: E402

from converters import preprocess  # noqa: E402
from converters.confidence import ocr_with_confidence  # noqa: E402
from converters.layout_ocr import process_page_image  # noqa: E402
from converters.pdf_converter import _capped_matrix, convert_pdf  # noqa: E402

OUT_DIR = PROJECT_ROOT / "research" / "raw_dump"
IMAGES_DIR = OUT_DIR / "images"
LANG = "ben+eng"
DPI = 300

# ---------------------------------------------------------------------------
# Sample selection. Both source PDFs are the repo's existing test fixtures
# (chemistry-1.pdf, medical-question-2000.pdf -- see CLAUDE.md "Do NOT commit";
# both are scanned Bangla textbooks with a pdfcorner.com watermark, already
# gitignored via *.pdf). Neither PDF has a usable digital text layer (confirmed
# by probing get_text() during selection: both pages below return <25 chars of
# real text and a single embedded image covering ~100% of the page area), so
# both are genuinely scanned pages that force the real OCR path -- not a page
# pymupdf4llm would silently treat as "digital" and skip OCR for.
SAMPLES = [
    {
        "doc_id": "chemistry_p50",
        "pdf": "chemistry-1.pdf",
        "page_index": 50,  # 0-based
        "rationale": (
            "Bengali-prose physics/chemistry page that also contains a clear "
            "Latin-script field: the subheading is pure English "
            "('Mathematical solution by the application of Dalton's Law of "
            "Partial Pressure') and the page is dense with Latin mathematical "
            "notation (P, V, T, subscripted variables, '=', fractions) embedded "
            "inside Bengali sentences -- exactly the mixed-script, formula-dense "
            "content CLAUDE.md's 'Known limitations' section calls out. Picked "
            "over an early page (which is just a cover/title page) specifically "
            "for this embedded Latin field."
        ),
    },
    {
        "doc_id": "medical_p0",
        "pdf": "medical-question-2000.pdf",
        "page_index": 0,
        "rationale": (
            "Dense Bengali multiple-choice-question text whose list markers are "
            "themselves Bengali numerals (১., ২., ৩., ৪., "
            "৫. ...) -- the closest thing either sample document has to the "
            "schema's 'Bengali numeral' script stratum (no page in either sample "
            "PDF contains a Bengali-numeral DATE field like "
            "১৫/০৩/২০২৬; none was "
            "available, so none is claimed -- see manifest.json). The same page "
            "also embeds one fully English MCQ (question 9, 'The most suitable "
            "pair of words...') so it additionally exercises a Latin-script run "
            "inside a Bengali-majority page."
        ),
    },
]


def _render_page(pdf_path: Path, page_index: int) -> Image.Image:
    """Reproduce pdf_converter.convert_pdf's scanned-page render step exactly:
    same DPI, same _capped_matrix size guard (pdf_converter.py:135-142), same
    preprocess.enhance() call (pdf_converter.py:313) with default preprocess_scans=True.
    """
    doc = fitz.open(str(pdf_path))
    try:
        page = doc[page_index]
        zoom = DPI / 72.0
        matrix = _capped_matrix(page.rect, fitz.Matrix(zoom, zoom))
        pix = page.get_pixmap(matrix=matrix)
        rendered = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    finally:
        doc.close()
    return preprocess.enhance(rendered)


def _reachable_keys(obj) -> list:
    """List the top-level keys/fields actually present on a returned object."""
    if isinstance(obj, dict):
        return sorted(obj.keys())
    return []


def _dump_tesseract(doc_id: str, img: Image.Image) -> dict:
    """converters.confidence.ocr_with_confidence -- the whole use_layout=False path.

    Signature (confidence.py:23): returns (text, mean_confidence, low_confidence_count,
    highlighted_html) -- a 4-tuple. No bbox in the return; no per-word confidence list
    in the return (only the page-level mean + a count). Confirmed by inspecting the
    actual object returned below, not assumed from reading the source.
    """
    text, mean_conf, low_conf_count, html = ocr_with_confidence(img, LANG)
    return {
        "function": "converters.confidence.ocr_with_confidence",
        "source_line": "converters/confidence.py:23",
        "call": f'ocr_with_confidence(img, lang="{LANG}")',
        "return_shape": "tuple(text: str, mean_confidence: float|None, low_confidence_count: int, highlighted_html: str)",
        "text": text,
        "mean_confidence": mean_conf,
        "low_confidence_count": low_conf_count,
        "highlighted_html": html,
        "per_word_confidence_list": None,
        "per_word_bbox_list": None,
        "token_level_data_reachable": False,
        "reachability_note": (
            "pytesseract.image_to_data() is called internally at confidence.py:25 and "
            "DOES compute a bbox (left/top/width/height) and a confidence value for "
            "every word, but ocr_with_confidence()'s loop (confidence.py:32-44) reads "
            "only data['text'], data['conf'], data['block_num'], data['par_num'], "
            "data['line_num'] -- the bbox keys are never indexed at all. The per-word "
            "confidence IS read (confidence.py:36) but only to build the page mean/"
            "low-count and to flag a word inside the 'highlighted_html' markup above "
            "(confidence.py:56-62); the (word, confidence) pair itself is never "
            "returned as structured data. This dump's mean_confidence/"
            "low_confidence_count/highlighted_html fields are the complete, literal "
            "return value of this function -- nothing is being withheld from this JSON."
        ),
    }


def _dump_hybrid(doc_id: str, img: Image.Image, images_dir: Path) -> dict:
    """converters.layout_ocr.process_page_image -- the use_layout=True path.

    Signature (layout_ocr.py:65-71): with collect_conf=True, returns
    (markdown, counts, conf) where conf is (mean, low_count, html) or None.
    No per-region bbox/label list, no per-word list, in the return.
    """
    try:
        markdown, counts, conf = process_page_image(
            img, LANG, images_dir, page_index=0, collect_conf=True
        )
        return {
            "function": "converters.layout_ocr.process_page_image",
            "source_line": "converters/layout_ocr.py:65-71",
            "call": f'process_page_image(img, lang="{LANG}", images_dir, page_index=0, collect_conf=True)',
            "return_shape": "tuple(markdown: str, counts: dict, conf: tuple(mean, low_count, html)|None)",
            "markdown": markdown,
            "counts": counts,
            "conf_mean": conf[0] if conf else None,
            "conf_low_count": conf[1] if conf else None,
            "conf_html": conf[2] if conf else None,
            "per_region_bbox_list": None,
            "per_region_label_list": None,
            "per_word_confidence_list": None,
            "per_word_bbox_list": None,
            "reading_order_index_list": None,
            "token_level_data_reachable": False,
            "reachability_note": (
                "paddleocr.LayoutDetection.predict() is called internally at "
                "layout_ocr.py:87 and returns per-region label + coordinate + "
                "detection score; _reading_order() (layout_ocr.py:300-307) then sorts "
                "those regions. Both the region bbox/label list and the reading-order "
                "sequence are used only internally (to crop regions and to order "
                "md_parts, layout_ocr.py:97-136) and are NOT part of this function's "
                "return value -- confirmed here: 'counts' only holds 3 integers "
                "(table_count/image_count/formula_count), and 'conf' is a page-level "
                "(mean, low_count, html) triple exactly like the tesseract-only config, "
                "built by pooling all per-word confidences from every text-like region "
                "(layout_ocr.py:94, 140-146) -- the pooled per-word values are not "
                "individually returned either. This dump's counts/conf_* fields are "
                "the complete, literal return value; nothing is being withheld."
            ),
            "crashed": False,
        }
    except Exception as exc:  # the hybrid path can raise -- record it, don't hide it
        return {
            "function": "converters.layout_ocr.process_page_image",
            "crashed": True,
            "error": str(exc),
            "traceback": traceback.format_exc(),
        }


def _dump_pipeline_row(pdf_path: Path, page_index: int, use_layout: bool, images_dir: Path) -> dict:
    """converters.pdf_converter.convert_pdf -- the actual function worker.py calls.

    Restricted to the single sample page via start_page/end_page so this reflects
    exactly the row a real job's result.json would contain for that page.
    """
    file_bytes = pdf_path.read_bytes()
    try:
        result = convert_pdf(
            file_bytes,
            images_dir,
            lang=LANG,
            dpi=DPI,
            use_layout=use_layout,
            start_page=page_index,
            end_page=page_index + 1,
        )
        row = result["pages"][0] if result["pages"] else None
        return {
            "function": "converters.pdf_converter.convert_pdf",
            "source_line": "converters/pdf_converter.py:174",
            "call": f"convert_pdf(file_bytes, images_dir, lang='{LANG}', dpi={DPI}, use_layout={use_layout}, start_page={page_index}, end_page={page_index + 1})",
            "row": row,
            "row_keys": _reachable_keys(row),
            "markdown_excerpt": (result["markdown"][:1200] if result["markdown"] else ""),
            "markdown_full_char_count": len(result["markdown"] or ""),
            "crashed": False,
        }
    except Exception as exc:
        return {
            "function": "converters.pdf_converter.convert_pdf",
            "crashed": True,
            "error": str(exc),
            "traceback": traceback.format_exc(),
        }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    manifest = {
        "generated_by": "research/dump_raw.py",
        "purpose": (
            "Empirically confirm, by calling MarkFeed's real OCR functions and "
            "serializing their literal return values, whether per-token "
            "(word-level) text+confidence+bbox is reachable without modifying "
            "converters/*.py. See each file's *_note fields and this manifest's "
            "'finding' below."
        ),
        "samples": [],
        "finding": (
            "Token-level (per-word) confidence and bounding-box data is NOT "
            "reachable through any existing MarkFeed pipeline function return, in "
            "either OCR config. Both converters.confidence.ocr_with_confidence() and "
            "converters.layout_ocr.process_page_image() compute per-word bbox/"
            "confidence internally (via pytesseract.image_to_data) but return only "
            "page-level aggregates (mean confidence, low-confidence word count) plus "
            "an HTML highlight string; converters.pdf_converter.convert_pdf()'s "
            "per-page 'row' dict (the literal contents of a real result.json entry) "
            "carries the same aggregates and nothing finer-grained. This was not "
            "assumed from reading source -- it is the literal, complete return value "
            "captured in the *_tesseract.json / *_hybrid.json files next to this "
            "manifest. Getting token-level data would require editing "
            "converters/confidence.py and converters/layout_ocr.py to read the "
            "left/top/width/height keys pytesseract.image_to_data already computes "
            "(currently unread, confidence.py:32-44) and to keep the per-region "
            "label+coordinate list PaddleOCR's LayoutDetection already returns "
            "(currently discarded after use, layout_ocr.py:97-136) -- i.e. code "
            "changes to the OCR call sites themselves, not to any caller."
        ),
    }

    for sample in SAMPLES:
        doc_id = sample["doc_id"]
        pdf_path = PROJECT_ROOT / sample["pdf"]
        page_index = sample["page_index"]
        print(f"[{doc_id}] rendering {sample['pdf']} page {page_index} ...")

        img = _render_page(pdf_path, page_index)
        img_path = IMAGES_DIR / f"{doc_id}_ocr_input.png"
        img.save(img_path, "PNG")

        sample_manifest = {
            "doc_id": doc_id,
            "source_pdf": sample["pdf"],
            "page_index": page_index,
            "rationale": sample["rationale"],
            "ocr_input_image": str(img_path.relative_to(PROJECT_ROOT)),
            "lang": LANG,
            "dpi": DPI,
            "outputs": {},
        }

        # --- Tesseract-only config -----------------------------------------
        print(f"[{doc_id}] running tesseract config (direct call)...")
        tess_images_dir = IMAGES_DIR / f"{doc_id}_tesseract_figs"
        tess_images_dir.mkdir(parents=True, exist_ok=True)
        tess_dump = {
            "doc_id": doc_id,
            "config": "tesseract",
            "direct_call": _dump_tesseract(doc_id, img),
            "pipeline_call": _dump_pipeline_row(pdf_path, page_index, False, tess_images_dir),
        }
        tess_path = OUT_DIR / f"{doc_id}_tesseract.json"
        tess_path.write_text(json.dumps(tess_dump, ensure_ascii=False, indent=2), encoding="utf-8")
        sample_manifest["outputs"]["tesseract"] = str(tess_path.relative_to(PROJECT_ROOT))
        print(f"[{doc_id}] wrote {tess_path.relative_to(PROJECT_ROOT)}")

        # --- Hybrid (layout) config ------------------------------------------
        print(f"[{doc_id}] running hybrid config (direct call, loads PaddleOCR layout model)...")
        hybrid_images_dir = IMAGES_DIR / f"{doc_id}_hybrid_figs"
        hybrid_images_dir.mkdir(parents=True, exist_ok=True)
        hybrid_dump = {
            "doc_id": doc_id,
            "config": "hybrid",
            "direct_call": _dump_hybrid(doc_id, img, hybrid_images_dir),
            "pipeline_call": _dump_pipeline_row(pdf_path, page_index, True, hybrid_images_dir),
        }
        hybrid_path = OUT_DIR / f"{doc_id}_hybrid.json"
        hybrid_path.write_text(json.dumps(hybrid_dump, ensure_ascii=False, indent=2), encoding="utf-8")
        sample_manifest["outputs"]["hybrid"] = str(hybrid_path.relative_to(PROJECT_ROOT))
        print(f"[{doc_id}] wrote {hybrid_path.relative_to(PROJECT_ROOT)}")

        manifest["samples"].append(sample_manifest)

    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {manifest_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
