#!/usr/bin/env python
"""Typeface covariates for the numeral stratum — measured before anything is printed.

The mechanism test varies numeral system and holds everything else constant. "Everything
else" cannot include glyph shape: Bengali digits (০১২৩) and Western digits (0123) are
different letterforms, so even inside one font face they differ in ink, proportion and
stroke weight. Those residual differences are irreducible — you cannot equalise them
without distorting one script — so the design measures them instead and carries them as
covariates. That is what lets the analysis separate "the OCR engine is worse at Bengali
numerals" (script effect) from "these particular glyphs are lighter/narrower" (typeface
effect). If this file is missing, that question is unanswerable after the fact, because
the printed pages no longer tell you what the glyphs were supposed to look like.

Everything is reported twice: raw pixels at a canonical em, and normalised per em so the
numbers transfer to whatever point size a page actually used.

  ink_per_em2   coverage-weighted ink area / em^2   (antialiasing counted as partial ink)
  bbox_*_per_em ink bounding box / em               (not the advance width — actual ink)
  stroke_w      median ink run length, horizontal and vertical pooled — a stroke-weight
                proxy that does not need skeletonisation

Usage:  python research/glyph_metrics.py        -> writes research/glyph_metrics.json
Also imported by render_stimuli.py, which re-emits this file on every run and asserts the
font it measured is byte-identical to the font it then renders with.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import freetype

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = PROJECT_ROOT / "research" / "glyph_metrics.json"

BN_DIGITS = "০১২৩৪৫৬৭৮৯"
WE_DIGITS = "0123456789"
EM_PX = 64  # canonical measurement size; normalised fields divide this out


def _median_run(mask: np.ndarray) -> float:
    """Median contiguous ink run, horizontal and vertical runs pooled."""
    lengths = []
    for oriented in (mask, mask.T):
        for line in oriented:
            run = 0
            for on in line:
                if on:
                    run += 1
                elif run:
                    lengths.append(run)
                    run = 0
            if run:
                lengths.append(run)
    return float(np.median(lengths)) if lengths else 0.0


def _glyph(face: freetype.Face, ch: str) -> dict:
    gid = face.get_char_index(ord(ch))
    if gid == 0:
        raise RuntimeError(
            f"{ch!r} (U+{ord(ch):04X}) is not in this face — it would render as .notdef. "
            f"A font used for these stimuli must carry BOTH digit sets itself."
        )
    face.load_glyph(gid, freetype.FT_LOAD_RENDER)
    bm = face.glyph.bitmap
    if not (bm.rows and bm.width):
        raise RuntimeError(f"{ch!r} rasterised to an empty bitmap at em={EM_PX}px.")
    pitch = abs(bm.pitch)
    g = np.array(bm.buffer, dtype=np.uint8).reshape(bm.rows, pitch)[:, :bm.width]

    ink_px = float(g.sum()) / 255.0          # coverage-weighted, so AA counts partially
    stroke = _median_run(g >= 128)
    return {
        "glyph_id": int(gid),
        "ink_px": round(ink_px, 3),
        "ink_per_em2": round(ink_px / (EM_PX * EM_PX), 6),
        "bbox_w_px": int(bm.width),
        "bbox_h_px": int(bm.rows),
        "bbox_w_per_em": round(bm.width / EM_PX, 6),
        "bbox_h_per_em": round(bm.rows / EM_PX, 6),
        "stroke_w_px": round(stroke, 3),
        "stroke_w_per_em": round(stroke / EM_PX, 6),
        "advance_px": round(face.glyph.advance.x / 64.0, 3),
    }


def measure(font_path, face_index: int = 0, font_name: str = None,
            licence: str = None) -> dict:
    """Measure both digit sets in one face. Raises if either set is not fully present."""
    face = freetype.Face(str(font_path), index=face_index)
    face.set_char_size(EM_PX * 64)
    sha = hashlib.sha256(Path(font_path).read_bytes()).hexdigest()

    digits = {"bengali": {ch: _glyph(face, ch) for ch in BN_DIGITS},
              "western": {ch: _glyph(face, ch) for ch in WE_DIGITS}}

    fields = ("ink_per_em2", "bbox_w_per_em", "bbox_h_per_em", "stroke_w_per_em")
    means = {system: {f: round(float(np.mean([g[f] for g in per.values()])), 6)
                      for f in fields}
             for system, per in digits.items()}
    ratio = {f.replace("_per_em2", "").replace("_per_em", ""):
             (round(means["bengali"][f] / means["western"][f], 4)
              if means["western"][f] else None)
             for f in fields}

    return {
        "_README": (
            "Typeface covariates for the numeral stratum. Bengali and Western digits are "
            "different letterforms, so they cannot be made identical inside one face; these "
            "are the residual differences, measured so analysis can separate a script effect "
            "from a typeface effect. ratio_bn_over_we = 1.0 would mean perfectly matched."
        ),
        "measured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generator": "research/glyph_metrics.py",
        "font": {"name": font_name, "path": str(font_path), "face_index": face_index,
                 "sha256": sha, "licence": licence},
        "em_px": EM_PX,
        "method": {
            "ink": "coverage-weighted ink area (sum of the 8-bit alpha bitmap / 255), "
                   "so antialiased edges count as partial ink; normalised by em^2",
            "bbox": "ink bounding box from the rasterised glyph, NOT the advance width",
            "stroke_w": "median contiguous ink run length (binarised at alpha>=128), "
                        "horizontal and vertical runs pooled",
            "why_not_advance": "advance width includes side bearings, which are spacing "
                               "decisions rather than properties of the mark itself",
        },
        "set_means": means,
        "ratio_bn_over_we": ratio,
        "digits": digits,
    }


def main() -> int:
    # Imported lazily so this module stays runnable on its own.
    from render_stimuli import FONT_PATH, FONT_INDEX, FONT_NAME, FONT_LICENCE

    data = measure(FONT_PATH, FONT_INDEX, FONT_NAME, FONT_LICENCE)
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    r = data["ratio_bn_over_we"]
    print(f"{data['font']['name']}  sha256={data['font']['sha256'][:16]}")
    print(f"  Bengali:Western  ink {r['ink']}  width {r['bbox_w']}  "
          f"height {r['bbox_h']}  stroke {r['stroke_w']}")
    print(f"  wrote {OUT_JSON.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
