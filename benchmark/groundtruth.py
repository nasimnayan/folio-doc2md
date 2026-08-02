"""Ground-truth construction and validation — the gate the whole benchmark rests on.

Bad ground truth silently fakes CER, and it can't be patched after the fact, so this
module is conservative: it refuses to trust an auto-extracted page that looks like garbled
font encoding.

Two ground-truth sources (per the manifest `gt_type`):
  * `auto`   — digital PDF text layer via PyMuPDF `get_text(sort=True)` + NFC. **Validated**
               (see is_plausible) and quarantined to groundtruth/_suspect/ if it fails.
  * `manual` — a hand-typed `.txt` (scanned pages); required to exist, errored if missing.

`sort=True` is deliberate: default order is content-stream order, not visual reading order,
which differs in multi-column newspapers. The digital baseline therefore means "agreement
with PyMuPDF sorted order," NOT absolute truth (documented in README).

CLI:
  python -m benchmark.groundtruth --build-digital   # write auto GT, quarantine suspects
  python -m benchmark.groundtruth --validate-gt      # side-by-side render vs text -> HTML
"""

from __future__ import annotations

import argparse
import base64
import csv
import io
import re
import sys
import unicodedata
from pathlib import Path

import fitz

BENCH_DIR = Path(__file__).resolve().parent
MANIFEST = BENCH_DIR / "dataset" / "manifest.csv"
GT_DIR = BENCH_DIR / "dataset" / "groundtruth"
SUSPECT_DIR = GT_DIR / "_suspect"

# Tell-tale glyphs of legacy ASCII-mapped Bangla fonts (Bijoy/SutonnyMJ etc.): the bytes
# extract as Latin + these symbols even though the page *renders* Bangla. A high-Bangla
# ratio alone does NOT catch a partly legacy-encoded page (real finding: gadget2.pdf), so
# we test for this signature explicitly.
LEGACY_SYMBOLS = set("†‡÷©¶•‰„“”‚›‹˜ˆ‘’…¢£¥§¨ª«¬­®¯°±²³´µ·¸¹º»¼½¾")
BANGLA_RE = re.compile(r"[ঀ-৿]")
LATIN_RE = re.compile(r"[A-Za-z]")
WORD_RE = re.compile(r"[A-Za-z]{2,}")
VOWEL_RE = re.compile(r"[aeiouAEIOU]")
PUA_RE = re.compile(r"[-]")
REPL_RE = re.compile(r"�")


# A page that extracts as Latin can be (a) real English or (b) legacy ASCII-mapped Bangla
# (Bijoy/SutonnyMJ) that *renders* Bangla but extracts as gibberish Latin tokens. Real
# English is highly "wordy" (most tokens are pronounceable words with a vowel); Bijoy
# gibberish is not. This separates them where a Bangla-codepoint ratio can't (both have
# zero Bangla codepoints). Real finding: gadget1/gadget3 are Bijoy Gazettes mislabeled EN.
MIN_ENGLISH_WORDINESS = 0.6


def english_wordiness(text: str) -> float:
    """Fraction of Latin tokens that look like real words (have a vowel, sane length)."""
    toks = WORD_RE.findall(text)
    if not toks:
        return 0.0
    good = sum(1 for w in toks if VOWEL_RE.search(w) and len(w) <= 15)
    return good / len(toks)


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


# --- manifest -------------------------------------------------------------------------

def read_manifest(path: Path = MANIFEST) -> list[dict]:
    """Read manifest.csv -> list of row dicts, deriving gt_path and typed fields."""
    rows = []
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not r.get("case_id") or r["case_id"].startswith("#"):
                continue
            r["page"] = int(r["page"])
            r["n_tables"] = int(r.get("n_tables") or 0)
            r["gt_path"] = GT_DIR / r["case_id"] / f"p{r['page']:02d}.txt"
            rows.append(r)
    return rows


def extract_digital(src_path: str, page: int) -> str:
    """PyMuPDF sorted text layer for one page, NFC-normalized."""
    doc = fitz.open(src_path)
    try:
        return nfc(doc[page].get_text(sort=True))
    finally:
        doc.close()


# --- plausibility gate ----------------------------------------------------------------

