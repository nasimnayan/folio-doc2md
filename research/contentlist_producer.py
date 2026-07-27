#!/usr/bin/env python
"""Convert a research_dump job into a Paper 1 ``content_list`` document JSON.

Input: a job directory produced with ``research_dump=True`` (see worker.py /
converters/pdf_converter.py) — specifically ``tokens/<page>.json`` (the raw
per-word OCR token list) and, optionally, ``result.json`` (the page's stats
row, used for the preview image path). Output: one ``content_list`` document
per (job_dir, page) conforming to research/Docs/paper1_contentlist_schema.md
(§2-3) / paper1_contentlist_schema.json (schema_version 0.2 — see that
schema's §8 changelog for the token-level fields this producer added).

This script does not run OCR itself; it only reads what research_dump mode
already wrote to disk. See research/make_sample_research_dump.py for a script
that produces sample job directories to feed this one.

Usage:
    python research/contentlist_producer.py <job_dir> <page> --doc-id ID
        [--corpus C] [--condition C] [--role R] [--languages bn,en]
        [--template-id T] [--out PATH] [--schema PATH] [--examples N]
"""

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator

SCHEMA_VERSION = "0.2"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "research" / "Docs" / "paper1_contentlist_schema.json"

# --- Script / numeral-system classification (schema §6 open item, resolved v0.2) --
# Ranges per the schema changelog: Bengali letters exclude the digit block
# (U+09E6-U+09EF) which is counted separately as "numeral_system", not "script".
_BENGALI_LETTER_RANGES = ((0x0980, 0x09E5), (0x09F0, 0x09FB))
_BENGALI_DIGIT_RANGE = (0x09E6, 0x09EF)


def _is_bengali_letter(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in _BENGALI_LETTER_RANGES)


def _is_bengali_digit(cp: int) -> bool:
    return _BENGALI_DIGIT_RANGE[0] <= cp <= _BENGALI_DIGIT_RANGE[1]


def _is_ascii_digit(ch: str) -> bool:
    return "0" <= ch <= "9"


def _is_latin_letter(ch: str) -> bool:
    return ("A" <= ch <= "Z") or ("a" <= ch <= "z")


def classify_token(text: str) -> tuple[str, str]:
    """Deterministic per-token (script, numeral_system) from Unicode char counts.

    ``script`` is the majority class among Bengali-letter vs Latin-letter counts
    only (digits/punctuation/symbols don't count toward it): "bengali" if only
    Bengali letters present, "latin" if only Latin letters, "mixed" if both,
    "other" if neither (e.g. a token that is pure digits/punctuation).
    ``numeral_system`` is derived independently from digit counts: "bengali" /
    "western" / "mixed" (both) / "none" (no digits).
    """
    bengali_letters = bengali_digits = ascii_digits = latin_letters = 0
    for ch in text:
        cp = ord(ch)
        if _is_bengali_letter(cp):
            bengali_letters += 1
        elif _is_bengali_digit(cp):
            bengali_digits += 1
        elif _is_ascii_digit(ch):
            ascii_digits += 1
        elif _is_latin_letter(ch):
            latin_letters += 1
        # else: punctuation/symbols/whitespace/other scripts -- uncounted

    if bengali_letters and latin_letters:
        script = "mixed"
    elif bengali_letters:
        script = "bengali"
    elif latin_letters:
        script = "latin"
    else:
        script = "other"

    if bengali_digits and ascii_digits:
        numeral_system = "mixed"
    elif bengali_digits:
        numeral_system = "bengali"
    elif ascii_digits:
        numeral_system = "western"
    else:
        numeral_system = "none"

    return script, numeral_system


def _bbox_xywh_to_xyxy(bbox: list) -> list:
    """Tesseract's image_to_data bbox is (left, top, width, height); the schema's
    worked example uses corner-corner (x1, y1, x2, y2) — convert to match."""
    x, y, w, h = bbox
    return [x, y, x + w, y + h]


