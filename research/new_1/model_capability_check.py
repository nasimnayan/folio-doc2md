#!/usr/bin/env python
"""Paper 1 — Model Capability Audit runner (C1-C7 + VRAM).

Implements the verification procedure in `research/Docs/paper1_model_capability_audit.md`
§3, and emits the row that fills that document's §6 table.

  NOTE ON PROVENANCE: no `model_capability_check.py` existed in this repository or
  anywhere in its git history when this was written. This file was authored from
  §3 of the audit doc, which is the only specification for it. It measures exactly
  what §3 says to measure; nothing was added to or removed from the capability set.

What is measured (verbatim from the audit doc §1):
  C1  per-token logprobs of GENERATED tokens                    (TI 3.2.1)
  C2  top-k / full-vocab alternative logprobs -> entropy         (TI 3.2.1)
  C3  stochastic sampling + seed reproducibility                 (TI 3.2.2/3.2.3, §5.2)
  C4  per-sample sequence logprob                                (TI 3.2.3, nullable)
  C5  instruction-following for verbalized confidence            (TI 3.2.4)
  C6  attended-region self-report, Latin AND Bengali             (§5.2 open item)
  C7  deterministic mode (temperature=0)                         (optional)
  + VRAM fit at the chosen precision.

transformers 5.x API notes (API renames fixed; MEASUREMENTS UNCHANGED)
----------------------------------------------------------------------
The audit doc's §3 snippet was written against transformers 4.x. Two renames and
one correctness fix were required:

  * `load_in_4bit=True` as a bare kwarg -> `quantization_config=BitsAndBytesConfig(...)`.
  * `torch_dtype=` -> `dtype=` (with a fallback for older builds).
  * **`output_scores` -> `output_logits` for the entropy measurement.** This is a
    correctness fix, not a change of what is measured. `out.scores` are the
    *processed* distributions: temperature, top_k and top_p have already been
    applied, so with Qwen's shipped generation_config most of the vocabulary
    arrives as -inf and the doc's "exact, full vocab" entropy (§3 line 53) would
    silently degrade to a ~top-k entropy. `out.logits` are the raw pre-processing
    logits, which is what "full vocabulary" in the doc means. Both are computed
    and reported side by side so the difference is visible rather than assumed.

Usage:
    python research/new_1/model_capability_check.py \
        --model Qwen/Qwen2.5-7B-Instruct --quantize 4bit
"""

import argparse
import json
import math
import platform
import sys
import traceback
from datetime import date
from pathlib import Path

import torch
import torch.nn.functional as F

OUT_DIR = Path(__file__).resolve().parent

# --- C6 mini-probe: OCR-token contexts, Latin and Bengali -------------------
# The doc's §3.4 micro-test calls for ~20-30 labelled fields. This is a smaller
# built-in probe (6 fields) sufficient to decide PASS/TEST-FURTHER on mechanics;
# the shortfall is recorded in the output so it is never mistaken for the full test.
C6_PROBES = [
    {"script": "latin", "field": "invoice date",
     "tokens": ["ACME", "Ltd", "Invoice", "Date", ":", "14/08/2023", "Total", "USD", "420.00"],
     "gold": "14/08/2023"},
    {"script": "latin", "field": "total amount",
     "tokens": ["ACME", "Ltd", "Invoice", "Date", ":", "14/08/2023", "Total", "USD", "420.00"],
     "gold": "420.00"},
    {"script": "latin", "field": "membership number",
     "tokens": ["Membership", "No.", ":", "42395", "Name", ":", "BORHANUL", "UDDIN"],
     "gold": "42395"},
    {"script": "bengali", "field": "নাম",
     "tokens": ["আবেদন", "পত্র", "নাম", ":", "আলভী", "সরকার", "পিতার", "নাম", ":", "এনামুল", "হক"],
     "gold": "আলভী সরকার"},
    {"script": "bengali", "field": "জন্ম তারিখ",
     "tokens": ["জন্ম", "তারিখ", ":", "২৬-০৮-২০০৪", "জাতীয়", "পরিচয়", "পত্র", "নম্বর", ":", "৩৮৪০৩৮৪৯৫৮৪"],
     "gold": "২৬-০৮-২০০৪"},
    {"script": "bengali", "field": "মোট টাকা",
     "tokens": ["মোট", "টাকা", ":", "১২,৫০০", "তারিখ", ":", "২৭/১০/২০২৪"],
     "gold": "১২,৫০০"},
]


