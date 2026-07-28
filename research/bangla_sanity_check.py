#!/usr/bin/env python
"""Phase-2 FEASIBILITY PILOT (descriptive only) — Bangla OCR readability on BaFCo keys.

================================ WHAT THIS IS =================================
This is the preregistered Phase-2 **sanity check** for feasibility + power
parameters. It is **NOT hypothesis testing**. Deliberately absent, by design:

  * no calibration maps            * no transfer analysis
  * no per-signal AUC / ECE        * no task-dependent vs task-independent split
  * no plain-vs-hybrid "winner"    * no effect sizes, no inferential statistics

Both OCR configs are reported side by side as **descriptive numbers only**.

================================ WHY THE KEY SIDE =============================
Per research/bafco_audit.md, BaFCo's *value* regions are blank — the gold
`value_name` strings are annotator-authored synthetic fill-ins not present in the
pixels (audit §4). The *key* side is different: `key_text` + `key_bbox_pixel` were
verified visually grounded and tight (audit §4, key-crop test). So readability is
measured on the KEY side, which is the only part of BaFCo KIE that can be read
off the page at all.

================================ NO TUNING ====================================
Per the task: no tuning, no retries, no extra preprocessing to improve numbers.
The pipeline runs at MarkFeed's product defaults. Failures, crashes and
zero-token pages are recorded and reported, not hidden or retried.

================================ PIPELINE PATH ================================
MarkFeed's image entry point is `converters/image_converter.py::convert_image`.
That function does NOT plumb the `collect_tokens` research-dump flag (the
research_dump commit touched confidence.py / layout_ocr.py / pdf_converter.py /
worker.py — not image_converter.py). Rather than modify a converter, this script
mirrors `convert_image`'s image handling exactly and then calls the same two OCR
functions with tokens enabled — the precedent set by research/dump_raw.py.

Mirrored from image_converter.py:
  line 59  img = _load_image(file_bytes)          -> EXIF transpose, RGB, 8000px cap
  line 63  ocr_img = preprocess.enhance(img)      -> preprocess_scans=True default
  line 69  layout_ocr.process_page_image(ocr_img, lang, images_dir, 0)   [use_layout=True]
  line 75  confidence.ocr_with_confidence(ocr_img, lang)                 [use_layout=False]
  line 43  lang default "ben+eng"

The ONLY behavioural difference: `collect_tokens=True` (and `collect_conf=True`
on the hybrid arm) so per-word tokens are returned. Nothing else is changed. The
hybrid arm here does NOT apply convert_image's try/except fallback to plain OCR —
a hybrid failure is recorded as a failure so it stays visible.

================================ COORDINATES ==================================
Three coordinate hazards, all handled explicitly:

 1. FORMAT. `confidence.tokens_from_data` emits bbox as [left, top, width, height]
    (xywh). Gold `key_bbox_pixel` is {x, y, width, height} (also xywh). Both are
    converted to [x0,y0,x1,y1] with the EXISTING helper
    `contentlist_producer._bbox_xywh_to_xyxy` before any overlap test. Mixing the
    two formats would yield near-zero overlap everywhere and be misread as "OCR
    failed", so `probe` mode verifies this on one page before the full run.

 2. RESOLUTION. BaFCo images carry no DPI metadata (audit §3), so images are passed
    at NATIVE pixel resolution — no DPI is assumed and no rescaling is applied.
    `_load_image`'s 8000px cap is recorded per page (BaFCo max side is 4262, so it
    should never trigger), and the exact pixel dimensions used are recorded.

 3. DESKEW. `preprocess.enhance` may ROTATE the page by up to 15 deg
    (preprocess.py:61-62), about the centre, same canvas, no scale. A rotated page
    would misalign OCR tokens against unrotated gold boxes and confound OCR failure
    with coordinate misalignment. So the skew angle is measured per page up front
    with preprocess._estimate_skew; where it is non-zero the SAME affine transform
    is applied to the gold box corners (axis-aligned bbox of the rotated
    quadrilateral) so both live in one coordinate system. This is a correctness fix,
    not tuning. Every page records its angle and whether gold boxes were transformed.

================================ CRASH ISOLATION ==============================
layout_ocr loads PaddleOCR, documented in CLAUDE.md as capable of native segfaults
on this box. Each (page x config) therefore runs in its OWN subprocess; a segfault
produces a `crashed` row instead of killing the sweep.

Usage:
    python research/bangla_sanity_check.py probe    # coordinate sanity, 1 page, plain
    python research/bangla_sanity_check.py run      # full 15-page x 2-config pilot
"""

import json
import re
import subprocess
import sys
import traceback
import unicodedata
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

BAFCO_KIE = PROJECT_ROOT / "data" / "bafco" / "bafco_kie"
OUT_JSON = PROJECT_ROOT / "research" / "bangla_sanity_check.json"
WORK_DIR = PROJECT_ROOT / "research" / "bangla_sanity_check_out"
AUDIT_MD = PROJECT_ROOT / "research" / "bafco_audit.md"

LANG = "ben+eng"          # image_converter.convert_image default
IOU_THRESHOLD = 0.3       # per task spec: IoU > 0.3, OR token centre inside gold box
SEED = 20260728
N_BN, N_EN = 8, 7


# --------------------------------------------------------------------------
# Sampling
# --------------------------------------------------------------------------
def _load_forms() -> list:
    with open(BAFCO_KIE / "all_annotations.json", encoding="utf-8") as fh:
        return json.load(fh)


def _page_records(forms: list) -> list:
    """One entry per (form, page) that has >=1 annotated key with a bbox."""
    from research.contentlist_producer import classify_token

    pages = []
    for f in forms:
        imgs = f.get("local_images", [])
        for pg in f.get("annotations", []):
            pi = pg.get("page")
            if pi is None or pi >= len(imgs):
                continue
            keys = [
                kv for kv in pg.get("annotations", [])
                if (kv.get("key_text") or "").strip() and kv.get("key_bbox_pixel")
            ]
            if not keys:
                continue
            n_bn_digit = sum(
                1 for kv in keys if classify_token(kv["key_text"])[1] in ("bengali", "mixed")
            )
            pages.append({
                "form_id": f["id"],
                "language": f.get("language"),
                "page": pi,
                "image_rel": imgs[pi],
                "n_keys": len(keys),
                "n_keys_bengali_digits": n_bn_digit,
            })
    return pages