def is_plausible(text: str, lang: str) -> tuple[bool, str, dict]:
    """Decide whether auto-extracted text is trustworthy ground truth.

    Returns (ok, reason, stats). A `False` routes the page to _suspect/ and out of the
    auto arm until a human confirms or supplies a manual .txt.
    """
    bn = len(BANGLA_RE.findall(text))
    en = len(LATIN_RE.findall(text))
    pua = len(PUA_RE.findall(text))
    repl = len(REPL_RE.findall(text))
    legacy = sum(ch in LEGACY_SYMBOLS for ch in text)
    alpha = bn + en
    stats = {"len": len(text), "bn": bn, "en": en, "pua": pua, "repl": repl, "legacy": legacy}

    if len(text.strip()) < 15 or alpha < 10:
        return False, "almost no extractable text (likely scanned)", stats
    if pua + repl > max(5, 0.02 * len(text)):
        return False, "many unmapped/replacement glyphs (broken encoding)", stats

    # Latin-heavy page with almost no Bangla codepoints: confirm it is REAL English and not
    # Bijoy-as-Latin gibberish. Runs regardless of declared lang — Bijoy fools lang as "EN".
    if en >= 20 and bn < en:
        wordiness = english_wordiness(text)
        stats["wordiness"] = round(wordiness, 2)
        if wordiness < MIN_ENGLISH_WORDINESS:
            return False, (f"low English wordiness {wordiness:.2f} — likely legacy "
                           "Bijoy/ASCII-mapped Bangla or non-text chrome"), stats

    is_bangla_doc = lang in ("BN", "MIX")
    if is_bangla_doc:
        bn_ratio = bn / max(alpha, 1)
        # Legacy ASCII-mapped Bangla: lots of Latin + legacy symbols where Bangla is expected.
        if legacy > 8 and bn_ratio < 0.7:
            return False, "legacy Bijoy/ASCII-mapped font encoding (garbage text layer)", stats
        if bn_ratio < 0.4:
            return False, f"Bangla ratio {bn_ratio:.2f} too low for a {lang} page", stats

    return True, "ok", stats


# --- build ----------------------------------------------------------------------------

def build_digital(rows: list[dict]) -> dict:
    """Write auto GT for every gt_type=auto page; quarantine suspect extractions."""
    SUSPECT_DIR.mkdir(parents=True, exist_ok=True)
    summary = {"written": 0, "suspect": 0, "skipped_manual": 0, "suspects": []}

    for r in rows:
        if r.get("gt_type") != "auto":
            summary["skipped_manual"] += 1
            continue
        text = extract_digital(r["src_path"], r["page"])
        ok, reason, stats = is_plausible(text, r.get("lang", "EN"))
        if not ok:
            sus = SUSPECT_DIR / f"{r['case_id']}_p{r['page']:02d}.txt"
            sus.write_text(f"# SUSPECT: {reason}\n# {stats}\n\n{text}", encoding="utf-8")
            summary["suspect"] += 1
            summary["suspects"].append((r["case_id"], r["page"], reason))
            continue
        r["gt_path"].parent.mkdir(parents=True, exist_ok=True)
        r["gt_path"].write_text(text, encoding="utf-8")
        summary["written"] += 1
    return summary


def load_groundtruth(row: dict) -> str:
    """Return GT text for a manifest row, or raise with a clear instruction if missing."""
    p = row["gt_path"]
    if not p.exists():
        kind = row.get("gt_type", "?")
        raise FileNotFoundError(
            f"Missing ground truth for {row['case_id']} page {row['page']} ({kind}).\n"
            f"  Expected file: {p}\n"
            + ("  Run `python -m benchmark.groundtruth --build-digital` first."
               if kind == "auto"
               else "  Hand-type the correct text for this scanned page into that file (UTF-8).")
        )
    return nfc(p.read_text(encoding="utf-8"))


# --- validation report (eyeball render vs extracted text) -----------------------------

def validate_gt(rows: list[dict], dpi: int = 110) -> Path:
    """Build an HTML page: each auto page rendered next to its extracted text.

    A human spot-checks 2-3 per category to confirm the text layer matches what renders
    (catches font-encoding garbage a heuristic might miss).
    """
    auto = [r for r in rows if r.get("gt_type") == "auto"]
    parts = ["<html><meta charset='utf-8'><body style='font-family:sans-serif'>",
             "<h1>Auto ground-truth validation</h1>",
             "<p>Left = rendered page, right = extracted text. They must match.</p>"]
    for r in auto:
        text = extract_digital(r["src_path"], r["page"])
        ok, reason, _ = is_plausible(text, r.get("lang", "EN"))
        doc = fitz.open(r["src_path"])
        pix = doc[r["page"]].get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72))
        b64 = base64.b64encode(pix.tobytes("png")).decode()
        doc.close()
        flag = "#0a0" if ok else "#c00"
        parts.append(
            f"<hr><h3 style='color:{flag}'>{r['case_id']} p{r['page']} "
            f"[{r['lang']}] — {'OK' if ok else 'SUSPECT: ' + reason}</h3>"
            "<div style='display:flex;gap:16px'>"
            f"<img src='data:image/png;base64,{b64}' style='max-width:48%;border:1px solid #ccc'>"
            f"<pre style='max-width:48%;white-space:pre-wrap;font-size:13px'>"
            f"{_esc(text[:4000])}</pre></div>"
        )
    parts.append("</body></html>")
    out = BENCH_DIR / "results" / "gt_validation.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build / validate benchmark ground truth.")
    ap.add_argument("--build-digital", action="store_true", help="write auto GT for digital pages")
    ap.add_argument("--validate-gt", action="store_true", help="render-vs-text HTML to eyeball")
    args = ap.parse_args(argv)

    rows = read_manifest()
    if args.build_digital:
        s = build_digital(rows)
        print(f"auto GT written: {s['written']}  suspect (quarantined): {s['suspect']}  "
              f"manual rows: {s['skipped_manual']}")
        for cid, pg, reason in s["suspects"]:
            print(f"  SUSPECT {cid} p{pg}: {reason}")
    if args.validate_gt:
        out = validate_gt(rows)
        print(f"validation page: {out}")
    if not (args.build_digital or args.validate_gt):
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
