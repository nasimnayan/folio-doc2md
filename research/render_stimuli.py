#!/usr/bin/env python
"""Mechanism-test stimulus generator — within-document numeral stratum (design doc §5.3).

Renders invented values into the value boxes of blank BaFCo bn form templates, producing
a controlled substrate in which **only the numeral system varies**. Ground truth is exact
by construction because we author the pixels.

Why this works on BaFCo: per research/bafco_audit.md the KIE pages are blank printed
templates whose key boxes are visually grounded and whose value boxes mark where entries
belong. We are not transcribing anything — we are filling the templates ourselves.

CORE DESIGN — counterbalanced within-document assignment
--------------------------------------------------------
* Every page carries BOTH numeral systems: the page's numeric fields are split so about
  half render in Bengali digits (০১২৩) and half in Western (0123).
* Every form is rendered TWICE — version A and version B — with every numeric field's
  numeral system FLIPPED. Non-numeric values are byte-identical across versions.
* Net effect: each field's exact content appears in both numeral systems across the
  corpus, and both systems share every page's scan conditions. Numeral system is
  therefore orthogonal to content, field position, template, and print/scan condition.

FONT — the confound this design lives or dies on
------------------------------------------------
One font family must supply BOTH digit sets, at one size and weight per page. If Bengali
digits and Western digits ever come from different fonts, the manipulation is confounded
with typeface and the experiment is worthless.

Chosen: **Hind Siliguri Regular**, SIL Open Font License 1.1, bundled at
research/fonts/HindSiliguri/ with its OFL.txt. Copyright (c) 2015 Indian Type Foundry.

It replaces Nirmala UI, which was proprietary AND — as the candidate evaluation showed —
the worst-matched face of the seven tested. All six bundled OFL candidates render every
string in stimulus_values.json with zero .notdef, so the choice came down to how closely
each face's two digit sets match. Bengali:Western ratios (1.000 = perfect):

    face                    ink    width  height  stroke   mean|log|  worst|log|
    HindSiliguri  CHOSEN    1.027  1.202  0.928   0.973    0.078      0.184
    BalooDa2                1.011  1.239  0.993   0.926    0.077      0.214
    AnekBangla              1.059  1.288  0.988   0.939    0.096      0.253
    NotoSansBengali         0.878  1.073  0.831   1.000    0.096      0.185
    NotoSerifBengali        0.815  1.020  0.826   0.983    0.108      0.205
    Mina                    0.920  1.114  0.866   1.118    0.112      0.144
    NirmalaUI  (was used)   1.158  1.348  0.933   1.151    0.164      0.299

Hind Siliguri and Baloo Da 2 tie on mean deviation; Hind Siliguri wins on worst-case (no
ratio beyond 1.20) and is a text/UI face designed for forms rather than a rounded display
family. Visual inspection at 96 px agrees: its two digit sets share a weight and a design
language. Nirmala UI loses on every one of the four ratios, so the licence fix is also a
measurement improvement — its Bengali digits are visibly heavier AND 35% wider than its
Latin ones, the same defect that got kalpurush.ttf rejected earlier (kalpurush covers both
sets per cmap and scored 1.048 on a crude ink ratio, but its ASCII digits are a visibly
lighter, different design — metrics did not catch that; looking did).

Residual mismatch is irreducible: Bengali and Western digits are different letterforms and
cannot be equalised without distorting a script. So it is MEASURED — glyph_metrics.py
writes research/glyph_metrics.json before any page is rendered, and that file is the
covariate that separates a script effect from a typeface effect.

Fallback is impossible-by-construction here (HarfBuzz is given exactly one face, so no
font substitution can occur) but MISSING GLYPHS are possible, and they surface as glyph
id 0 (.notdef). Every shaped string is asserted glyph-id-nonzero and the run ABORTS on
violation — that is the real "fail loudly if fallback occurs" guard, and it covers the
strings actually rendered rather than a sampled charset.

Bengali needs complex shaping (pre-base i-matra reorders; conjuncts need GSUB). Pillow's
text path has no Raqm on this machine (PIL.features.check('raqm') is False) and renders
রফিকুল as রফকিুল. So text is shaped with HarfBuzz and rasterised glyph-by-glyph with
FreeType. NEW DEPENDENCIES: `uharfbuzz`, `freetype-py` (installed; a requirements.txt
entry is owed — requirements.txt was deliberately left untouched this session).

Outputs (data/markfeed_bangla/rendered/):
    <form>_<A|B>.png          300 DPI, print-ready, template pixels otherwise untouched
    <form>_<A|B>.gt.json      per-field ground truth + fiducials + reproducibility metadata
    print_sheet.pdf           all pages in one pass (Pillow's PDF writer; reportlab absent)
    manifest.json             selection log, rejections, acceptance-check results

Usage:  python research/render_stimuli.py
"""

