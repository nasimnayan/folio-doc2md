"""Scoring metrics for the OCR benchmark.

CER / WER come from `jiwer` (pure-Python, offline, the recognized OCR standard). All text
is Unicode-NFC normalized and markdown-stripped to prose before scoring — NFC is essential
for Bangla, where visually identical text has several codepoint sequences and would
otherwise inflate the error rate.

Aggregation supports both **macro** (mean of per-page rates — surfaces per-page variance,
but a tiny masthead page with one error can read as 20% CER) and **micro** (total edit
distance / total characters across a cell — the honest accuracy figure). The verdict cites
micro; the report shows both.
"""

from __future__ import annotations

import re
import unicodedata

import jiwer

from converters.stats import _strip_markdown


# --- normalization --------------------------------------------------------------------

def nfc(text: str) -> str:
    """Unicode NFC — collapses equivalent Bangla codepoint sequences before scoring."""
    return unicodedata.normalize("NFC", text or "")


def normalize_text(markdown: str) -> str:
    """Markdown -> prose -> NFC -> collapsed whitespace.

    Reuses converters.stats._strip_markdown so 'text' means the same thing the app's
    volume stats already mean (images/tables/markdown punctuation removed).
    """
    plain = _strip_markdown(markdown or "")
    plain = nfc(plain)
    return re.sub(r"\s+", " ", plain).strip()


# --- edit-distance primitives ---------------------------------------------------------