def token_to_ocr_entry(raw: dict, config: str, page: int) -> dict:
    """Map one raw token record (from tokens_from_data, confidence.py) to a
    document.ocr.tokens[] entry (schema v0.2)."""
    conf_pct = max(0.0, min(100.0, float(raw["conf"])))
    ocr_confidence = round(conf_pct / 100.0, 4)
    script, numeral_system = classify_token(raw["text"])
    region = raw.get("region")

    reading_order = {
        "region_reading_order": region["reading_order"] if region else None,
        "block_num": raw.get("block_num"),
        "par_num": raw.get("par_num"),
        "line_num": raw.get("line_num"),
        "word_num": raw.get("word_num"),
    }

    return {
        "token_id": str(raw["token_id"]),
        "text": raw["text"],
        "bbox": _bbox_xywh_to_xyxy(raw["bbox"]),
        "ocr_confidence": ocr_confidence,
        # Recognition is always Tesseract in MarkFeed's current pipeline (plain
        # or hybrid); "detection" (region localization) is Paddle's job in
        # hybrid mode only -- see detection_score below.
        "recognition_score": ocr_confidence,
        "recognition_score_source": "tesseract_conf",
        "detection_score": region["paddle_det_score"] if region else None,
        "script": script,
        "numeral_system": numeral_system,
        "engine": "paddleocr_tesseract_hybrid" if config == "hybrid" else "tesseract",
        "config": config,
        "page": page,
        "reading_order": reading_order,
    }