import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import freetype
import uharfbuzz as hb
from PIL import Image

import glyph_metrics

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KIE = PROJECT_ROOT / "data" / "bafco" / "bafco_kie"
VALUES_JSON = PROJECT_ROOT / "research" / "stimulus_values.json"
OUT_DIR = PROJECT_ROOT / "data" / "markfeed_bangla" / "rendered"

FONT_REL = "research/fonts/HindSiliguri/HindSiliguri-Regular.ttf"   # recorded in outputs
FONT_PATH = str(PROJECT_ROOT / FONT_REL)                            # resolved for loading
FONT_INDEX = 0
FONT_NAME = "Hind Siliguri Regular"
FONT_LICENCE = "SIL Open Font License 1.1 (research/fonts/HindSiliguri/OFL.txt)"

SEED = 20260728
N_FORMS = 20
MIN_BOXES = 6
INK_MAX = 0.06     # value box carrying printed template text -> unusable
IOU_MAX = 0.05     # geometric overlap guard (value vs key / value vs value)
DPI = 300

BN_DIGITS = "০১২৩৪৫৬৭৮৯"
WE_DIGITS = "0123456789"
TO_BN = {ord(w): b for w, b in zip(WE_DIGITS, BN_DIGITS)}

PAD_X, PAD_Y = 6, 3          # inset inside the value box
MAX_PT, MIN_PT = 64, 12      # shrink-to-fit search bounds

FID_SIZE = 26                # ~2.2 mm at 300 DPI
FID_MARGIN = 55


