#!/usr/bin/env python
"""Generate real research_dump job directories for contentlist_producer.py's
acceptance run, by calling converters.pdf_converter.convert_pdf directly (the
exact function worker.py calls for a real job) with research_dump=True.

Writes the same on-disk contract a live job produces (tokens/<page>.json +
result.json + previews/), under research/contentlist_samples/jobs/<doc_id>/,
so contentlist_producer.py consumes real pipeline output, not a hand-built
fixture. Mirrors research/dump_raw.py's sample selection (same two test PDFs,
same pages) but through the *current* code path (dump_raw.py predates the
research-dump fields and is a read-only reachability probe, not this).

Two configs are exercised deliberately, one per sample, so both branches of
contentlist_producer.py's token mapping (region-based hybrid vs plain) run
against real data:
  * chemistry_p50 -- hybrid (layout) mode, page 50 of chemistry-1.pdf
    (Bengali prose + an embedded Latin-script subheading/formulas)
  * medical_p0    -- plain mode, page 0 of medical-question-2000.pdf
    (dense Bengali MCQ text with Bengali-numeral list markers ১., ২., ...)

Usage: python research/make_sample_research_dump.py
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from converters.pdf_converter import convert_pdf  # noqa: E402

OUT_ROOT = PROJECT_ROOT / "research" / "contentlist_samples" / "jobs"

SAMPLES = [
    {"doc_id": "chemistry_p50", "pdf": "chemistry-1.pdf", "page": 50, "use_layout": True},
    {"doc_id": "medical_p0", "pdf": "medical-question-2000.pdf", "page": 0, "use_layout": False},
]


def main() -> None:
    for sample in SAMPLES:
        doc_id = sample["doc_id"]
        pdf_path = PROJECT_ROOT / sample["pdf"]
        page = sample["page"]
        job_dir = OUT_ROOT / doc_id
        images_dir = job_dir / "images"
        previews_dir = job_dir / "previews"
        conf_dir = job_dir / "conf"

        print(f"[{doc_id}] converting {sample['pdf']} page {page} "
              f"({'hybrid' if sample['use_layout'] else 'plain'})...")

        file_bytes = pdf_path.read_bytes()
        result = convert_pdf(
            file_bytes,
            images_dir,
            lang="ben+eng",
            dpi=300,
            use_layout=sample["use_layout"],
            start_page=page,
            end_page=page + 1,
            previews_dir=previews_dir,
            conf_dir=conf_dir,
            research_dump=True,
        )

        meta = {k: v for k, v in result.items() if k != "markdown"}
        meta["label_col"] = "page"
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / "result.json").write_text(
            json.dumps(meta, ensure_ascii=False), encoding="utf-8"
        )
        (job_dir / "converted.md").write_text(result["markdown"], encoding="utf-8")

        tokens_path = job_dir / "tokens" / f"{page}.json"
        n_tokens = len(json.loads(tokens_path.read_text(encoding="utf-8"))["tokens"]) if tokens_path.exists() else 0
        print(f"[{doc_id}] wrote {job_dir.relative_to(PROJECT_ROOT)} ({n_tokens} tokens)")


if __name__ == "__main__":
    main()