def _vram():
    if not torch.cuda.is_available():
        return {"cuda": False}
    return {
        "cuda": True,
        "device": torch.cuda.get_device_name(0),
        "total_gb": round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 2),
        "peak_allocated_gb": round(torch.cuda.max_memory_allocated() / 1024**3, 2),
        "peak_reserved_gb": round(torch.cuda.max_memory_reserved() / 1024**3, 2),
    }


def load_model(model_id: str, quantize: str):
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    tok = AutoTokenizer.from_pretrained(model_id)
    kwargs = {"device_map": "auto"}
    if quantize == "4bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )
    elif quantize == "8bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
    else:
        kwargs["dtype"] = torch.bfloat16

    try:
        model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)
    except TypeError as exc:
        if "dtype" in kwargs:  # older builds still want torch_dtype
            kwargs["torch_dtype"] = kwargs.pop("dtype")
            model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)
        else:
            raise exc
    model.eval()
    return tok, model


def chat(tok, prompt: str) -> str:
    return tok.apply_chat_template(
        [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True
    )


def generate(tok, model, prompt, *, max_new_tokens=48, do_sample=True, temperature=0.7, seed=None):
    """One generation, returning text + raw and processed per-position distributions."""
    if seed is not None:
        torch.manual_seed(seed)
    inputs = tok(chat(tok, prompt), return_tensors="pt").to(model.device)
    gen_kwargs = dict(
        max_new_tokens=max_new_tokens,
        return_dict_in_generate=True,
        output_scores=True,      # processed (temperature/top_k/top_p applied)
        output_logits=True,      # raw, full-vocabulary  <- used for exact entropy
        pad_token_id=tok.eos_token_id,
    )
    if do_sample:
        # Sample from the FULL distribution. Qwen2.5's shipped generation_config sets
        # top_p=0.8 / top_k=20, which truncates the sampling pool to a handful of
        # tokens (measured: 3 finite logits of 152,064) and makes independent draws
        # collide — seeds 1234 and 1235 returned the identical string. The design
        # needs N *independent* samples (TI 3.2.2 self-consistency, 3.2.3 semantic
        # entropy), so the audit overrides those defaults rather than inheriting them.
        # This changes no measurement; it stops the model's decoding defaults from
        # silently degrading the quantity being measured.
        gen_kwargs.update(do_sample=True, temperature=temperature, top_p=1.0, top_k=0)
    else:
        gen_kwargs.update(do_sample=False)
    with torch.no_grad():
        out = model.generate(**inputs, **gen_kwargs)

    n_new = len(out.logits)
    seq = out.sequences[0, -n_new:]
    text = tok.decode(seq, skip_special_tokens=True)

    tok_logprobs, entropies_raw, entropies_processed = [], [], []
    for i in range(n_new):
        raw_lp = F.log_softmax(out.logits[i][0].float(), dim=-1)      # C1/C2 full vocab
        tok_logprobs.append(raw_lp[seq[i]].item())
        entropies_raw.append(float(-(raw_lp.exp() * raw_lp).sum().item()))
        proc = out.scores[i][0].float()
        finite = torch.isfinite(proc)
        proc_lp = F.log_softmax(proc[finite], dim=-1)
        entropies_processed.append(float(-(proc_lp.exp() * proc_lp).sum().item()))
    return {
        "text": text,
        "n_new": n_new,
        "token_logprobs": tok_logprobs,
        "entropy_full_vocab": entropies_raw,
        "entropy_processed_scores": entropies_processed,
        "vocab_size": int(out.logits[0].shape[-1]),
        "n_finite_in_processed": int(torch.isfinite(out.scores[0][0]).sum().item()),
        "seq_logprob": float(sum(tok_logprobs)),
        "seq_logprob_lengthnorm": float(sum(tok_logprobs) / max(1, len(tok_logprobs))),
    }


def run_audit(model_id: str, quantize: str, seed: int) -> dict:
    res = {
        "model": model_id, "quantize": quantize, "seed": seed,
        "generated": date.today().isoformat(),
        "host": {"python": platform.python_version(), "platform": platform.platform()},
        "capabilities": {},
        "notes": [],
    }
    import transformers
    res["host"]["transformers"] = transformers.__version__
    res["host"]["torch"] = torch.__version__

    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
    res["vram_before_load"] = _vram()

    tok, model = load_model(model_id, quantize)
    res["vram_after_load"] = _vram()

    # --- C1 / C2 -----------------------------------------------------------
    # TWO probes. The easy one confirms the quantities are *reachable*; on its own it
    # is uninformative about dynamic range (it measured 0.0001 nats — the model is
    # effectively deterministic, so logprob/entropy have nothing to discriminate).
    # The hard probe is a genuinely ambiguous OCR-repair extraction of exactly the
    # kind Paper 1 targets: the degraded string admits several defensible readings,
    # so entropy should be non-trivial. Both are reported.
    PROBE_EASY = ("Extract the invoice total from: 'Total USD 420.00'. "
                  "Answer with the value only.")
    PROBE_HARD = (
        "This line came from a poor scan of a Bangladeshi form, with characters that "
        "OCR commonly confuses (0/O, 1/l, 5/S, ৪/8):\n"
        "    'সর্বমোট প্রদেয় : 1S,4O8.5O টাকা'\n"
        "Give the single most likely intended numeric amount. Value only, no explanation."
    )

    probes = {}
    for name, prompt in (("easy", PROBE_EASY), ("hard", PROBE_HARD)):
        pr = generate(tok, model, prompt, seed=seed)
        flp = [x for x in pr["token_logprobs"] if math.isfinite(x)]
        fen = [x for x in pr["entropy_full_vocab"] if math.isfinite(x)]
        probes[name] = {
            "prompt": prompt,
            "output": pr["text"][:120],
            "n_generated_tokens": pr["n_new"],
            "all_logprobs_finite": len(flp) == pr["n_new"] and pr["n_new"] > 0,
            "all_entropies_finite": len(fen) == pr["n_new"] and pr["n_new"] > 0,
            "mean_token_logprob": round(sum(flp) / max(1, len(flp)), 4),
            "min_token_logprob": round(min(flp), 4) if flp else None,
            "mean_entropy_full_vocab": round(sum(fen) / max(1, len(fen)), 4),
            "max_entropy_full_vocab": round(max(fen), 4) if fen else None,
            "mean_entropy_processed_scores": round(
                sum(pr["entropy_processed_scores"]) / max(1, pr["n_new"]), 4),
            "n_finite_logits_in_processed_scores": pr["n_finite_in_processed"],
            "vocab_size": pr["vocab_size"],
        }

    res["capabilities"]["C1"] = {
        "pass": all(p["all_logprobs_finite"] for p in probes.values()),
        "probes": {k: {"mean_token_logprob": v["mean_token_logprob"],
                       "min_token_logprob": v["min_token_logprob"],
                       "n_generated_tokens": v["n_generated_tokens"]}
                   for k, v in probes.items()},
        "evidence": "per-token logprob finite for every generated token (from raw out.logits)",
    }
    res["capabilities"]["C2"] = {
        "pass": all(p["all_entropies_finite"] for p in probes.values()),
        "vocab_size": probes["easy"]["vocab_size"],
        "mean_entropy_full_vocab_easy": probes["easy"]["mean_entropy_full_vocab"],
        "mean_entropy_full_vocab_hard": probes["hard"]["mean_entropy_full_vocab"],
        "max_entropy_full_vocab_hard": probes["hard"]["max_entropy_full_vocab"],
        "mean_entropy_processed_scores_easy": probes["easy"]["mean_entropy_processed_scores"],
        "n_finite_logits_in_processed_scores": probes["easy"]["n_finite_logits_in_processed_scores"],
        "dynamic_range_note": (
            "The easy probe is near-deterministic, so it demonstrates only that entropy is "
            "REACHABLE. The hard (ambiguous OCR-repair) probe is what shows the signal has "
            "usable range. Compare the two means before treating entropy as informative."
        ),
        "evidence": ("exact full-vocabulary entropy from out.logits; out.scores reported "
                     "alongside to expose the top_p/top_k masking effect"),
    }
    res["probe_detail_C1_C2"] = probes

    # --- C3: sampling varies, fixed seed reproduces -------------------------
    # The doc requires BOTH halves: "PASS if independent generations vary and a
    # fixed seed reproduces". A near-deterministic prompt cannot demonstrate the
    # variation half, so use a deliberately high-entropy prompt and record the
    # measured entropy so the reader can see variation was actually possible.
    C3_PROMPT = ("Invent a surname for a fictional character. "
                 "Reply with the single word only, nothing else.")
    a = generate(tok, model, C3_PROMPT, seed=seed)
    b = generate(tok, model, C3_PROMPT, seed=seed)
    c = generate(tok, model, C3_PROMPT, seed=seed + 1)
    mean_H = sum(a["entropy_full_vocab"]) / max(1, a["n_new"])
    same_seed = a["text"] == b["text"]
    varies = a["text"] != c["text"]
    res["capabilities"]["C3"] = {
        "pass": bool(same_seed and varies),
        "same_seed_reproduces": same_seed,
        "different_seed_varies": varies,
        "mean_entropy_of_probe": round(mean_H, 4),
        "samples": {"seed_a": a["text"][:60], "seed_a_repeat": b["text"][:60],
                    "seed_b": c["text"][:60]},
        "evidence": (f"high-entropy probe (mean full-vocab entropy {mean_H:.3f} nats): "
                     f"seed={seed} twice -> {'identical' if same_seed else 'DIFFERENT'}; "
                     f"seed={seed+1} -> {'different' if varies else 'SAME'}"),
        "generation_config_override_required": (
            "YES. Inheriting Qwen2.5's shipped generation_config (top_p=0.8, top_k=20) "
            "truncates the sampling pool to ~3 of 152,064 tokens and makes independent "
            "draws collide (seeds 1234 and 1235 both returned 'Liangfu'). The audit "
            "samples with top_p=1.0, top_k=0. Any Phase-2 sampling code must do the "
            "same or self-consistency / semantic-entropy will be measured on "
            "near-duplicate samples."
        ),
    }

    # --- C4: per-sample sequence logprob ------------------------------------
    res["capabilities"]["C4"] = {
        "pass": math.isfinite(a["seq_logprob"]),
        "seq_logprob": round(a["seq_logprob"], 4),
        "length_normalised": round(a["seq_logprob_lengthnorm"], 4),
        "evidence": "sum of per-token logprobs over the sampled sequence",
    }

    # --- C5: verbalized confidence ------------------------------------------
    v = generate(tok, model,
                 "Extract the date from 'Date: 14/08/2023'. Reply as JSON exactly: "
                 '{"value": "...", "confidence": <number between 0 and 1>}',
                 max_new_tokens=64, do_sample=False)
    conf_parsed, conf_val = False, None
    try:
        s = v["text"]
        blob = s[s.index("{"): s.rindex("}") + 1]
        conf_val = float(json.loads(blob).get("confidence"))
        conf_parsed = 0.0 <= conf_val <= 1.0
    except Exception:
        pass
    res["capabilities"]["C5"] = {
        "pass": conf_parsed, "parsed_confidence": conf_val,
        "raw": v["text"][:200],
        "evidence": "model asked for JSON {value, confidence}; parsed numerically",
    }

    # --- C6: attended-region self-report, Latin vs Bengali ------------------
    # Scored against the GOLD VALUE's tokens, not the whole OCR context. An earlier
    # version accepted "any reported token appears somewhere in the context", which
    # saturated at 1.0: for 'membership number' the model reported the key label
    # ['Membership','No.',':'] and still scored a match. That cannot distinguish
    # "reported the tokens spanning the value, so a value bbox is derivable" — what
    # §5.2 actually needs — from "echoed any token on the page".
    c6 = {"latin": {"n": 0, "partial": 0, "full": 0},
          "bengali": {"n": 0, "partial": 0, "full": 0}, "detail": []}
    for p in C6_PROBES:
        prompt = (
            "Here are OCR tokens from a form:\n"
            + json.dumps(p["tokens"], ensure_ascii=False)
            + f"\n\nExtract the value of the field '{p['field']}'. "
              'Reply as JSON exactly: {"value": "...", "tokens_used": ["...", "..."]} '
              "where tokens_used lists ONLY tokens copied verbatim from the list above."
        )
        o = generate(tok, model, prompt, max_new_tokens=96, do_sample=False)
        used = None
        gold_toks = [t for t in p["gold"].split() if t]
        partial = full = False
        try:
            s = o["text"]
            blob = s[s.index("{"): s.rindex("}") + 1]
            used = json.loads(blob).get("tokens_used") or []
            hit = [g for g in gold_toks if g in used]
            partial = bool(hit)          # >=1 gold-value token reported
            full = len(hit) == len(gold_toks)  # every gold-value token reported
        except Exception:
            pass
        c6[p["script"]]["n"] += 1
        c6[p["script"]]["partial"] += int(partial)
        c6[p["script"]]["full"] += int(full)
        c6["detail"].append({"script": p["script"], "field": p["field"],
                             "gold_value_tokens": gold_toks, "tokens_used": used,
                             "partial_hit": partial, "full_cover": full,
                             "raw": o["text"][:160]})
    for k in ("latin", "bengali"):
        n = c6[k]["n"]
        c6[k]["partial_rate"] = round(c6[k]["partial"] / n, 3) if n else None
        c6[k]["full_cover_rate"] = round(c6[k]["full"] / n, 3) if n else None
    c6["probe_size_caveat"] = (
        f"MINI-PROBE ONLY: {len(C6_PROBES)} fields, not the ~20-30 the audit doc §3.4 "
        "specifies. Sufficient to check the mechanism works; NOT sufficient to decide "
        "the §3.4 Bengali-vs-Latin gate."
    )
    res["capabilities"]["C6"] = c6

    # --- C7: deterministic mode ---------------------------------------------
    d1 = generate(tok, model, "Name one colour.", do_sample=False)
    d2 = generate(tok, model, "Name one colour.", do_sample=False)
    res["capabilities"]["C7"] = {
        "pass": d1["text"] == d2["text"],
        "evidence": "two temperature=0 generations identical",
    }

    res["vram_peak"] = _vram()
    return res


def audit_row(res: dict) -> str:
    c = res["capabilities"]

    def m(k):
        return "PASS" if c[k].get("pass") else "FAIL"

    c6 = c["C6"]
    vram = res["vram_peak"]
    fit = "yes" if vram.get("cuda") and vram["peak_reserved_gb"] < vram["total_gb"] else "n/a"

    # C6 cells are deliberately NOT a bare rate. This row is destined for §6 of a
    # frozen design doc and drives the §5.2 fallback decision; a naked "1.0" from a
    # 3-field probe would read as "C6 settled, no fallback needed". It is not settled.
    def c6cell(k):
        d = c6[k]
        return (f"TEST {d['full_cover_rate']} full / {d['partial_rate']} partial "
                f"(n={d['n']}, mini-probe)")

    return (
        f"| {res['model'].split('/')[-1]} ({res['quantize']}) | {m('C1')} | {m('C2')} | {m('C3')} | "
        f"{m('C4')} | {m('C5')} | {c6cell('latin')} | {c6cell('bengali')} | "
        f"{m('C7')} | {fit} ({vram.get('peak_reserved_gb')} / {vram.get('total_gb')} GB) | "
        f"open weights, Apache-2.0 | keep (C6 unresolved — §3.4 micro-test still owed) |"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--quantize", default="none", choices=["none", "4bit", "8bit"])
    ap.add_argument("--seed", type=int, default=1234)
    a = ap.parse_args()

    try:
        res = run_audit(a.model, a.quantize, a.seed)
    except Exception as exc:
        res = {"model": a.model, "quantize": a.quantize, "failed": True,
               "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc(),
               "vram_at_failure": _vram(), "generated": date.today().isoformat()}
        print("AUDIT FAILED:", res["error"], file=sys.stderr)

    if not res.get("failed"):
        res["audit_row"] = audit_row(res)

    slug = a.model.split("/")[-1].replace(".", "_")
    out = OUT_DIR / f"model_capability_check_{slug}_{a.quantize}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({k: v for k, v in res.items()
                      if k in ("model", "quantize", "vram_peak", "audit_row", "error")},
                     ensure_ascii=False, indent=2))
    print(f"\nwrote {out}")
    return 1 if res.get("failed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
