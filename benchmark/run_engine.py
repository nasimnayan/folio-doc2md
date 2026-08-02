"""Subprocess worker: run ONE engine on ONE page, measure cost, emit a JSON row.

Run per-page in its own OS process (like worker.py) so a Paddle native crash is recorded
as a failed row instead of killing the whole suite, and so peak RSS is attributable to one
engine+page. The orchestrator (run.py) spawns this via subprocess.Popen.

Timing is split:
  * model_load_s   — one-time cost to load the engine's model (Paddle's heavy cold load).
  * steady_state_s — the per-page engine call AFTER warm-up (what repeated pages cost).
Collapsing them would make Paddle look artificially cheap on small uploads.

Usage:  python -m benchmark.run_engine <out_json> <src_path> <page> <engine> <lang>
Exit 0 with the JSON written on success; non-zero with no JSON on a hard crash.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path


def _peak_rss_sampler(stop: threading.Event, out: dict, interval: float = 0.05) -> None:
    """Background thread: track peak RSS (MB) of this process via psutil."""
    try:
        import psutil
    except Exception:
        return
    proc = psutil.Process(os.getpid())
    peak = 0.0
    while not stop.is_set():
        try:
            peak = max(peak, proc.memory_info().rss / (1024 * 1024))
        except Exception:
            break
        out["peak_mb"] = peak
        stop.wait(interval)
    out["peak_mb"] = peak


def main(argv: list[str]) -> int:
    out_json, src_path, page_s, engine, lang = argv[1:6]
    page = int(page_s)
    out_path = Path(out_json)

    from benchmark import engines

    rss: dict = {"peak_mb": None}
    stop = threading.Event()
    sampler = threading.Thread(target=_peak_rss_sampler, args=(stop, rss), daemon=True)
    sampler.start()

    try:
        img = engines.render_page(src_path, page, dpi=engines.DEFAULT_DPI)

        t0 = time.perf_counter()
        engines.load_model(engine)
        model_load_s = time.perf_counter() - t0

        t1 = time.perf_counter()
        result = engines.run(engine, img, lang, out_path.parent / "_imgs")
        steady_state_s = time.perf_counter() - t1
    finally:
        stop.set()
        sampler.join(timeout=1.0)

    row = {
        "status": "ok",
        "engine": engine,
        "src_path": src_path,
        "page": page,
        "lang": lang,
        "markdown": result["markdown"],
        "table_count": result["table_count"],
        "confidence": result["confidence"],
        "model_load_s": model_load_s,
        "steady_state_s": steady_state_s,
        "peak_mb": rss.get("peak_mb"),
    }

    tmp = out_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out_path)  # atomic same-dir replace (Windows-safe)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