def load_tokens_payload(job_dir: Path, page: int) -> dict:
    path = job_dir / "tokens" / f"{page}.json"
    if not path.exists():
        raise FileNotFoundError(
            f"no research-dump tokens file at {path} -- job must be converted "
            "with research_dump=True (see worker.py / converters/pdf_converter.py)"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def load_result_row(job_dir: Path, page: int) -> dict | None:
    path = job_dir / "result.json"
    if not path.exists():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    for row in result.get("pages", []):
        if row.get("page") == page:
            return row
    return None


def build_document_ocr(tokens_payload: dict) -> dict:
    config = tokens_payload.get("config") or "plain"
    page = tokens_payload["page"]
    engine = "paddleocr_tesseract_hybrid" if config == "hybrid" else "tesseract"
    tokens = [token_to_ocr_entry(t, config, page) for t in tokens_payload.get("tokens", [])]
    return {
        "engine": engine,
        "engine_version": "markfeed-research-dump-0.x",
        "tokens": tokens,
    }


def build_content_list(
    job_dir: Path,
    page: int,
    doc_id: str,
    corpus: str = "markfeed_bilingual",
    condition: str = "within_doc_cross_script",
    role: str | None = None,
    languages: list[str] | None = None,
    template_id: str | None = None,
) -> dict:
    """Build one content_list document from a research_dump job + page index.

    LLM-side sections (fields/extractions) don't exist yet, so ``extractions``
    is emitted as an empty array -- the schema requires the *key*, not
    non-empty content (see schema §7/§8).
    """
    tokens_payload = load_tokens_payload(job_dir, page)
    row = load_result_row(job_dir, page)
    ocr = build_document_ocr(tokens_payload)

    image_path = None
    if row and row.get("preview"):
        image_path = (job_dir / "previews" / row["preview"]).as_posix()
    if image_path is None:
        # No preview on disk (e.g. job generated without previews_dir) -- fall
        # back to the source of the raw tokens so the record stays traceable.
        image_path = (job_dir / "tokens" / f"{page}.json").as_posix()

    document = {
        "doc_id": doc_id,
        "corpus": corpus,
        "role": role,
        "condition": condition,
        "languages": languages or [],
        "template_id": template_id,
        "image": {
            "path": image_path,
            "width": tokens_payload.get("page_width"),
            "height": tokens_payload.get("page_height"),
            "capture_meta": {"dpi": tokens_payload.get("dpi"), "source": "scan"},
        },
        "ocr": ocr,
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "document": document,
        "extractions": [],
    }


def _fmt_err(e) -> str:
    path = "/".join(str(p) for p in e.path) or "<root>"
    return f"{path}: {e.message}"


def validate_content_list(instance: dict, schema: dict) -> dict:
    """Validate the ocr subtree alone (against its own sub-schema) and the
    full document (against the full schema); return both results."""
    ocr_schema = schema["properties"]["document"]["properties"]["ocr"]
    ocr_errors = sorted(
        Draft7Validator(ocr_schema).iter_errors(instance["document"]["ocr"]),
        key=lambda e: list(e.path),
    )
    full_errors = sorted(
        Draft7Validator(schema).iter_errors(instance),
        key=lambda e: list(e.path),
    )
    return {
        "ocr_subtree_valid": not ocr_errors,
        "ocr_subtree_errors": [_fmt_err(e) for e in ocr_errors],
        "full_document_valid": not full_errors,
        "full_document_errors": [_fmt_err(e) for e in full_errors],
    }


def analyze_requirements(schema: dict, instance: dict) -> dict:
    """Report exactly which top-level (and document-level) schema requirements
    are present vs pending -- separate from full-schema validity, since e.g. an
    empty extractions[] satisfies the "extractions" key requirement but has
    zero records (LLM side not yet populated)."""
    top_required = schema.get("required", [])
    top_status = {k: (k in instance) for k in top_required}
    doc_schema = schema["properties"]["document"]
    doc_required = doc_schema.get("required", [])
    doc_status = {k: (k in instance.get("document", {})) for k in doc_required}
    pending = [k for k, ok in top_status.items() if not ok]
    pending += [f"document.{k}" for k, ok in doc_status.items() if not ok]
    return {
        "top_level_required": top_status,
        "document_required": doc_status,
        "extractions_count": len(instance.get("extractions", [])),
        "pending": pending,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job_dir", type=Path)
    parser.add_argument("page", type=int)
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--corpus", default="markfeed_bilingual")
    parser.add_argument(
        "--condition",
        default="within_doc_cross_script",
        choices=["id", "same_script_foil", "within_doc_cross_script", "cross_corpus"],
    )
    parser.add_argument("--role", default=None, choices=["source", "target"])
    parser.add_argument("--languages", default="bn,en")
    parser.add_argument("--template-id", default=None)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--examples", type=int, default=5)
    args = parser.parse_args(argv)

    languages = [s for s in args.languages.split(",") if s] if args.languages else []
    content_list = build_content_list(
        args.job_dir,
        args.page,
        args.doc_id,
        corpus=args.corpus,
        condition=args.condition,
        role=args.role,
        languages=languages,
        template_id=args.template_id,
    )
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    report = validate_content_list(content_list, schema)
    reqs = analyze_requirements(schema, content_list)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(content_list, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(f"=== {args.doc_id} (page {args.page}) ===")
    print(f"ocr subtree valid: {report['ocr_subtree_valid']}")
    for e in report["ocr_subtree_errors"]:
        print(f"  ocr error: {e}")
    print(f"full document valid: {report['full_document_valid']}")
    for e in report["full_document_errors"]:
        print(f"  doc error: {e}")
    print(f"top-level required present: {reqs['top_level_required']}")
    print(f"document required present: {reqs['document_required']}")
    print(f"extractions count: {reqs['extractions_count']} (LLM-side not yet populated)")
    print(f"pending requirements: {reqs['pending'] or 'none'}")

    tokens = content_list["document"]["ocr"]["tokens"]
    print(f"\ntoken count: {len(tokens)}")
    print(f"first {args.examples} tokens:")
    for t in tokens[: args.examples]:
        print(f"  {json.dumps(t, ensure_ascii=False)}")

    bn_num = next((t for t in tokens if t["numeral_system"] == "bengali"), None)
    if bn_num:
        print("\nexample bengali-numeral token:")
        print(f"  {json.dumps(bn_num, ensure_ascii=False)}")
    else:
        print("\nno bengali-numeral token found on this page")

    return 0 if (report["ocr_subtree_valid"] and report["full_document_valid"]) else 1


if __name__ == "__main__":
    sys.exit(main())
