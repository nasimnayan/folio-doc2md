#!/usr/bin/env python
"""Read-only corpus/data inventory for the folders identified in diagnosis_report.md §6.

Walks three sources, scope confirmed with the user (recommended defaults accepted):
  1. benchmark_data/                 -- the benchmark corpus (19 PDFs + 1 PNG)
  2. benchmark/dataset/groundtruth/  -- hand-typed/validated label files for (1)
  3. chemistry-1.pdf, medical-question-2000.pdf (repo root) -- standalone test fixtures

Explicitly excluded from this inventory (per the same conversation):
  - jobs/    -- ephemeral runtime cache (gitignored, MAX_HISTORY=10, auto-pruned by
               server/jobs.py:_prune_history) -- not a curated corpus.
  - output/  -- stale legacy prototype OCR dump predating the current architecture;
               CLAUDE.md flags it "Do NOT commit".
  - research/new_1/synthetic_fields_50.csv -- synthetic tabular field records, not a
               document/image corpus.

Counting + metadata only: file counts, extensions, byte sizes, PDF page counts/page
sizes, embedded or standalone image pixel resolutions, and which manifest.csv label
rows have a matching groundtruth file vs. are missing one. No document text is read,
parsed, rendered for OCR, or otherwise analyzed -- fitz is used only for page.rect
(mediabox size) and get_image_info() (image XObject dict metadata: width/height/xres/
yres), neither of which touches page content.

Output:
  - research/corpus_inventory.json
  - a short summary appended to research/diagnosis_report.md

Usage:  python research/inventory.py
"""

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import fitz  # noqa: E402  (PyMuPDF)
from PIL import Image  # noqa: E402

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff", "gif"}

BENCHMARK_DATA_DIR = PROJECT_ROOT / "benchmark_data"
GROUNDTRUTH_DIR = PROJECT_ROOT / "benchmark" / "dataset" / "groundtruth"
MANIFEST_PATH = PROJECT_ROOT / "benchmark" / "dataset" / "manifest.csv"
ROOT_TEST_PDFS = ["chemistry-1.pdf", "medical-question-2000.pdf"]

EXCLUDED_SOURCES = [
    {
        "path": "jobs/",
        "reason": (
            "Ephemeral runtime cache: gitignored, capped at 10 job dirs "
            "(server/jobs.py MAX_HISTORY=10), auto-pruned on every new job "
            "(server/jobs.py:_prune_history). Not a curated corpus."
        ),
    },
    {
        "path": "output/",
        "reason": (
            "Stale legacy prototype OCR dump (14,836 files) predating the current "
            "jobs/<uuid>/ architecture. CLAUDE.md explicitly flags it 'Do NOT commit'."
        ),
    },
    {
        "path": "research/new_1/synthetic_fields_50.csv",
        "reason": (
            "Synthetic tabular field records for trust_transfer_metrics.py / "
            "synthetic_validation.py -- not a document/image corpus."
        ),
    },
]


def _pdf_doc_metadata(path: Path) -> dict:
    """Page count, page size(s), and page-0 embedded-image pixel resolutions.

    Only page.rect (mediabox) and get_image_info() (image XObject dict: width/
    height/xres/yres) are read -- both are structural PDF metadata, not content.
    Embedded-image resolutions are sampled from page 0 only (noted explicitly)
    to keep this fast and the JSON compact for documents with hundreds of pages
    (e.g. the 445-page biology textbook in this corpus).
    """
    doc = fitz.open(str(path))
    try:
        page_count = doc.page_count
        sizes = [(round(doc[i].rect.width, 1), round(doc[i].rect.height, 1)) for i in range(page_count)]
        uniform = len(set(sizes)) <= 1
        first_size = sizes[0] if sizes else None

        images_p0 = []
        if page_count:
            for info in doc[0].get_image_info(xrefs=True):
                images_p0.append(
                    {
                        "width_px": info.get("width"),
                        "height_px": info.get("height"),
                        "xres": info.get("xres"),
                        "yres": info.get("yres"),
                    }
                )

        return {
            "kind": "pdf",
            "page_count": page_count,
            "first_page_size_pt": (
                {"width": first_size[0], "height": first_size[1]} if first_size else None
            ),
            "page_size_uniform_across_document": uniform,
            "embedded_images_page0": images_p0,
            "embedded_images_page0_note": (
                "sampled from page 0 only -- not exhaustive for multi-page documents; "
                "see page_count"
            ),
        }
    finally:
        doc.close()


def _image_file_metadata(path: Path) -> dict:
    with Image.open(path) as im:
        return {
            "kind": "image",
            "resolution": {"width_px": im.width, "height_px": im.height},
            "mode": im.mode,
            "format": im.format,
        }


def _walk_documents(root: Path, base: Path) -> list:
    """List every file under root with extension/size/type-specific metadata."""
    docs = []
    for p in sorted(root.rglob("*")):
        if p.is_dir():
            continue
        ext = p.suffix.lower().lstrip(".")
        entry = {
            "relative_path": str(p.relative_to(base)).replace("\\", "/"),
            "extension": ext or "(none)",
            "size_bytes": p.stat().st_size,
        }
        try:
            if ext == "pdf":
                entry.update(_pdf_doc_metadata(p))
            elif ext in IMAGE_EXTENSIONS:
                entry.update(_image_file_metadata(p))
            else:
                entry["kind"] = "other"
        except Exception as exc:  # noqa: BLE001 -- one bad file shouldn't kill the inventory
            entry["kind"] = "error"
            entry["error"] = str(exc)
        docs.append(entry)
    return docs