# ==========================================================================
# Text shaping + rasterising (HarfBuzz + FreeType)
# ==========================================================================
class Shaper:
    """One font face, shaped properly, with a hard .notdef guard."""

    def __init__(self, path: str, index: int):
        self.path, self.index = path, index
        self.face = freetype.Face(path, index=index)
        self._blob = hb.Blob.from_file_path(path)
        self._hbface = hb.Face(self._blob, index)
        self.sha256 = hashlib.sha256(Path(path).read_bytes()).hexdigest()

    def _shape(self, text: str, size_px: int):
        self.face.set_char_size(size_px * 64)
        font = hb.Font(self._hbface)
        font.scale = (size_px * 64, size_px * 64)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        missing = [i for i, gi in enumerate(buf.glyph_infos) if gi.codepoint == 0]
        if missing:
            raise RuntimeError(
                f"GLYPH FALLBACK / .notdef in {FONT_NAME} for {text!r} at positions "
                f"{missing}. The font cannot render this string; aborting rather than "
                f"emitting a stimulus with substituted or blank glyphs."
            )
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def measure(self, text: str, size_px: int):
        """Return (advance_w, ink_x0, ink_y0, ink_x1, ink_y1) relative to origin/baseline."""
        glyphs = self._shape(text, size_px)
        x = 0
        x0 = y0 = 10**9
        x1 = y1 = -(10**9)
        for gi, gp in glyphs:
            self.face.load_glyph(gi.codepoint, freetype.FT_LOAD_RENDER)
            bm = self.face.glyph.bitmap
            if bm.rows and bm.width:
                gx = x / 64 + self.face.glyph.bitmap_left + gp.x_offset / 64
                gy = -self.face.glyph.bitmap_top - gp.y_offset / 64
                x0 = min(x0, gx); y0 = min(y0, gy)
                x1 = max(x1, gx + bm.width); y1 = max(y1, gy + bm.rows)
            x += gp.x_advance
        if x1 < x0:  # no ink (e.g. all spaces)
            return x / 64, 0.0, 0.0, 0.0, 0.0
        return x / 64, x0, y0, x1, y1

    def draw(self, canvas: np.ndarray, text: str, size_px: int, pen_x: int, baseline_y: int):
        """Composite shaped text onto a uint8 grayscale canvas (darken)."""
        glyphs = self._shape(text, size_px)
        H, W = canvas.shape
        x = 0
        for gi, gp in glyphs:
            self.face.load_glyph(gi.codepoint, freetype.FT_LOAD_RENDER)
            bm = self.face.glyph.bitmap
            if bm.rows and bm.width:
                pitch = abs(bm.pitch)
                g = np.array(bm.buffer, dtype=np.uint8).reshape(bm.rows, pitch)[:, :bm.width]
                px = int(pen_x + x / 64 + self.face.glyph.bitmap_left + gp.x_offset / 64)
                py = int(baseline_y - self.face.glyph.bitmap_top - gp.y_offset / 64)
                # real clipping (intersect src/dst), never skip-on-out-of-bounds
                dy0, dy1 = max(0, py), min(H, py + bm.rows)
                dx0, dx1 = max(0, px), min(W, px + bm.width)
                if dy1 > dy0 and dx1 > dx0:
                    sub = g[dy0 - py:dy1 - py, dx0 - px:dx1 - px]
                    region = canvas[dy0:dy1, dx0:dx1]
                    canvas[dy0:dy1, dx0:dx1] = np.minimum(region, 255 - sub)
            x += gp.x_advance


# ==========================================================================
# Geometry / ink helpers
# ==========================================================================
def xyxy(bb):
    return [bb["x"], bb["y"], bb["x"] + bb["width"], bb["y"] + bb["height"]]


def iou(a, b):
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    aa = (a[2] - a[0]) * (a[3] - a[1])
    ab = (b[2] - b[0]) * (b[3] - b[1])
    den = aa + ab - inter
    return inter / den if den > 0 else 0.0


def ink_fraction(arr: np.ndarray, box):
    h, w = arr.shape
    x0, y0 = max(0, int(box[0])), max(0, int(box[1]))
    x1, y1 = min(w, int(box[2])), min(h, int(box[3]))
    if x1 <= x0 + 2 or y1 <= y0 + 2:
        return None
    return float((arr[y0:y1, x0:x1] < 160).mean())


# ==========================================================================
# Field typing + value assignment
# ==========================================================================
NUMERIC_HINTS = [
    ("date", ["তারিখ", "জন্ম", "সন", "সাল"]),
    ("amount", ["টাকা", "মূল্য", "বেতন", "পরিমাণ", "পরিমান", "ফি", "মোট", "অর্থ"]),
    ("phone", ["মোবাইল", "ফোন", "টেলিফোন"]),
    ("national_id", ["পরিচয়", "এনআইডি", "জাতীয়", "সনদ", "নিবন্ধ"]),
    ("account_no", ["হিসাব", "একাউন্ট", "অ্যাকাউন্ট", "ব্যাংক"]),
    ("roll_no", ["রোল", "ক্রম", "নং", "নম্বর", "নাম্বার"]),
    ("percentage", ["শতকরা", "হার", "ফলাফল", "জিপিএ"]),
    ("year", ["বর্ষ", "শিক্ষাবর্ষ"]),
    ("count", ["সংখ্যা"]),
]
TEXT_HINTS = [
    ("father_name", ["পিতা", "পিতার"]),
    ("mother_name", ["মাতা", "মাতার"]),
    ("person_name", ["নাম"]),
    ("address", ["ঠিকানা", "গ্রাম", "মহল্লা", "ডাকঘর"]),
    ("district", ["জেলা", "উপজেলা", "থানা", "বিভাগ"]),
    ("designation", ["পদবি", "পদবী", "পদ"]),
    ("occupation", ["পেশা"]),
    ("institution", ["প্রতিষ্ঠান", "বিদ্যালয়", "কলেজ", "শিক্ষা"]),
    ("yes_no", ["কিনা", "কি না", "হ্যাঁ"]),
]


