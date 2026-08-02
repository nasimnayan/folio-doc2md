"""Benchmark orchestrator: run every (page x engine), score, and report.

Spawns benchmark/run_engine.py once per page+engine via subprocess.Popen (NOT
multiprocessing — avoids Windows spawn/pickling issues, same as worker.py) so a Paddle
native crash is a `crashed` row, not a dead suite. Scores each page against ground truth,
aggregates per (category, engine), and writes results/report.csv + results/report.md with
per-category tables, paired win-counts, worst pages, and a KEEP/DROP verdict on Paddle.

  python -m benchmark.run                         # full run
  python -m benchmark.run --limit 4               # quick pilot (first N pages)
  python -m benchmark.run --engines tesseract     # subset of engines
  python -m benchmark.run --filter scanned_bn     # one category
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from benchmark import engines, groundtruth, metrics

BENCH_DIR = Path(__file__).resolve().parent
RAW_DIR = BENCH_DIR / "results" / "raw"
REPORT_MD = BENCH_DIR / "results" / "report.md"
REPORT_CSV = BENCH_DIR / "results" / "report.csv"

# Below this page count a cell's numbers are "indicative only" (too thin to trust a small
# delta) — flagged in the report so nobody over-reads a 1.5% difference on n=4.
THIN_CELL = 6
TIE_EPS = 0.005  # CER within 0.5pt counts as a tie in paired win-counts


def ocr_lang(lang: str) -> str:
    """Manifest language -> Tesseract lang code (Bangla pages get ben+eng)."""
    return "eng" if lang == "EN" else "ben+eng"


def run_one(row: dict, engine: str) -> dict:
    """Spawn the subprocess worker for one page+engine; return the row (or a crashed row)."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_json = RAW_DIR / f"{row['case_id']}_p{row['page']:02d}_{engine}.json"
    if out_json.exists():
        out_json.unlink()

    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    cmd = [sys.executable, "-m", "benchmark.run_engine", str(out_json),
           row["src_path"], str(row["page"]), engine, ocr_lang(row.get("lang", "EN"))]
    proc = subprocess.run(cmd, cwd=str(BENCH_DIR.parent), env=env,
                          capture_output=True, text=True)

    if proc.returncode != 0 or not out_json.exists():
        return {"status": "crashed", "engine": engine, "case_id": row["case_id"],
                "page": row["page"], "category": row["category"],
                "stderr_tail": (proc.stderr or "")[-300:]}
    data = json.loads(out_json.read_text(encoding="utf-8"))
    data["case_id"] = row["case_id"]
    data["category"] = row["category"]
    return data


def score_rows(rows: list[dict], selected_engines: list[str]) -> list[dict]:
    """Run + score every page x engine. Each result carries status, score, cost, ids."""
    results = []
    for row in rows:
        try:
            expected = groundtruth.load_groundtruth(row)
        except FileNotFoundError as e:
            print(f"  ! {e}", file=sys.stderr)
            continue
        for engine in selected_engines:
            print(f"  {row['case_id']} p{row['page']} [{engine}] ...", flush=True)
            res = run_one(row, engine)
            if res["status"] == "ok":
                res.update(metrics.score_page(expected, res["markdown"]))
                res["n_tables"] = row["n_tables"]
            results.append(res)
    return results


# --- reporting ------------------------------------------------------------------------