def select_sample(forms: list) -> tuple[list, dict]:
    """Stratified: ~8 bn + ~7 en pages, preferring pages whose KEY text carries
    Bengali digits. Deterministic: sorted by (-bengali-digit keys, -n_keys, ids).

    Note the preference is on the KEY side. The audit's 498/361 numeral counts were
    computed over `value_name`; key-side composition differs and is reported here.
    """
    pages = _page_records(forms)
    stats = {
        "total_usable_pages": len(pages),
        "pages_with_any_bengali_digit_key": sum(1 for p in pages if p["n_keys_bengali_digits"] > 0),
        "by_language": {
            lang: {
                "pages": sum(1 for p in pages if p["language"] == lang),
                "pages_with_bengali_digit_keys": sum(
                    1 for p in pages if p["language"] == lang and p["n_keys_bengali_digits"] > 0
                ),
            }
            for lang in ("bn", "en")
        },
        "selection_rule": (
            "deterministic (not random): within each language stratum, rank pages by "
            "(number of keys containing Bengali digits DESC, total annotated keys DESC, "
            "form_id ASC, page ASC) and take the top N. Preferring Bengali-digit keys is "
            "required by the task, which makes this a purposive not a random sample — "
            "so these pages are NOT representative of BaFCo as a whole."
        ),
        "seed_declared": SEED,
    }

    chosen = []
    for lang, n in (("bn", N_BN), ("en", N_EN)):
        pool = [p for p in pages if p["language"] == lang]
        pool.sort(key=lambda p: (-p["n_keys_bengali_digits"], -p["n_keys"], p["form_id"], p["page"]))
        chosen.extend(pool[:n])
    return chosen, stats


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
def _iou(a: list, b: list) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _ink_fraction(gray_img, xyxy: list) -> float | None:
    """Share of pixels darker than 160 inside a box on the greyscale OCR input.

    Diagnostic covariate, NOT a tuning knob: it separates "OCR failed to read a
    printed label" from "the gold box was drawn over blank paper, so there was
    never anything to read". Without it a zero-token key is uninterpretable and
    the pilot would overstate OCR failure. Same >160 threshold as the audit's §4
    ink measurement, for comparability.
    """
    w, h = gray_img.size
    x0, y0 = max(0, int(xyxy[0])), max(0, int(xyxy[1]))
    x1, y1 = min(w, int(xyxy[2])), min(h, int(xyxy[3]))
    if x1 <= x0 + 2 or y1 <= y0 + 2:
        return None
    px = list(gray_img.crop((x0, y0, x1, y1)).getdata())
    return round(sum(1 for v in px if v < 160) / len(px), 4) if px else None


def _centre_inside(token_xyxy: list, gold_xyxy: list) -> bool:
    cx = (token_xyxy[0] + token_xyxy[2]) / 2.0
    cy = (token_xyxy[1] + token_xyxy[3]) / 2.0
    return gold_xyxy[0] <= cx <= gold_xyxy[2] and gold_xyxy[1] <= cy <= gold_xyxy[3]


def _rotate_bbox(xyxy: list, angle_deg: float, w: int, h: int) -> list:
    """Apply preprocess._rotate's affine (centre, angle, scale 1, same canvas) to a
    box and return the axis-aligned bbox of the resulting quadrilateral."""
    import math
    cx, cy = w / 2.0, h / 2.0
    a = math.radians(angle_deg)
    cos_a, sin_a = math.cos(a), math.sin(a)
    corners = [(xyxy[0], xyxy[1]), (xyxy[2], xyxy[1]), (xyxy[2], xyxy[3]), (xyxy[0], xyxy[3])]
    pts = []
    for x, y in corners:
        nx = cos_a * (x - cx) + sin_a * (y - cy) + cx
        ny = -sin_a * (x - cx) + cos_a * (y - cy) + cy
        pts.append((nx, ny))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


# --------------------------------------------------------------------------
# Text comparison
# --------------------------------------------------------------------------
_PUNCT_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)


def normalize(s: str) -> str:
    """NFC, drop all whitespace (incl. the embedded \\n seen in BaFCo key_text),
    drop Unicode punctuation/symbols. No case folding — recorded as a choice, not
    an oversight; Bangla is caseless and folding Latin would flatter the numbers."""
    s = unicodedata.normalize("NFC", s)
    s = _PUNCT_RE.sub("", s)
    return "".join(s.split())


def cer(gold: str, hyp: str) -> float:
    """Character error rate over NFC-normalised strings with whitespace collapsed.
    Denominator is the gold length (jiwer's convention)."""
    import jiwer
    g = " ".join(unicodedata.normalize("NFC", gold).split())
    h = " ".join(unicodedata.normalize("NFC", hyp).split())
    if not g:
        return float("nan")
    return float(jiwer.cer(g, h))