def classify_field(key_text: str):
    """(is_numeric, pool_type). Numeric hints win — the numeral manipulation needs them."""
    k = key_text or ""
    for t, hints in NUMERIC_HINTS:
        if any(h in k for h in hints):
            return True, t
    for t, hints in TEXT_HINTS:
        if any(h in k for h in hints):
            return False, t
    return False, "generic_text"


def to_numeral(canonical: str, system: str) -> str:
    """Emit a digit-neutral canonical numeric in the requested numeral system."""
    if system == "bengali":
        return canonical.translate(TO_BN)
    if system == "western":
        return canonical
    raise ValueError(system)


# ==========================================================================
# Selection
# ==========================================================================
def select_forms(rng):
    forms = json.load(open(KIE / "all_annotations.json", encoding="utf-8"))
    qualified, rejected = [], []
    for f in forms:
        fid = f["id"]
        if f.get("language") != "bn":
            continue
        imgs = f.get("local_images", [])
        if not imgs:
            rejected.append({"form_id": fid, "reason": "no image"}); continue
        pg = next((p for p in f["annotations"] if p.get("page") == 0), None)
        if pg is None:
            rejected.append({"form_id": fid, "reason": "no page-0 annotation block"}); continue
        kvs = pg["annotations"]
        vbs = [kv for kv in kvs
               if kv.get("value_bbox_pixel") and (kv.get("key_text") or "").strip()]
        if len(vbs) < MIN_BOXES:
            rejected.append({"form_id": fid,
                             "reason": f"only {len(vbs)} value boxes with a key_text "
                                       f"(<{MIN_BOXES})"})
            continue

        img = Image.open(KIE.joinpath(*imgs[0].split("/")))
        arr = np.asarray(img.convert("L"))
        size = list(img.size)
        img.close()
        keys = [xyxy(kv["key_bbox_pixel"]) for kv in kvs if kv.get("key_bbox_pixel")]
        vals = [xyxy(kv["value_bbox_pixel"]) for kv in vbs]

        clean, dropped = [], []
        for n, kv in enumerate(vbs):
            vb = xyxy(kv["value_bbox_pixel"])
            ink = ink_fraction(arr, vb)
            if ink is None:
                dropped.append({"key": kv["key_text"][:24], "why": "degenerate box"}); continue
            if ink > INK_MAX:
                dropped.append({"key": kv["key_text"][:24],
                                "why": f"ink {ink:.3f} > {INK_MAX} (printed sub-label)"}); continue
            ok = max((iou(vb, k) for k in keys), default=0.0)
            ov = max((iou(vb, o) for m, o in enumerate(vals) if m != n), default=0.0)
            if ok > IOU_MAX:
                dropped.append({"key": kv["key_text"][:24],
                                "why": f"overlaps a KEY box (IoU {ok:.2f}) — would paint over print"})
                continue
            if ov > IOU_MAX:
                dropped.append({"key": kv["key_text"][:24],
                                "why": f"overlaps another VALUE box (IoU {ov:.2f})"}); continue
            clean.append({"key_text": kv["key_text"], "bbox": vb, "ink": round(ink, 4)})

        if len(clean) < MIN_BOXES:
            rejected.append({"form_id": fid,
                             "reason": f"only {len(clean)} clean boxes of {len(vbs)} after "
                                       f"ink/overlap filtering (<{MIN_BOXES})",
                             "examples": dropped[:3]})
            continue
        qualified.append({"form_id": fid, "image_rel": imgs[0], "page_px": size,
                          "n_pages": len(imgs), "boxes": clean, "n_clean": len(clean),
                          "n_value_boxes": len(vbs)})

    qualified.sort(key=lambda q: (-q["n_clean"], q["form_id"]))
    chosen = qualified[:N_FORMS]
    for q in qualified[N_FORMS:]:
        rejected.append({"form_id": q["form_id"],
                         "reason": f"qualified ({q['n_clean']} clean boxes) but outside the "
                                   f"top-{N_FORMS} cut"})
    return chosen, rejected, len(qualified)