def _levenshtein(a: list | str, b: list | str) -> int:
    """Classic O(len(a)*len(b)) edit distance over characters or tokens."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# --- per-page metrics -----------------------------------------------------------------

def score_page(expected_md: str, actual_md: str) -> dict:
    """Per-page metrics on normalized prose. Returns rates AND raw counts.

    The raw counts (char/word edit distance + totals) let the orchestrator compute a
    correct MICRO average across a cell; you cannot recover micro from per-page rates.
    """
    ref = normalize_text(expected_md)
    hyp = normalize_text(actual_md)

    ref_chars, hyp_chars = list(ref), list(hyp)
    ref_words, hyp_words = ref.split(), hyp.split()

    char_dist = _levenshtein(ref_chars, hyp_chars)
    word_dist = _levenshtein(ref_words, hyp_words)

    # jiwer for the canonical published rates (guards empty-reference edge cases).
    cer = jiwer.cer(ref, hyp) if ref else (0.0 if not hyp else 1.0)
    wer = jiwer.wer(ref, hyp) if ref_words else (0.0 if not hyp_words else 1.0)

    # Order-normalized "recognition" rates: sort words before comparing, so reading-order
    # disagreement (e.g. a two-column page whose columns interleave differently) does NOT
    # inflate CER/WER. This isolates *character/word recognition* from *layout/reading
    # order* — which reading_order_score measures separately — so the verdict can't credit
    # Paddle's column-fixing twice (once as lower CER, once as better reading order).
    ref_rec = " ".join(sorted(ref_words))
    hyp_rec = " ".join(sorted(hyp_words))
    recog_char_dist = _levenshtein(list(ref_rec), list(hyp_rec))
    recog_word_dist = _levenshtein(sorted(ref_words), sorted(hyp_words))

    return {
        "cer": float(cer),
        "wer": float(wer),
        "char_dist": char_dist,
        "ref_chars": len(ref_chars),
        "word_dist": word_dist,
        "ref_words": len(ref_words),
        "recog_cer": recog_char_dist / len(ref_rec) if ref_rec else (0.0 if not hyp_rec else 1.0),
        "recog_char_dist": recog_char_dist,
        "ref_rec_chars": len(ref_rec),
        "recog_word_dist": recog_word_dist,
        "reading_order": reading_order_score(ref, hyp),
    }


def reading_order_score(ref_text: str, hyp_text: str) -> float:
    """Normalized whole-text edit distance (0 = identical order/content, 1 = disjoint).

    Run on already-normalized prose. Against a get_text(sort=True) baseline this measures
    agreement with PyMuPDF's *sorted* reading order — a structure/order signal, NOT proof
    of true visual order (documented in the README). Full TEDS for tables is Phase-2.
    """
    if not ref_text and not hyp_text:
        return 0.0
    dist = _levenshtein(ref_text, hyp_text)
    return dist / max(len(ref_text), len(hyp_text), 1)


# --- cell aggregation -----------------------------------------------------------------

def aggregate(rows: list[dict]) -> dict:
    """Aggregate scored per-page rows (one engine, one category) into a cell summary.

    Only rows that actually produced a score (status == 'ok') feed CER/WER. `success_rate`
    counts crashed/error rows so a more-accurate-but-crashier engine is penalized.
    """
    n_total = len(rows)
    ok = [r for r in rows if r.get("status") == "ok"]
    n_ok = len(ok)

    macro_cer = _mean(r["cer"] for r in ok)
    macro_wer = _mean(r["wer"] for r in ok)
    micro_cer = _ratio(sum(r["char_dist"] for r in ok), sum(r["ref_chars"] for r in ok))
    micro_wer = _ratio(sum(r["word_dist"] for r in ok), sum(r["ref_words"] for r in ok))
    # Order-normalized recognition rates (layout-independent) — the honest "did it read the
    # characters right" figure, used by the verdict so layout gains aren't double-counted.
    micro_recog_cer = _ratio(sum(r["recog_char_dist"] for r in ok), sum(r["ref_rec_chars"] for r in ok))
    micro_recog_wer = _ratio(sum(r["recog_word_dist"] for r in ok), sum(r["ref_words"] for r in ok))

    confs = [r["confidence"] for r in ok if r.get("confidence") is not None]

    return {
        "n_total": n_total,
        "n_ok": n_ok,
        "success_rate": _ratio(n_ok, n_total),
        "micro_cer": micro_cer,
        "macro_cer": macro_cer,
        "micro_wer": micro_wer,
        "macro_wer": macro_wer,
        "micro_recog_cer": micro_recog_cer,
        "micro_recog_wer": micro_recog_wer,
        "reading_order": _mean(r["reading_order"] for r in ok),
        "mean_load_s": _mean(r["model_load_s"] for r in ok if r.get("model_load_s") is not None),
        "mean_steady_s": _mean(r["steady_state_s"] for r in ok if r.get("steady_state_s") is not None),
        "peak_mb": _max(r["peak_mb"] for r in ok if r.get("peak_mb") is not None),
        "mean_conf": _mean(confs) if confs else None,
        "tables_detected": sum(r.get("table_count", 0) for r in ok),
        "tables_annotated": sum(r.get("n_tables", 0) for r in rows),
    }


def delta(baseline: float | None, candidate: float | None) -> dict:
    """Absolute and relative change from baseline -> candidate (negative = improvement).

    Returned together so a tiny base rate can't fake a big relative win and a genuine
    low-rate gain isn't dismissed for a small percentage.
    """
    if baseline is None or candidate is None:
        return {"abs": None, "rel": None}
    abs_change = candidate - baseline
    rel = (abs_change / baseline) if baseline else None
    return {"abs": abs_change, "rel": rel}


# Pearson r is mathematically near ±1 for tiny samples regardless of any real
# relationship, so a correlation from a handful of pages is an artifact, not a finding.
# Require enough pages before reporting it as a result.
MIN_CORR_PAGES = 8


def confidence_cer_correlation(rows: list[dict]) -> tuple[float | None, int]:
    """(Pearson r, n) between per-page mean confidence and CER (Tesseract arm only).

    Expect a negative correlation (low confidence -> high CER); seeds future auto-quality
    detection. Returns (None, n) until there are MIN_CORR_PAGES points — below that the
    report must say "insufficient data", never present a value as validation.
    """
    pts = [(r["confidence"], r["cer"]) for r in rows
           if r.get("status") == "ok" and r.get("confidence") is not None]
    n = len(pts)
    if n < MIN_CORR_PAGES:
        return None, n
    xs, ys = zip(*pts)
    return _pearson(list(xs), list(ys)), n


# --- small stats helpers --------------------------------------------------------------

def _mean(vals) -> float | None:
    vals = list(vals)
    return sum(vals) / len(vals) if vals else None


def _max(vals) -> float | None:
    vals = list(vals)
    return max(vals) if vals else None


def _ratio(num: float, den: float) -> float | None:
    return (num / den) if den else None


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    denom = (vx * vy) ** 0.5
    return (cov / denom) if denom else None