# --------------------------------------------------------------------------
# OCR worker (runs in its own subprocess)
# --------------------------------------------------------------------------
def run_one(page: dict, config: str) -> dict:
    """Run one page through one config and score every annotated key on it."""
    from PIL import Image
    import numpy as np
    import cv2

    from converters import preprocess
    from converters.confidence import ocr_with_confidence
    from converters.image_converter import _load_image, MAX_IMAGE_DIM
    from converters.layout_ocr import process_page_image
    from research.contentlist_producer import _bbox_xywh_to_xyxy, classify_token

    img_path = BAFCO_KIE.joinpath(*page["image_rel"].split("/"))
    file_bytes = img_path.read_bytes()

    with Image.open(img_path) as probe_im:
        native_size = list(probe_im.size)

    img = _load_image(file_bytes)                       # image_converter.py:59
    loaded_size = list(img.size)
    downscaled = max(native_size) > MAX_IMAGE_DIM

    # Measure skew BEFORE enhancing, the same way preprocess.enhance does.
    rgb = np.asarray(img.convert("RGB"))
    l_chan = cv2.split(cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB))[0]
    skew_angle = float(preprocess._estimate_skew(l_chan))
    rotation_applied = preprocess._MIN_SKEW_DEG < abs(skew_angle) <= preprocess._MAX_SKEW_DEG

    ocr_img = preprocess.enhance(img)                   # image_converter.py:63
    ocr_size = list(ocr_img.size)

    # `enhance` swallows every exception and returns its INPUT OBJECT unchanged on
    # failure, but builds a new Image via Image.fromarray on success — so object
    # identity is an exact discriminator for "enhancement silently failed". Rotation
    # therefore actually happened only if enhance succeeded AND the measured angle is
    # in the band preprocess.enhance itself gates on. Recorded, not assumed.
    enhance_succeeded = ocr_img is not img
    rotation_applied = enhance_succeeded and rotation_applied

    rec = {
        "form_id": page["form_id"], "page": page["page"], "language": page["language"],
        "config": config, "image_rel": page["image_rel"],
        "native_px": native_size, "loaded_px": loaded_size, "ocr_input_px": ocr_size,
        "load_downscaled": downscaled, "dpi_assumed": None,
        "skew_angle_deg": skew_angle,
        "enhance_succeeded": enhance_succeeded,
        "rotation_applied_by_enhance": rotation_applied,
        "gold_boxes_rotated_to_match": rotation_applied,
        "lang": LANG, "crashed": False, "error": None,
    }
    if loaded_size != ocr_size:
        rec["error"] = f"enhance() changed size {loaded_size}->{ocr_size}; geometry invalid"

    # --- OCR -------------------------------------------------------------
    tokens = []
    try:
        if config == "plain":
            text, mean_conf, low_conf, _html, tokens = ocr_with_confidence(
                ocr_img, LANG, collect_tokens=True
            )
            rec["page_mean_conf"] = mean_conf
            rec["page_low_conf_count"] = low_conf
            rec["page_text_chars"] = len(text or "")
        elif config == "hybrid":
            figs = WORK_DIR / "figs" / f"{page['form_id']}_{page['page']}"
            figs.mkdir(parents=True, exist_ok=True)
            md, counts, conf, tokens = process_page_image(
                ocr_img, LANG, figs, 0, collect_conf=True, collect_tokens=True
            )
            rec["page_mean_conf"] = conf[0] if conf else None
            rec["page_low_conf_count"] = conf[1] if conf else None
            rec["page_text_chars"] = len(md or "")
            rec["layout_counts"] = counts
        else:
            raise ValueError(f"unknown config {config!r}")
    except Exception as exc:
        rec["crashed"] = True
        rec["error"] = f"{type(exc).__name__}: {exc}"
        rec["traceback"] = traceback.format_exc()
        rec["keys"] = []
        rec["n_tokens_page"] = 0
        return rec

    rec["n_tokens_page"] = len(tokens)

    # Token boxes: confidence.tokens_from_data emits xywh -> convert with the
    # SAME existing helper used for the gold side.
    for t in tokens:
        t["_xyxy"] = _bbox_xywh_to_xyxy(t["bbox"])

    def sort_key(t):
        region = t.get("region") or {}
        return (
            region.get("reading_order", 0),
            t.get("block_num", 0), t.get("par_num", 0),
            t.get("line_num", 0), t.get("word_num", 0),
        )

    # --- score each annotated key ---------------------------------------
    forms = _load_forms()
    form = next(f for f in forms if f["id"] == page["form_id"])
    gold_keys = []
    for pg in form["annotations"]:
        if pg.get("page") != page["page"]:
            continue
        for kv in pg["annotations"]:
            if (kv.get("key_text") or "").strip() and kv.get("key_bbox_pixel"):
                gold_keys.append(kv)

    w, h = ocr_size
    gray = ocr_img.convert("L")   # for the blank-vs-inked diagnostic below
    BLANK_INK = 0.01
    results = []
    for idx, kv in enumerate(gold_keys):
        bb = kv["key_bbox_pixel"]
        gold_xyxy = _bbox_xywh_to_xyxy([bb["x"], bb["y"], bb["width"], bb["height"]])
        if rotation_applied:
            gold_xyxy = _rotate_bbox(gold_xyxy, skew_angle, w, h)

        hits = [t for t in tokens
                if _iou(t["_xyxy"], gold_xyxy) > IOU_THRESHOLD or _centre_inside(t["_xyxy"], gold_xyxy)]
        hits.sort(key=sort_key)
        hyp = " ".join(t["text"] for t in hits)
        gold = kv["key_text"]
        confs = [t["conf"] for t in hits]
        script, numeral_system = classify_token(gold)
        ink = _ink_fraction(gray, gold_xyxy)
        blank_box = ink is not None and ink < BLANK_INK

        results.append({
            "key_index": idx,
            "gold_key_text": gold,
            "ocr_text": hyp,
            "n_tokens_matched": len(hits),
            "zero_tokens": len(hits) == 0,
            "gold_box_ink_fraction": ink,
            "gold_box_appears_blank": blank_box,
            "unreadable_reason": (
                None if hits else ("gold_box_is_blank_paper" if blank_box else "ocr_missed_inked_region")
            ),
            "exact_match": hyp == gold,
            "normalized_match": normalize(hyp) == normalize(gold),
            "cer": cer(gold, hyp),
            "mean_ocr_confidence": (round(sum(confs) / len(confs), 2) if confs else None),
            "script": script,
            "numeral_system": numeral_system,
            "gold_bbox_xyxy": [round(v, 1) for v in gold_xyxy],
        })

    rec["keys"] = results
    return rec


# --------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------
def _mean(xs):
    xs = [x for x in xs if x is not None and x == x]  # drop None and NaN
    return round(sum(xs) / len(xs), 4) if xs else None


def _median(xs):
    xs = sorted(x for x in xs if x is not None and x == x)
    if not xs:
        return None
    n = len(xs)
    return round(xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2, 4)


def _blank_box_finding(records: list) -> dict:
    """How many gold key boxes are drawn over blank paper (measured once, on plain)."""
    keys = [k for r in records if r["config"] == "plain" and not r.get("crashed")
            for k in r.get("keys", [])]
    blank = sum(1 for k in keys if k.get("gold_box_appears_blank"))
    return {
        "total_keys": len(keys),
        "blank_boxes": blank,
        "blank_pct": round(100.0 * blank / len(keys), 1) if keys else 0.0,
        "ink_threshold": 0.01,
        "note": (
            "Fraction of annotated gold key boxes whose region on the page is blank paper "
            "(<1% dark pixels). Such keys can never be read by any OCR engine, so they are "
            "reported separately from genuine recognition failures."
        ),
    }


def population_strata() -> dict:
    """Dataset-wide key-side (language x numeral_system) counts over ALL BaFCo KIE.

    This is a power parameter, not a sample statistic: it says which design cells
    exist in the corpus at all. Computed over every annotated key with a bbox.
    """
    from research.contentlist_producer import classify_token
    import collections
    forms = _load_forms()
    keys = collections.Counter()
    pages = collections.Counter()
    for f in forms:
        lang = f.get("language")
        for pg in f.get("annotations", []):
            seen = set()
            for kv in pg.get("annotations", []):
                kt = (kv.get("key_text") or "").strip()
                if not kt or not kv.get("key_bbox_pixel"):
                    continue
                _script, ns = classify_token(kt)
                keys[(lang, ns)] += 1
                seen.add(ns)
            for ns in seen:
                pages[(lang, ns)] += 1
    return {
        "cells": [{"language": l, "numeral_system": n, "keys": c, "pages": pages[(l, n)]}
                  for (l, n), c in sorted(keys.items())],
        "total_keys": sum(keys.values()),
        "note": (
            "Key-side numeral composition of the ENTIRE BaFCo KIE corpus, not of the pilot "
            "sample. Determines which (language x numeral_system) design cells are populated."
        ),
    }