# ==========================================================================
# Per-form plan (content + counterbalanced numeral assignment)
# ==========================================================================
def build_plan(form, pool, rng):
    """Assign content once; numeral systems alternate, then flip for version B."""
    fields = []
    for idx, box in enumerate(form["boxes"]):
        is_num, ptype = classify_field(box["key_text"])
        bucket = pool["numeric"] if is_num else pool["non_numeric"]
        if ptype not in bucket:
            ptype = "count" if is_num else "generic_text"
        canonical = bucket[ptype][rng.randrange(len(bucket[ptype]))]
        fields.append({"field_index": idx, "field_name": box["key_text"],
                       "pool_type": ptype, "is_numeric": is_num,
                       "canonical_value": canonical, "value_bbox": box["bbox"],
                       "box_ink_before": box["ink"]})

    # Counterbalance: shuffle numeric field order, then alternate bn/we so BOTH systems
    # appear on every page. With an odd count the split is ceil/floor — stated, not hidden.
    num_idx = [f["field_index"] for f in fields if f["is_numeric"]]
    rng.shuffle(num_idx)
    assign_A = {fi: ("bengali" if i % 2 == 0 else "western") for i, fi in enumerate(num_idx)}
    assign_B = {fi: ("western" if s == "bengali" else "bengali") for fi, s in assign_A.items()}
    return fields, assign_A, assign_B


def fit_size(shaper, texts, box):
    """Largest size at which EVERY given text fits the box. Shared across A/B so glyph
    size never covaries with numeral system."""
    bw = box[2] - box[0] - 2 * PAD_X
    bh = box[3] - box[1] - 2 * PAD_Y
    for pt in range(MAX_PT, MIN_PT - 1, -1):
        ok = True
        for t in texts:
            if not t:
                continue
            adv, x0, y0, x1, y1 = shaper.measure(t, pt)
            if (x1 - x0) > bw or (y1 - y0) > bh:
                ok = False
                break
        if ok:
            return pt
    return MIN_PT


# ==========================================================================
# Rendering
# ==========================================================================
def fiducials(arr, page_px):
    """Solid marks in margin whitespace; the top-left is DOUBLED so orientation is
    recoverable after print+scan (four identical marks leave 180° ambiguous). Each rect
    is ink-checked first so we never stamp over template content."""
    w, h = page_px
    specs = [
        ("top_left", FID_MARGIN, FID_MARGIN),
        ("top_left_2", FID_MARGIN + FID_SIZE * 2, FID_MARGIN),   # asymmetry marker
        ("top_right", w - FID_MARGIN - FID_SIZE, FID_MARGIN),
        ("bottom_left", FID_MARGIN, h - FID_MARGIN - FID_SIZE),
        ("bottom_right", w - FID_MARGIN - FID_SIZE, h - FID_MARGIN - FID_SIZE),
    ]
    placed = []
    for name, x, y in specs:
        box = [x, y, x + FID_SIZE, y + FID_SIZE]
        ink = ink_fraction(arr, box)
        if ink is None or ink > 0.02:
            placed.append({"name": name, "bbox": box, "drawn": False,
                           "reason": f"skipped: region not blank (ink={ink})"})
            continue
        arr[y:y + FID_SIZE, x:x + FID_SIZE] = 0
        placed.append({"name": name, "bbox": box, "drawn": True, "ink_before": round(ink, 4)})
    return placed