def build_report(results: list[dict], worst_n: int) -> str:
    by_cell = defaultdict(list)            # (category, engine) -> rows
    by_cat = defaultdict(lambda: defaultdict(dict))  # category -> page -> engine -> cer
    for r in results:
        by_cell[(r["category"], r["engine"])].append(r)
        if r["status"] == "ok":
            by_cat[r["category"]][(r["case_id"], r["page"])][r["engine"]] = r["cer"]

    cats = sorted({c for c, _ in by_cell})
    engs = sorted({e for _, e in by_cell})

    out = ["# OCR Benchmark Report", "",
           "Engines: **Tesseract-only** vs **Hybrid** (Paddle layout + Tesseract + img2table). "
           "CER/WER on NFC-normalized prose, micro-averaged (total-edit-distance/total-chars). "
           "Recognition (order-normalized) is reported apart from reading order so layout gains "
           f"aren't double-counted. Cells with n < {THIN_CELL} are *indicative only* (full "
           "per-page rows incl. macro averages are in report.csv).", ""]

    # 1. per-category comparison
    out += ["## 1. Per-category comparison", "",
            "`CER recog` = order-normalized (recognition only, layout-independent); "
            "`CER ord` = order-sensitive micro; `read-order` is the *separate* layout signal. "
            "The verdict uses **CER recog** for recognition and read-order/tables for layout, "
            "so Paddle's column-fixing isn't counted twice.", "",
            "| Category | Engine | n | ok | CER recog | CER ord | WER recog | "
            "load s | s/pg | peak MB | success | tables det/ann | read-order |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    agg_cache: dict = {}
    for cat in cats:
        for eng in engs:
            rows = by_cell.get((cat, eng))
            if not rows:
                continue
            a = metrics.aggregate(rows)
            agg_cache[(cat, eng)] = a
            thin = " ⚠" if a["n_ok"] < THIN_CELL else ""
            out.append(
                f"| {cat} | {eng} | {a['n_total']}{thin} | {a['n_ok']} | "
                f"{_pct(a['micro_recog_cer'])} | {_pct(a['micro_cer'])} | "
                f"{_pct(a['micro_recog_wer'])} | "
                f"{_num(a['mean_load_s'])} | {_num(a['mean_steady_s'])} | {_num(a['peak_mb'],0)} | "
                f"{_pct(a['success_rate'])} | {a['tables_detected']}/{a['tables_annotated']} | "
                f"{_pct(a['reading_order'])} |")

    # 2. paired win-counts (CER, per category) — honest on thin cells
    out += ["", "## 2. Paired win-counts (CER, same pages both engines)", ""]
    if "tesseract" in engs and "hybrid" in engs:
        out += ["| Category | Hybrid wins | Tesseract wins | ties | pages |",
                "|---|---|---|---|---|"]
        for cat in cats:
            hw = tw = ties = paired = 0
            for _pg, em in by_cat[cat].items():
                if "tesseract" in em and "hybrid" in em:
                    paired += 1
                    d = em["hybrid"] - em["tesseract"]
                    if abs(d) <= TIE_EPS:
                        ties += 1
                    elif d < 0:
                        hw += 1
                    else:
                        tw += 1
            if paired:
                out.append(f"| {cat} | {hw} | {tw} | {ties} | {paired} |")
    else:
        out.append("_(needs both engines)_")

    # 3. worst pages per engine
    out += ["", f"## 3. Top {worst_n} worst pages (highest CER)", ""]
    ok = [r for r in results if r["status"] == "ok"]
    for eng in engs:
        worst = sorted((r for r in ok if r["engine"] == eng),
                       key=lambda r: r["cer"], reverse=True)[:worst_n]
        crashed = [r for r in results if r["engine"] == eng and r["status"] != "ok"]
        out.append(f"**{eng}**" + (f" — {len(crashed)} crashed" if crashed else ""))
        for r in worst:
            out.append(f"- {r['category']} `{r['case_id']}` p{r['page']}: "
                       f"CER {_pct(r['cer'])}, WER {_pct(r['wer'])}")
        for r in crashed:
            out.append(f"- CRASHED {r['category']} `{r['case_id']}` p{r['page']}")
        out.append("")

    # 4. confidence correlation (tesseract arm only) — only as a result with enough pages
    corr, n_corr = metrics.confidence_cer_correlation(
        [r for r in results if r["engine"] == "tesseract"])
    if corr is None:
        corr_line = (f"**Insufficient data** (n={n_corr}; need ≥{metrics.MIN_CORR_PAGES}). "
                     "Pearson r is near ±1 for tiny samples by construction, so no "
                     "correlation is reported yet — not a result.")
    else:
        corr_line = (f"Pearson r = {_num(corr, 2)} over n={n_corr} pages "
                     "(negative = low confidence predicts high CER → auto-quality flag).")
    out += ["## 4. Confidence ↔ CER (Tesseract arm)", "", corr_line, ""]

    # 5. verdict
    out += ["## 5. Recommendation", "", _verdict(agg_cache, cats)]
    return "\n".join(out)


def _verdict(agg: dict, cats: list[str]) -> str:
    """Keep/drop on Bangla categories. Recognition and layout are judged on SEPARATE
    metrics so Paddle's column-fixing isn't credited twice:
      * recognition gain = order-normalized recog-CER/WER (layout-independent)
      * layout gain      = better reading-order OR more tables detected
    """
    bn_cats = [c for c in cats if c.endswith("_bn") or "bangla" in c or c.startswith("scanned")]
    lines = ["Rule: keep Hybrid if, on Bangla pages, **recognition** improves "
             "(recog-CER ≥3 pts abs OR ≥20% rel, or recog-WER ≥3 pts OR ≥15%) **OR** "
             "**layout** improves (reading-order better, or materially more tables) — "
             "**provided** success rate is within ~2 pts of Tesseract's. Recognition and "
             "layout use different metrics, so a layout win is never also counted as a CER win.",
             ""]
    keep = False
    for cat in bn_cats:
        t, h = agg.get((cat, "tesseract")), agg.get((cat, "hybrid"))
        if not t or not h:
            continue
        dc = metrics.delta(t["micro_recog_cer"], h["micro_recog_cer"])
        dw = metrics.delta(t["micro_recog_wer"], h["micro_recog_wer"])
        succ_ok = (h["success_rate"] or 0) >= (t["success_rate"] or 0) - 0.02
        recog_win = (dc["abs"] is not None and (dc["abs"] <= -0.03 or (dc["rel"] or 0) <= -0.20)) \
            or (dw["abs"] is not None and (dw["abs"] <= -0.03 or (dw["rel"] or 0) <= -0.15))
        layout_win = (h["tables_detected"] > t["tables_detected"]) \
            or ((h["reading_order"] or 0) < (t["reading_order"] or 1) - 0.03)
        cat_keep = succ_ok and (recog_win or layout_win)
        keep = keep or cat_keep
        why = []
        if recog_win:
            why.append("recognition")
        if layout_win:
            why.append("layout")
        lines.append(
            f"- **{cat}**: recog-CER {_pct(t['micro_recog_cer'])}→{_pct(h['micro_recog_cer'])} "
            f"({_signed(dc['abs'])}, {_signed(dc['rel'], pct=True)}); "
            f"read-order {_pct(t['reading_order'])}→{_pct(h['reading_order'])}; "
            f"tables {t['tables_detected']}→{h['tables_detected']}; "
            f"success {_pct(t['success_rate'])}→{_pct(h['success_rate'])} "
            f"→ {'KEEP-worthy (' + '+'.join(why) + ')' if cat_keep else 'not decisive'}"
            + ("" if succ_ok else " (Hybrid less reliable!)"))
    lines += ["", "### Verdict: " + (
        "**KEEP Paddle/Hybrid** — earns its weight on Bangla (default could still be "
        "Tesseract-light, Hybrid as Advanced)." if keep else
        "**DROP to optional** — Paddle's ~2 GB is not justified by these numbers; default "
        "Tesseract, offer Hybrid only as an Advanced mode.")]
    return "\n".join(lines)


def write_csv(results: list[dict]) -> None:
    cols = ["case_id", "page", "category", "engine", "status", "cer", "recog_cer",
            "wer", "reading_order", "table_count", "n_tables", "confidence",
            "model_load_s", "steady_state_s", "peak_mb"]
    REPORT_CSV.parent.mkdir(parents=True, exist_ok=True)
    import csv as _csv
    with open(REPORT_CSV, "w", newline="", encoding="utf-8") as fh:
        w = _csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in results:
            w.writerow(r)


# --- formatting -----------------------------------------------------------------------

def _pct(v):
    return "—" if v is None else f"{v * 100:.1f}%"


def _num(v, nd=3):
    return "—" if v is None else f"{v:.{nd}f}"


def _signed(v, pct=False):
    if v is None:
        return "—"
    s = f"{v * 100:+.1f}%" if pct else f"{v * 100:+.1f}pt"
    return s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run the OCR benchmark.")
    ap.add_argument("--engines", default=",".join(engines.ENGINES),
                    help="comma list (default tesseract,hybrid)")
    ap.add_argument("--filter", help="only this category")
    ap.add_argument("--limit", type=int, help="first N manifest pages (pilot)")
    ap.add_argument("--worst", type=int, default=10, help="worst-page rows per engine")
    args = ap.parse_args(argv)

    rows = groundtruth.read_manifest()
    if args.filter:
        rows = [r for r in rows if r["category"] == args.filter]
    if args.limit:
        rows = rows[:args.limit]
    selected = [e.strip() for e in args.engines.split(",") if e.strip()]

    print(f"Running {len(rows)} pages x {len(selected)} engines = "
          f"{len(rows) * len(selected)} jobs ...")
    results = score_rows(rows, selected)
    if not results:
        print("No results (ground truth missing? run --build-digital first).")
        return 1

    write_csv(results)
    REPORT_MD.write_text(build_report(results, args.worst), encoding="utf-8")
    print(f"\nReport:  {REPORT_MD}\nCSV:     {REPORT_CSV}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