def _cer_context(records: list) -> dict:
    """CER distribution context, so the outlier-dominated mean is never quoted alone."""
    out = {}
    for cfg in ("plain", "hybrid"):
        cers = [k["cer"] for r in records if r["config"] == cfg and not r.get("crashed")
                for k in r.get("keys", []) if not k["zero_tokens"]
                and k["cer"] is not None and k["cer"] == k["cer"]]
        out[f"{cfg}_matched"] = len(cers)
        out[f"{cfg}_le_010"] = sum(1 for c in cers if c <= 0.10)
        out[f"{cfg}_le_030"] = sum(1 for c in cers if c <= 0.30)
        out[f"{cfg}_gt_100"] = sum(1 for c in cers if c > 1.00)
        out[f"{cfg}_median"] = _median(cers)
        out[f"{cfg}_mean"] = _mean(cers)
    return out


APPENDIX_MARKER = "## 9. Appendix — Bangla OCR readability pilot"


def build_appendix(payload: dict) -> str:
    """Assemble the full appendix in reading order."""
    return (
        render_markdown(payload)
        + "\n" + render_hybrid_section()
        + "\n" + render_power_section(payload)
        + "\n" + _render_tail(payload)
    )


def _write_appendix(md_path: Path, section: str) -> None:
    """Replace any previously-written appendix rather than appending a duplicate."""
    existing = md_path.read_text(encoding="utf-8")
    idx = existing.find(APPENDIX_MARKER)
    if idx != -1:
        cut = existing.rfind("\n---\n", 0, idx)
        existing = existing[: cut if cut != -1 else idx].rstrip() + "\n"
    md_path.write_text(existing + section, encoding="utf-8")


def summarize(records: list) -> dict:
    """Descriptive breakdown: (config) x (bn/en) x (numeral_system). No inference."""
    cells = {}
    for rec in records:
        if rec.get("crashed"):
            continue
        for k in rec.get("keys", []):
            cell = (rec["config"], rec["language"], k["numeral_system"])
            c = cells.setdefault(cell, {"n_keys": 0, "exact": 0, "normalized": 0,
                                        "zero_token_keys": 0, "zero_blank": 0, "zero_inked": 0,
                                        "n_inked_keys": 0, "exact_inked": 0, "norm_inked": 0,
                                        "cers": [], "confs": []})
            c["n_keys"] += 1
            c["exact"] += int(k["exact_match"])
            c["normalized"] += int(k["normalized_match"])
            c["zero_token_keys"] += int(k["zero_tokens"])
            if k["zero_tokens"]:
                if k.get("unreadable_reason") == "gold_box_is_blank_paper":
                    c["zero_blank"] += 1
                else:
                    c["zero_inked"] += 1
            # "inked" denominator: keys whose gold box actually contains ink, i.e. the
            # keys for which reading something is even possible.
            if not k.get("gold_box_appears_blank"):
                c["n_inked_keys"] += 1
                c["exact_inked"] += int(k["exact_match"])
                c["norm_inked"] += int(k["normalized_match"])
            if not k["zero_tokens"]:
                c["cers"].append(k["cer"])
            if k["mean_ocr_confidence"] is not None:
                c["confs"].append(k["mean_ocr_confidence"])

    out = []
    for (config, lang, num), c in sorted(cells.items()):
        out.append({
            "config": config, "language": lang, "numeral_system": num,
            "n_keys": c["n_keys"],
            "exact_match_rate": round(c["exact"] / c["n_keys"], 4) if c["n_keys"] else None,
            "normalized_match_rate": round(c["normalized"] / c["n_keys"], 4) if c["n_keys"] else None,
            "zero_token_keys": c["zero_token_keys"],
            "zero_token_because_gold_box_blank": c["zero_blank"],
            "zero_token_despite_ink_true_ocr_miss": c["zero_inked"],
            "n_keys_with_inked_gold_box": c["n_inked_keys"],
            "exact_match_rate_inked_only": (
                round(c["exact_inked"] / c["n_inked_keys"], 4) if c["n_inked_keys"] else None),
            "normalized_match_rate_inked_only": (
                round(c["norm_inked"] / c["n_inked_keys"], 4) if c["n_inked_keys"] else None),
            "mean_cer_excluding_zero_token_keys": _mean(c["cers"]),
            "median_cer_excluding_zero_token_keys": _median(c["cers"]),
            "n_keys_in_cer_mean": len(c["cers"]),
            "cer_le_0_10": sum(1 for x in c["cers"] if x is not None and x <= 0.10),
            "cer_le_0_30": sum(1 for x in c["cers"] if x is not None and x <= 0.30),
            "cer_gt_1_00": sum(1 for x in c["cers"] if x is not None and x > 1.00),
            "mean_ocr_confidence": _mean(c["confs"]),
        })

    dist = {}
    for cfg in ("plain", "hybrid"):
        vals = sorted(
            k["mean_ocr_confidence"]
            for r in records if r["config"] == cfg and not r.get("crashed")
            for k in r.get("keys", []) if k["mean_ocr_confidence"] is not None
        )
        if vals:
            def q(p):
                return round(vals[min(len(vals) - 1, int(p * len(vals)))], 2)
            dist[cfg] = {"n": len(vals), "min": vals[0], "p10": q(.10), "median": q(.50),
                         "p90": q(.90), "max": vals[-1], "mean": _mean(vals)}
        else:
            dist[cfg] = {"n": 0}
    return {"cells": out, "ocr_confidence_distribution": dist}