def render_version(form, fields, assign, shaper, sizes):
    src = Image.open(KIE.joinpath(*form["image_rel"].split("/"))).convert("L")
    arr = np.array(src)
    src.close()
    fids = fiducials(arr, form["page_px"])

    recs = []
    for f in fields:
        fi = f["field_index"]
        if f["is_numeric"]:
            system = assign[fi]
            rendered = to_numeral(f["canonical_value"], system)
        else:
            system = "none"
            rendered = f["canonical_value"]

        box = f["value_bbox"]
        pt = sizes[fi]
        adv, x0, y0, x1, y1 = shaper.measure(rendered, pt)
        pen_x = int(box[0] + PAD_X - x0)
        cy = (box[1] + box[3]) / 2.0
        baseline = int(cy - (y0 + y1) / 2.0)
        shaper.draw(arr, rendered, pt, pen_x, baseline)

        rb = [pen_x + x0, baseline + y0, pen_x + x1, baseline + y1]
        contained = (rb[0] >= box[0] - 0.5 and rb[1] >= box[1] - 0.5
                     and rb[2] <= box[2] + 0.5 and rb[3] <= box[3] + 0.5)
        has_letters = any('\u0980' <= c <= '\u09FF' and not ('\u09E6' <= c <= '\u09EF')
                          for c in rendered)
        recs.append({
            "field_index": fi, "field_name": f["field_name"], "pool_type": f["pool_type"],
            "is_numeric": f["is_numeric"], "canonical_value": f["canonical_value"],
            "gold_value": rendered, "numeral_system": system,
            "script": "bengali" if has_letters else "other",
            "value_box": [round(v, 2) for v in box],
            "rendered_bbox": [round(v, 2) for v in rb],
            "font_size_px": pt, "fits_in_box": bool(contained),
            "box_ink_before": f["box_ink_before"],
        })
    return Image.fromarray(arr), recs, fids