def _totals(docs: list) -> dict:
    by_ext: dict = {}
    total_bytes = 0
    for d in docs:
        by_ext[d["extension"]] = by_ext.get(d["extension"], 0) + 1
        total_bytes += d["size_bytes"]
    return {"file_count": len(docs), "total_bytes": total_bytes, "by_extension": by_ext}


def _inventory_benchmark_data(base: Path) -> dict:
    docs = _walk_documents(BENCHMARK_DATA_DIR, base)
    return {
        "path": str(BENCHMARK_DATA_DIR.relative_to(base)).replace("\\", "/"),
        "description": (
            "The benchmark corpus (Tesseract-only vs hybrid A/B, see CLAUDE.md "
            "'Benchmark suite'): scanned newspapers (Jugantor e-papers), a Bijoy-"
            "encoded legacy Bangla gazette, textbook scans, a digital English "
            "research paper, and mixed Bangla+English scans. Referenced by "
            "benchmark/dataset/manifest.csv."
        ),
        "totals": _totals(docs),
        "documents": docs,
    }


def _inventory_groundtruth(base: Path) -> dict:
    """Label/annotation files for benchmark_data/, cross-checked against manifest.csv.

    groundtruth/<case_id>/pNN.txt = hand-typed or validated ground truth for one page
    of one manifest case; groundtruth/_suspect/ = auto-extracted GT quarantined as
    implausible (see benchmark/groundtruth.py is_plausible / _suspect handling).
    """
    cases: dict = {}
    suspect_files: list = []
    for p in sorted(GROUNDTRUTH_DIR.rglob("*")):
        if p.is_dir():
            continue
        rel_parts = p.relative_to(GROUNDTRUTH_DIR).parts
        if rel_parts[0] == "_suspect":
            suspect_files.append("/".join(rel_parts))
        else:
            cases.setdefault(rel_parts[0], []).append(p.name)
    for file_list in cases.values():
        file_list.sort()

    manifest_rows = []
    if MANIFEST_PATH.exists():
        with open(MANIFEST_PATH, encoding="utf-8") as f:
            reader = csv.DictReader(line for line in f if not line.lstrip().startswith("#"))
            manifest_rows = list(reader)

    present = 0
    missing = []
    for row in manifest_rows:
        case_id = row["case_id"]
        page = int(row["page"])
        expected_file = f"p{page:02d}.txt"
        if expected_file in cases.get(case_id, []):
            present += 1
        else:
            missing.append(
                {
                    "case_id": case_id,
                    "page": page,
                    "src_path": row["src_path"],
                    "gt_type": row["gt_type"],
                    "expected_file": f"{case_id}/{expected_file}",
                }
            )

    return {
        "path": str(GROUNDTRUTH_DIR.relative_to(base)).replace("\\", "/"),
        "description": (
            "Hand-typed + validated ground-truth text files for benchmark_data/, "
            "keyed by case_id (see benchmark/dataset/manifest.csv). '_suspect/' holds "
            "auto-extracted ground truth quarantined as implausible (legacy "
            "Bijoy-encoded Bangla etc.) -- see benchmark/groundtruth.py."
        ),
        "totals": {
            "case_folder_count": len(cases),
            "label_file_count": sum(len(v) for v in cases.values()),
            "suspect_file_count": len(suspect_files),
        },
        "cases": [{"case_id": k, "label_files": v} for k, v in sorted(cases.items())],
        "suspect_files": suspect_files,
        "manifest_cross_check": {
            "manifest_path": str(MANIFEST_PATH.relative_to(base)).replace("\\", "/"),
            "manifest_row_count": len(manifest_rows),
            "rows_with_label_file": present,
            "rows_missing_label_file": missing,
        },
    }


def _inventory_root_test_pdfs(base: Path) -> dict:
    docs = []
    for name in ROOT_TEST_PDFS:
        p = base / name
        if not p.exists():
            docs.append({"relative_path": name, "kind": "missing"})
            continue
        entry = {
            "relative_path": name,
            "extension": "pdf",
            "size_bytes": p.stat().st_size,
        }
        try:
            entry.update(_pdf_doc_metadata(p))
        except Exception as exc:  # noqa: BLE001
            entry["kind"] = "error"
            entry["error"] = str(exc)
        docs.append(entry)
    return {
        "path": ".",
        "description": (
            "Standalone repo-root test fixtures (not inside a corpus folder). "
            "chemistry-1.pdf and medical-question-2000.pdf are both flagged "
            "copyrighted/test-only in CLAUDE.md and are used by research/dump_raw.py."
        ),
        "totals": _totals(docs),
        "documents": docs,
    }


def main() -> None:
    base = PROJECT_ROOT
    inventory = {
        "generated_by": "research/inventory.py",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "scope": {
            "included_sources": ["benchmark_data", "benchmark_groundtruth", "root_test_pdfs"],
            "excluded": EXCLUDED_SOURCES,
            "note": (
                "Scope (which folders count as 'corpus/data') was ambiguous in "
                "diagnosis_report.md §6 and was confirmed interactively with the user "
                "before this script was written; see the conversation and "
                "diagnosis_report.md §8."
            ),
        },
        "sources": {
            "benchmark_data": _inventory_benchmark_data(base),
            "benchmark_groundtruth": _inventory_groundtruth(base),
            "root_test_pdfs": _inventory_root_test_pdfs(base),
        },
    }

    out_path = base / "research" / "corpus_inventory.json"
    out_path.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out_path.relative_to(base)}")


if __name__ == "__main__":
    main()