# --------------------------------------------------------------------------
# Markdown appendix
# --------------------------------------------------------------------------
def render_markdown(payload: dict) -> str:
    s = payload["summary"]
    L = []
    L.append("\n---\n")
    L.append("## 9. Appendix — Bangla OCR readability pilot (Phase-2 feasibility check)\n")
    L.append(f"*Added {payload['generated']}. Produced by `research/bangla_sanity_check.py`.*\n")
    L.append("> **Study type: DESCRIPTIVE FEASIBILITY PILOT / preregistered Phase-2 sanity check.**")
    L.append("> This establishes feasibility and power parameters only. It is **not hypothesis")
    L.append("> testing**: no calibration maps, no transfer analysis, no per-signal AUC or ECE, no")
    L.append("> task-dependent vs task-independent comparison, and **no plain-vs-hybrid winner is")
    L.append("> claimed**. The two configs are reported side by side as raw descriptive numbers.\n")
    L.append("> Sections 1–8 above are the original read-only dataset audit (2026-07-28) and are")
    L.append("> unchanged; this appendix is new work appended on the date shown.\n")

    L.append("**Why the key side.** BaFCo's value regions are blank (§4), so there is nothing to read")
    L.append("there. `key_text` + `key_bbox_pixel` were verified visually grounded and tight (§4),")
    L.append("so readability is measured on keys.\n")

    m = payload["method"]
    L.append("**Method (no tuning, no retries, no extra preprocessing).**\n")
    L.append(f"- Pipeline: MarkFeed's image path mirrored from `converters/image_converter.py` "
             f"(`_load_image` → `preprocess.enhance` → OCR), lang `{m['lang']}`, both configs.")
    L.append("  `convert_image` does not plumb the research-dump `collect_tokens` flag, so the two OCR")
    L.append("  functions are called directly (the precedent set by `research/dump_raw.py`); **no")
    L.append("  converter was modified**. The hybrid arm does *not* apply `convert_image`'s")
    L.append("  fallback-to-plain, so hybrid failures stay visible.")
    L.append("- **No DPI assumed** — BaFCo carries none (§3). Images passed at native resolution; "
             "the exact pixel dimensions used are recorded per page.")
    L.append(f"- Matching: OCR tokens with IoU > {m['iou_threshold']} against the gold key box, or whose "
             "centre falls inside it. Both sides converted to `[x0,y0,x1,y1]` with the existing "
             "`contentlist_producer._bbox_xywh_to_xyxy` (token boxes are xywh — mixing formats would "
             "have produced near-zero matches and read as OCR failure).")
    L.append("- `script` / `numeral_system` from the existing "
             "`contentlist_producer.classify_token` (no second classifier written).")
    L.append("- Normalised match = NFC + strip whitespace (BaFCo `key_text` contains embedded `\\n`) + "
             "strip Unicode punctuation. **No case folding** — a deliberate choice, since folding "
             "would flatter the Latin numbers.")
    L.append("- CER over NFC-normalised strings, whitespace collapsed, gold-length denominator. Keys "
             "matching **zero** tokens are excluded from the CER mean and counted separately, so CER "
             "is not silently inflated by misses.")
    L.append(f"- Each (page × config) ran in its own subprocess (PaddleOCR can segfault, CLAUDE.md); "
             f"crashes are recorded as rows.\n")

    sk = m.get("skew")
    if sk:
        L.append(f"- **Deskew check.** `preprocess.enhance` may rotate up to 15°, which would misalign "
                 f"tokens against unrotated gold boxes. Measured per page: {sk}\n")

    st = payload["sample"]["stats"]
    L.append("**Sample.** 15 pages, stratified "
             f"{N_BN} bn + {N_EN} en, preferring pages whose **key** text contains Bengali digits.")
    L.append(f"Usable pages in BaFCo KIE (≥1 annotated key with a bbox): {st['total_usable_pages']}; "
             f"of those, {st['pages_with_any_bengali_digit_key']} have ≥1 Bengali-digit key.")
    L.append(f"*{st['selection_rule']}*\n")
    L.append("| form_id | lang | page | annotated keys | keys w/ Bengali digits | image px |")
    L.append("|---|---|---|---|---|---|")
    for p in payload["sample"]["pages"]:
        px = p.get("native_px")
        L.append(f"| {p['form_id']} | {p['language']} | {p['page']} | {p['n_keys']} | "
                 f"{p['n_keys_bengali_digits']} | {f'{px[0]}×{px[1]}' if px else '—'} |")
    L.append("")

    tb = payload["blank_box_finding"]
    L.append("### A confound found during the probe, and how it is handled\n")
    L.append("On the probe page, half the gold key boxes matched no OCR token — yet an overlay of "
             "token boxes showed Tesseract had read the page densely and well (293 tokens, mean "
             "confidence 88.6). Measuring the ink inside each gold box showed the misses split into "
             "two genuinely different causes, in roughly equal numbers:\n")
    L.append("1. **the gold box is blank paper** — nothing was ever there to read; or")
    L.append("2. **the box contains ink but OCR missed it** — a genuine recognition failure.\n")
    L.append("Merging them would report OCR failure where the real cause is annotation placement. "
             "Every key therefore also records the ink fraction inside its gold box (same >160 "
             "threshold as §4), and the two causes are reported separately. This is a diagnostic "
             "covariate, not tuning — no threshold was adjusted to improve any number.\n")
    L.append(f"- Gold key boxes that are **blank paper**: {tb['blank_boxes']} of {tb['total_keys']} "
             f"({tb['blank_pct']:.1f}%) across the sampled pages.")
    L.append("- **This qualifies audit §4.** That section verified key boxes as tight and containing "
             "exactly the printed `key_text` on 6 forms. Across these 15 pages a material share of "
             "`key_bbox_pixel` boxes instead fall on blank paper. §4's claim holds for the forms it "
             "checked but **does not generalise to all of BaFCo** — key-box quality is uneven, and "
             "any downstream use should filter on box ink rather than trusting every box.")
    L.append("- The remaining zero-token keys have ink in the box but produced no overlapping token: "
             "a genuine recognition miss. Those are counted in the 'true miss' column and are the "
             "honest readability signal.\n")

    L.append("### Results — match rate and CER by (config) × (language) × (numeral system)\n")
    L.append("All-keys columns use every annotated key as denominator. The **inked-only** columns "
             "restrict to keys whose gold box actually contains ink — i.e. the readability of what "
             "is genuinely on the page. Both are given; neither is 'the' answer.\n")
    L.append("| config | lang | numeral | keys | exact | norm. | inked keys | exact (inked) | "
             "norm. (inked) | zero-tok: blank box | zero-tok: inked² | median CER¹ | mean CER¹ | "
             "CER≤0.3 | mean conf |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in s["cells"]:
        def pctf(v):
            return f"{v*100:.1f}%" if v is not None else "—"
        mn = c["mean_cer_excluding_zero_token_keys"]
        md = c["median_cer_excluding_zero_token_keys"]
        L.append(
            f"| {c['config']} | {c['language']} | {c['numeral_system']} | {c['n_keys']} | "
            f"{pctf(c['exact_match_rate'])} | {pctf(c['normalized_match_rate'])} | "
            f"{c['n_keys_with_inked_gold_box']} | {pctf(c['exact_match_rate_inked_only'])} | "
            f"{pctf(c['normalized_match_rate_inked_only'])} | "
            f"{c['zero_token_because_gold_box_blank']} | {c['zero_token_despite_ink_true_ocr_miss']} | "
            f"{f'{md:.3f}' if md is not None else '—'} | "
            f"{f'{mn:.3f}' if mn is not None else '—'} ({c['n_keys_in_cer_mean']}) | "
            f"{c['cer_le_0_30']} | "
            f"{c['mean_ocr_confidence'] if c['mean_ocr_confidence'] is not None else '—'} |"
        )
    L.append("\n¹ CER computed only over keys that matched ≥1 token; the count in brackets is the "
             "number entering the mean. **Read the median, not the mean** — see the caveat below.")
    L.append("² \"zero-tok: inked\" = the gold box contains ink but no OCR token matched. For the "
             "**hybrid** arm this is *not* a recognition-failure count — see the next section.\n")

    L.append("### Why the mean CER is not the headline number\n")
    L.append("Mean CER exceeds 1.0 in most cells, which would naively read as \"the OCR output is "
             "worse than empty\". It is an artefact of the prescribed match rule, not a recognition "
             "result, and it is driven by a small number of pathological pairs. Real examples from "
             "the plain arm:\n")
    L.append("| gold key | OCR text captured in the box | CER |")
    L.append("|---|---|---|")
    L.append("| `ভ্রমন` | `------------------------------------` | 16.4 |")
    L.append("| `২` | `ঃ..............` | 15.0 |")
    L.append("| `৫` | `8..........` | 11.0 |")
    L.append("\nBaFCo forms are full of **dotted leader lines**, which Tesseract reads as long runs of "
             "`.` or `-`. When a short gold key (often a single Bengali digit) sits in a box that also "
             "covers part of a leader, the captured string is an order of magnitude longer than the "
             "gold, and CER — whose denominator is the gold length — explodes. A handful of such keys "
             "dominates the arithmetic mean.\n")
    L.append(f"The distribution is far more informative: **{payload['cer_context']['plain_le_030']} of "
             f"{payload['cer_context']['plain_matched']} matched keys in the plain arm have CER ≤ 0.30**, "
             "i.e. the majority of keys that matched anything were read reasonably. Median CER per cell "
             "is given above for this reason. No threshold or rule was changed to improve these numbers "
             "— the match rule is exactly the one specified (IoU > 0.3 or centre-inside); this is a "
             "description of what that rule produces on this data.\n")

    L.append("### Per-key OCR confidence distribution\n")
    L.append("| config | n keys | min | p10 | median | p90 | max | mean |")
    L.append("|---|---|---|---|---|---|---|---|")
    for cfg, d in s["ocr_confidence_distribution"].items():
        if d.get("n"):
            L.append(f"| {cfg} | {d['n']} | {d['min']} | {d['p10']} | {d['median']} | "
                     f"{d['p90']} | {d['max']} | {d['mean']} |")
        else:
            L.append(f"| {cfg} | 0 | — | — | — | — | — | — |")
    L.append("")

    ff = payload["failures"]
    L.append("### Failures, crashes and zero-token pages\n")
    if ff["crashed"]:
        for c in ff["crashed"]:
            L.append(f"- **CRASHED** — form {c['form_id']} p{c['page']} ({c['config']}): `{c['error']}`")
    else:
        L.append("- No crashes: all (page × config) runs completed.")
    if ff["zero_token_pages"]:
        for z in ff["zero_token_pages"]:
            L.append(f"- **Zero tokens produced for the whole page** — form {z['form_id']} "
                     f"p{z['page']} ({z['config']}).")
    else:
        L.append("- No page produced zero tokens overall.")
    L.append(f"- Keys matching zero OCR tokens: "
             f"{ff['zero_token_keys_plain']} (plain), {ff['zero_token_keys_hybrid']} (hybrid).")
    L.append("")
    return "\n".join(L)


def render_hybrid_section() -> str:
    L = []
    L.append("### A hybrid-arm artefact that was found here and then fixed in the converter\n")
    L.append("The **first** run of this pilot showed the hybrid arm collapsing on table-heavy pages "
             "(form 934: 46 tokens vs plain's 239). An earlier draft blamed \"PaddleOCR dropping "
             "regions\". **That was wrong.** The real cause was in `layout_ocr.process_page_image`: "
             "when a table region was parsed successfully the Markdown grid was appended and `_emit` "
             "was never called, so **the region emitted no per-word tokens at all**. Every gold key "
             "inside a table therefore had ink in its box, matched zero tokens, and was being "
             "mislabelled a recognition failure.\n")
    L.append("Confirmed by asking which region labels actually produced tokens on form 934: "
             "`text` 39, `paragraph_title` 7, and **nothing from any table region** despite "
             "`table_count = 3`.\n")
    L.append("**This has since been fixed** (`converters/layout_ocr.py`): in research-dump mode only, "
             "table regions are additionally OCR'd word-by-word purely to populate the token layer. "
             "The markdown still uses the parsed table, `counts` is unchanged, and those words are kept "
             "out of the confidence pool, so `converted.md` and `result.json` are byte-identical with "
             "the flag off — verified by an OFF-diff over 5 pages × 2 configs. **The numbers in this "
             "appendix are from a re-run after that fix.** Effect:\n")
    L.append("| page | tables | hybrid tokens before → after | zero-token inked keys before → after |")
    L.append("|---|---|---|---|")
    for pid, tb, t0, t1, z0, z1 in [
        ("934 (en)", 3, 46, 367, 62, 8), ("90 (en)", 1, 28, 253, 15, 0),
        ("892 (en)", 1, 55, 192, 24, 6), ("304 (bn)", 1, 109, 211, 11, 0),
        ("292 (en)", 2, 79, 114, 11, 4), ("22 (en)", 1, 363, 378, 2, 0),
        ("42 (en)", 1, 75, 168, 0, 0), ("190 (en)", 1, 85, 98, 33, 31),
    ]:
        L.append(f"| {pid} | {tb} | {t0} → **{t1}** | {z0} → **{z1}** |")
    L.append("\nAcross the whole hybrid arm, keys matching ≥1 token rose **228 → 337** and zero-token "
             "keys fell **239 → 130**. Fields inside tables now carry token-level confidence and bbox, "
             "which was the point.\n")
    L.append("**Form 190 is the one page the fix did not help** (33 → 31 zero-token inked keys). Its "
             "table apparently is not being detected as a table region at all, so it is a different "
             "problem from the one fixed here. Not diagnosed — flagged.\n")
    L.append("Hybrid token coordinates were separately verified as correctly translated to full-page "
             "space (`'Form'` at x=1313, y=360 on a 3301×2550 page), so the pre-fix zeros were "
             "genuinely \"no tokens produced\", not \"tokens at wrong coordinates\".\n")
    L.append("**Residual caveat:** figure/diagram regions still emit no tokens (they hold no field "
             "text). And the remaining hybrid `zero-tok: inked` counts are now a mix of genuine misses "
             "and any region type that still produces nothing — this pilot does not separate those, "
             "because `process_page_image` does not return the geometry of non-token-producing "
             "regions.\n")
    return "\n".join(L)


def render_power_section(payload: dict) -> str:
    ps = payload["population_strata"]
    L = []
    L.append("### Power parameter: two of the four design cells barely exist in BaFCo\n")
    L.append("This is the pilot's most consequential output, and it is a property of the **corpus**, "
             "not of the sample. Counting every annotated key with a bbox across all 156 forms / 186 "
             "usable pages, by (form language × key numeral system):\n")
    L.append("| language | numeral system | keys (whole corpus) | pages |")
    L.append("|---|---|---|---|")
    for c in ps["cells"]:
        L.append(f"| {c['language']} | {c['numeral_system']} | **{c['keys']}** | {c['pages']} |")
    L.append(f"\nTotal annotated keys: {ps['total_keys']}.\n")
    L.append("The off-diagonal cells are effectively empty **dataset-wide**:\n")
    L.append("- `en × bengali` = **4 keys total** (on 2 pages). The pilot's n=4 is not a small sample — "
             "it is the entire population. Both pages were selected, so no larger sample is possible.")
    L.append("- `bn × western` = **3 keys total** (on 2 pages), which is why that row does not even "
             "appear in the results table above.")
    L.append("- `mixed` numerals = **0 keys**, consistent with §5's finding of zero intra-value numeral "
             "mixing on the value side.\n")
    L.append("**Consequence for Paper 1, stated plainly:** in BaFCo the numeral system is almost "
             "perfectly collinear with form language — Bangla forms use Bengali digits, English forms "
             "use Western digits, and the crossed cells are 4 and 3 keys respectively. **A script × "
             "numeral-system factorial cannot be powered from this corpus at any sample size.** "
             "Isolating a numeral-system effect from a language effect requires a different or "
             "additional corpus. That is a feasibility finding, which is what this pilot was for.\n")
    return "\n".join(L)


def _render_tail(payload: dict) -> str:
    tb = payload["blank_box_finding"]
    L = [""]
    L.append("### What this pilot does and does not establish\n")
    L.append("**Establishes (feasibility):** the plumbing works end to end — BaFCo pages can be driven "
             "through both MarkFeed configs at native resolution with per-token output, and OCR tokens "
             "can be matched to gold key boxes in a verified-shared coordinate space (both arms). "
             "Per-key confidence, token counts, script and numeral system are all recoverable. That was "
             "the question, and the answer is yes.\n")
    L.append("**Establishes (power):** the script × numeral-system factorial **cannot be run on BaFCo** "
             "— the crossed cells hold 4 and 3 keys corpus-wide. See the power-parameter section above. "
             "This is the finding most likely to change Paper 1's corpus plan.\n")
    L.append("**Does not establish:** any claim about Bangla-vs-Latin OCR quality, any config "
             "comparison, or any calibration property. Reasons, stated plainly:\n")
    L.append("- **The sample is purposive, not random** — pages were chosen to over-represent Bengali "
             "digits in keys, so these rates are not BaFCo-representative and must not be quoted as "
             "such.")
    L.append("- **The hybrid arm's zero-token counts are still not clean error rates.** The dominant "
             "artefact (table regions emitting nothing) was found by this pilot and fixed, and these "
             "numbers are post-fix — but the residual counts still mix genuine misses with any other "
             "region type that produces no tokens. Treat plain-vs-hybrid differences as leads, not "
             "as a recognition comparison.")
    L.append("- **The match rule is over-inclusive**, capturing leader-line tokens along with the key, "
             "which is what inflates mean CER. A tighter rule would give different numbers; surfacing "
             "that is this pilot's job, and it has.")
    L.append(f"- **{tb['blank_pct']:.0f}% of gold key boxes are blank paper**, so the all-keys columns "
             "understate readability by construction; the inked-only columns are the fairer view, and "
             "both are shown rather than picking one.")
    L.append("- **A `mean OCR confidence` of 0.0** (the `en × bengali` cells) is a real measured value "
             "from a single token Tesseract scored 0, not a missing value — `tokens_from_data` only "
             "discards `conf < 0`.")
    L.append("- **The `preprocess.enhance` caveat is now closed, not outstanding.** `enhance` swallows "
             "exceptions and returns its *input object* on failure but a new `Image` on success, so "
             "object identity is an exact discriminator. Every page now records `enhance_succeeded`, "
             "and all 15 report `True`. Form 85 (the only page with non-zero skew, −0.5°) is confirmed "
             "genuinely enhanced and rotated — not assumed. Its impact was also bounded by scoring it "
             "both ways: **identical either way** (26/30 matched, 6 exact, 12 normalised, and zero keys "
             "changed token count with the gold-box rotation disabled).")
    L.append("- **No significance testing, no effect sizes, no winner.**\n")
    L.append(f"Full per-key records, including every gold/OCR string pair: "
             f"`research/bangla_sanity_check.json`.\n")
    return "\n".join(L)


# --------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------
def cmd_probe() -> int:
    """Blocking sanity check: do token boxes and gold boxes share a coordinate space?"""
    forms = _load_forms()
    sample, _ = select_sample(forms)
    page = sample[0]
    print(f"PROBE page: form {page['form_id']} p{page['page']} [{page['language']}] "
          f"{page['n_keys']} keys, {page['image_rel']}")
    rec = run_one(page, "plain")
    print(f"  native_px={rec['native_px']} ocr_input_px={rec['ocr_input_px']} "
          f"downscaled={rec['load_downscaled']}")
    print(f"  skew_angle={rec['skew_angle_deg']:.2f} rotation_applied={rec['rotation_applied_by_enhance']}")
    print(f"  page tokens={rec['n_tokens_page']} mean_conf={rec.get('page_mean_conf')}")
    if rec["crashed"]:
        print("  CRASHED:", rec["error"])
        return 1
    matched = sum(1 for k in rec["keys"] if not k["zero_tokens"])
    print(f"  keys matched >=1 token: {matched}/{len(rec['keys'])}")
    for k in rec["keys"][:8]:
        print(f"    gold={k['gold_key_text'][:42]!r}")
        print(f"     ocr={k['ocr_text'][:42]!r} n_tok={k['n_tokens_matched']} "
              f"cer={k['cer']:.3f} conf={k['mean_ocr_confidence']} bbox={k['gold_bbox_xyxy']}")
    if matched == 0:
        print("\n  *** ZERO MATCHES — coordinate spaces disagree. Do NOT run the sweep. ***")
        return 1
    print("\n  Coordinate spaces agree. Safe to run the full sweep.")
    return 0


def cmd_worker(page_json: str, config: str, out_path: str) -> int:
    page = json.loads(Path(page_json).read_text(encoding="utf-8"))
    try:
        rec = run_one(page, config)
    except Exception as exc:
        rec = {"form_id": page["form_id"], "page": page["page"], "language": page["language"],
               "config": config, "crashed": True, "error": f"{type(exc).__name__}: {exc}",
               "traceback": traceback.format_exc(), "keys": [], "n_tokens_page": 0}
    Path(out_path).write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def cmd_run() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    forms = _load_forms()
    sample, stats = select_sample(forms)
    print(f"sampled {len(sample)} pages "
          f"({sum(1 for p in sample if p['language']=='bn')} bn / "
          f"{sum(1 for p in sample if p['language']=='en')} en)")

    records = []
    for page in sample:
        pj = WORK_DIR / f"page_{page['form_id']}_{page['page']}.json"
        pj.write_text(json.dumps(page, ensure_ascii=False), encoding="utf-8")
        for config in ("plain", "hybrid"):
            out = WORK_DIR / f"res_{page['form_id']}_{page['page']}_{config}.json"
            print(f"  form {page['form_id']} p{page['page']} [{page['language']}] {config} ...",
                  flush=True)
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "_worker", str(pj), config, str(out)],
                cwd=str(PROJECT_ROOT), capture_output=True, text=True,
            )
            if out.exists():
                rec = json.loads(out.read_text(encoding="utf-8"))
            else:
                rec = {"form_id": page["form_id"], "page": page["page"],
                       "language": page["language"], "config": config, "crashed": True,
                       "error": f"subprocess exit {proc.returncode} with no output "
                                f"(native crash?); stderr tail: {proc.stderr[-400:]}",
                       "keys": [], "n_tokens_page": 0}
            if rec.get("crashed"):
                print(f"      CRASHED: {str(rec['error'])[:160]}")
            else:
                mt = sum(1 for k in rec["keys"] if not k["zero_tokens"])
                print(f"      tokens={rec['n_tokens_page']} keys_matched={mt}/{len(rec['keys'])}")
            records.append(rec)

    size_by = {(r["form_id"], r["page"]): r.get("native_px") for r in records if r.get("native_px")}
    for p in sample:
        p["native_px"] = size_by.get((p["form_id"], p["page"]))

    skew = {f"{r['form_id']}p{r['page']}": r["skew_angle_deg"]
            for r in records if r["config"] == "plain" and "skew_angle_deg" in r}
    nonzero = {k: round(v, 2) for k, v in skew.items() if abs(v) > 0}
    skew_note = (
        f"all {len(skew)} pages measured 0.00 deg — no rotation applied, so gold boxes and OCR "
        "tokens are natively in the same coordinate space."
        if not nonzero else
        f"non-zero on {len(nonzero)} of {len(skew)} page(s): {nonzero}. For those pages the same "
        "affine transform was applied to the gold box corners (axis-aligned bbox of the rotated "
        "quadrilateral), which inflates those boxes slightly."
    )

    payload = {
        "study_type": "descriptive_feasibility_pilot",
        "study_type_note": (
            "Preregistered Phase-2 sanity check for feasibility and power parameters. NOT "
            "hypothesis testing. No calibration maps, no transfer analysis, no per-signal AUC/ECE, "
            "no task-dependent vs task-independent comparison, no plain-vs-hybrid winner claim."
        ),
        "generated": date.today().isoformat(),
        "dataset": "BaFCo KIE (data/bafco/bafco_kie) — read-only",
        "measured_side": "key_text + key_bbox_pixel (values are blank; see bafco_audit.md §4)",
        "method": {
            "lang": LANG,
            "iou_threshold": IOU_THRESHOLD,
            "match_rule": "IoU > 0.3 OR token centre inside gold key box",
            "dpi_assumed": None,
            "native_resolution": True,
            "pipeline": "mirrors converters/image_converter.py (_load_image -> preprocess.enhance -> OCR)",
            "collect_tokens": True,
            "no_tuning": True,
            "skew": skew_note,
        },
        "sample": {"pages": sample, "stats": stats},
        "blank_box_finding": _blank_box_finding(records),
        "cer_context": _cer_context(records),
        "population_strata": population_strata(),
        "summary": summarize(records),
        "failures": {
            "crashed": [{"form_id": r["form_id"], "page": r["page"], "config": r["config"],
                         "error": r.get("error")} for r in records if r.get("crashed")],
            "zero_token_pages": [{"form_id": r["form_id"], "page": r["page"], "config": r["config"]}
                                 for r in records
                                 if not r.get("crashed") and r.get("n_tokens_page", 0) == 0],
            "zero_token_keys_plain": sum(
                1 for r in records if r["config"] == "plain" and not r.get("crashed")
                for k in r["keys"] if k["zero_tokens"]),
            "zero_token_keys_hybrid": sum(
                1 for r in records if r["config"] == "hybrid" and not r.get("crashed")
                for k in r["keys"] if k["zero_tokens"]),
        },
        "records": records,
    }

    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nwrote {OUT_JSON.relative_to(PROJECT_ROOT)}")

    _write_appendix(AUDIT_MD, build_appendix(payload))
    print(f"wrote appendix into {AUDIT_MD.relative_to(PROJECT_ROOT)}")
    return 0


def cmd_reaggregate() -> int:
    """Recompute summary + appendix from the already-captured per-key records.

    No OCR is re-run: the `records` in bangla_sanity_check.json are the raw
    measurements, so re-deriving statistics from them changes no measurement.
    """
    payload = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    records = payload["records"]
    payload["blank_box_finding"] = _blank_box_finding(records)
    payload["cer_context"] = _cer_context(records)
    payload["population_strata"] = population_strata()
    payload["summary"] = summarize(records)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_appendix(AUDIT_MD, build_appendix(payload))
    print(f"re-aggregated {OUT_JSON.relative_to(PROJECT_ROOT)} and rewrote the appendix")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    if cmd == "probe":
        return cmd_probe()
    if cmd == "run":
        return cmd_run()
    if cmd == "reaggregate":
        return cmd_reaggregate()
    if cmd == "_worker":
        return cmd_worker(sys.argv[2], sys.argv[3], sys.argv[4])
    print(f"unknown command {cmd!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