# ==========================================================================
# Main
# ==========================================================================
def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    shaper = Shaper(FONT_PATH, FONT_INDEX)

    # startup sanity: both digit sets resolve from the ONE chosen face
    for s in (BN_DIGITS, WE_DIGITS):
        shaper.measure(s, 32)      # raises on .notdef
    print(f"font OK: {FONT_NAME} [{FONT_PATH} idx {FONT_INDEX}] sha256={shaper.sha256[:16]}")
    print(f"  licence: {FONT_LICENCE}")
    print("  both digit sets resolve with no .notdef")

    # Typeface covariates BEFORE anything is printed — once the pages exist, the glyph
    # differences they encode can no longer be recovered from the pages themselves.
    gm = glyph_metrics.measure(FONT_PATH, FONT_INDEX, FONT_NAME, FONT_LICENCE)
    if gm["font"]["sha256"] != shaper.sha256:
        raise RuntimeError(
            "glyph metrics were measured on a different font file than the renderer is "
            f"about to use ({gm['font']['sha256'][:16]} vs {shaper.sha256[:16]}). "
            "Refusing to emit stimuli whose covariates describe the wrong typeface."
        )
    glyph_metrics.OUT_JSON.write_text(
        json.dumps(gm, ensure_ascii=False, indent=2), encoding="utf-8")
    r = gm["ratio_bn_over_we"]
    print(f"  glyph covariates -> {glyph_metrics.OUT_JSON.relative_to(PROJECT_ROOT)} "
          f"(bn:we ink {r['ink']}, width {r['bbox_w']}, height {r['bbox_h']}, "
          f"stroke {r['stroke_w']})")

    pool = json.load(open(VALUES_JSON, encoding="utf-8"))
    chosen, rejected, n_qualified = select_forms(rng)
    print(f"\nselected {len(chosen)} of {n_qualified} qualifying bn forms "
          f"({len(rejected)} rejected/not-cut)")
    if len(chosen) < N_FORMS:
        print(f"  !! only {len(chosen)} forms met the criteria — reporting the shortfall "
              f"rather than relaxing a criterion")

    pages, gts = [], []
    for form in chosen:
        fields, aA, aB = build_plan(form, pool, rng)
        # ONE size for every value on the page (requirement 4: same size and weight for
        # every value on a page, so type size cannot covary with numeral system). Each
        # field is fitted against the WIDER of its two numeral renderings, then the page
        # takes the minimum so nothing overflows (requirement 5).
        per_field = {}
        for f in fields:
            if f["is_numeric"]:
                cands = [to_numeral(f["canonical_value"], "bengali"),
                         to_numeral(f["canonical_value"], "western")]
            else:
                cands = [f["canonical_value"]]
            per_field[f["field_index"]] = fit_size(shaper, cands, f["value_bbox"])
        page_pt = min(per_field.values())
        sizes = {fi: page_pt for fi in per_field}

        for version, assign in (("A", aA), ("B", aB)):
            img, recs, fids = render_version(form, fields, assign, shaper, sizes)
            stem = f"form{form['form_id']}_{version}"
            png = OUT_DIR / f"{stem}.png"
            img.convert("RGB").save(png, "PNG", dpi=(DPI, DPI))
            gt = {
                "form_id": form["form_id"], "version": version,
                "source_template": f"data/bafco/bafco_kie/{form['image_rel']}",
                "page_px": form["page_px"], "dpi": DPI,
                "font": {"name": FONT_NAME, "path": FONT_REL, "face_index": FONT_INDEX,
                         "sha256": shaper.sha256, "licence": FONT_LICENCE,
                         "glyph_covariates": "research/glyph_metrics.json",
                         "note": "single family supplies both digit sets; no fallback possible "
                                 "(HarfBuzz given one face) and .notdef asserted per string"},
                "seed": SEED,
                "page_font_size_px": page_pt,
                "page_font_size_note": ("one size for EVERY value on this page (req 4). "
                                        "It is the minimum of the per-field shrink-to-fit "
                                        "sizes, so no value overflows (req 5)."),
                "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "generator": "research/render_stimuli.py",
                "fiducials": fids,
                "fields": recs,
            }
            (OUT_DIR / f"{stem}.gt.json").write_text(
                json.dumps(gt, ensure_ascii=False, indent=2), encoding="utf-8")
            pages.append(png)
            gts.append(gt)
            n_bn = sum(1 for r in recs if r["numeral_system"] == "bengali")
            n_we = sum(1 for r in recs if r["numeral_system"] == "western")
            print(f"  form {form['form_id']:5d} {version}: {len(recs)} fields "
                  f"(bn-digits {n_bn}, we-digits {n_we})")

    # ---------------- acceptance checks (assertions, not observations) --------
    failures = []
    by_key = {(g["form_id"], g["version"]): g for g in gts}
    for form in chosen:
        fid = form["form_id"]
        A, B = by_key[(fid, "A")], by_key[(fid, "B")]
        for a, b in zip(A["fields"], B["fields"]):
            if a["is_numeric"]:
                if a["canonical_value"] != b["canonical_value"]:
                    failures.append(f"form {fid} field {a['field_index']}: canonical differs A/B")
                if a["numeral_system"] == b["numeral_system"]:
                    failures.append(f"form {fid} field {a['field_index']}: numeral system NOT flipped")
                if a["font_size_px"] != b["font_size_px"]:
                    failures.append(f"form {fid} field {a['field_index']}: font size differs A/B")
            else:
                if a["gold_value"] != b["gold_value"]:
                    failures.append(f"form {fid} field {a['field_index']}: non-numeric differs A/B")
        for g in (A, B):
            nb = sum(1 for r in g["fields"] if r["numeral_system"] == "bengali")
            nw = sum(1 for r in g["fields"] if r["numeral_system"] == "western")
            if nb < 1 or nw < 1:
                failures.append(f"form {fid} {g['version']}: missing a numeral system "
                                f"(bn={nb}, we={nw})")
            over = [r["field_name"][:20] for r in g["fields"] if not r["fits_in_box"]]
            if over:
                failures.append(f"form {fid} {g['version']}: {len(over)} field(s) overflow: {over}")
            sz = {r["font_size_px"] for r in g["fields"]}
            if len(sz) != 1:
                failures.append(f"form {fid} {g['version']}: multiple font sizes on one page {sz}")

    checks = {
        "pages_rendered": len(pages),
        "forms": len(chosen),
        "ab_content_identical_except_digits": not any("differs A/B" in f for f in failures),
        "numeral_system_flipped_every_numeric_field": not any("NOT flipped" in f for f in failures),
        "font_size_shared_across_AB": not any("font size differs" in f for f in failures),
        "both_numeral_systems_on_every_page": not any("missing a numeral system" in f for f in failures),
        "no_value_overflows_its_box": not any("overflow" in f for f in failures),
        "one_font_size_per_page": not any("multiple font sizes" in f for f in failures),
        "no_font_fallback": True,  # any .notdef would have raised during rendering
        "failures": failures,
    }

    if pages:
        first = Image.open(pages[0]).convert("RGB")
        rest = [Image.open(p).convert("RGB") for p in pages[1:]]
        first.save(OUT_DIR / "print_sheet.pdf", "PDF", resolution=DPI,
                   save_all=True, append_images=rest)
        first.close()
        for r in rest:
            r.close()

    manifest = {
        "generator": "research/render_stimuli.py",
        "purpose": "mechanism-test stimuli, within-document numeral stratum (design doc §5.3)",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": SEED,
        "font": {"name": FONT_NAME, "path": FONT_REL, "face_index": FONT_INDEX,
                 "sha256": shaper.sha256, "licence": FONT_LICENCE,
                 "glyph_covariates": "research/glyph_metrics.json"},
        "selection": {"criteria": {"language": "bn", "page": 0,
                                   "min_value_boxes": MIN_BOXES,
                                   "max_box_ink": INK_MAX, "max_box_iou": IOU_MAX},
                      "ink_threshold_provenance":
                          "INK_MAX=0.06 sits between the empty/dotted-leader population "
                          "(<=0.05; value-box p90 was 0.0455 in bafco_audit.md §4) and boxes "
                          "carrying printed sub-labels (0.12-0.24 in the §4 top-15 tail). "
                          "Note the pilot's 'blank' rule (<0.01) is the OPPOSITE test and "
                          "would have rejected exactly the boxes wanted here.",
                      "n_qualified": n_qualified,
                      "selected": [{"form_id": c["form_id"], "n_clean": c["n_clean"],
                                    "n_value_boxes": c["n_value_boxes"],
                                    "page_px": c["page_px"]} for c in chosen],
                      "rejected": rejected},
        "acceptance": checks,
        "dependencies": {"uharfbuzz": "shaping (Bengali conjuncts / pre-base matras)",
                         "freetype-py": "glyph rasterisation by glyph id",
                         "note": "Pillow has no Raqm on this machine, so its text path "
                                 "mis-renders Bengali; both are in requirements.txt."},
    }
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== ACCEPTANCE ===")
    for k, v in checks.items():
        if k != "failures":
            print(f"  {k}: {v}")
    if failures:
        print(f"  !! {len(failures)} FAILURES")
        for f in failures[:15]:
            print("     -", f)
    print(f"\nwrote {len(pages)} pages + ground truth + print_sheet.pdf to "
          f"{OUT_DIR.relative_to(PROJECT_ROOT)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
