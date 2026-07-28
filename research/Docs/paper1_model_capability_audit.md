# Paper 1 — Model Capability Audit (Implementation-Readiness)

**Purpose.** Verify that each candidate frozen LLM can actually produce the raw quantities the **task-independent** signals and the **matched-mechanism reads** need (design doc §3.2, §5.2). This is a **capability audit**, not a design revision: the scientific design is **frozen**. This document records *what to verify*, *how to verify it*, the *pass/swap decision rule*, and the *fallback* — and defines the one condition under which an engineering finding is allowed to interrupt the freeze (§5, blocking issue).

**Boundary rule (I am holding the line here).** Nothing below changes a hypothesis, condition, metric, or analysis. If a model lacks a capability, the response is **swap the model or use the pre-registered fallback** — never change the design. The *only* escalation is if **all** candidate models fail a capability that a **core** signal requires; that is a genuine blocker and gets flagged to you, not silently worked around.

**Scope split.** Task-**dependent** signals (OCR confidence, bbox, position, Laplacian, recognition) come from the OCR/parser, **not** the LLM — they are audited in the *next* document (parser capability), not here.

---

## 1. Capability requirements (derived from the signals — traceability)

| Cap | Capability | Needed by (design-doc signal) | Why |
|---|---|---|---|
| **C1** | Per-token **logprobs of generated tokens** | TI 3.2.1 (sequence uncertainty) | length-normalised logprob of the extracted value |
| **C2** | **Top-k alternative logprobs** per position (or full vocab) | TI 3.2.1 (token entropy) | Shannon entropy needs the per-position distribution (top-k approximation acceptable — ExtractConf used k=5) |
| **C3** | **Stochastic sampling** (temperature/top-p) + ideally **seed** | TI 3.2.2, 3.2.3; **matched-mechanism two reads (§5.2)** | N independent samples for self-consistency/semantic entropy; two temperature>0 reads for the matched pair |
| **C4** | **Per-sample sequence logprob** | TI 3.2.3 (probability-weighted semantic entropy) | *nullable* — if absent, use unweighted cluster entropy |
| **C5** | **Instruction-following for verbalized confidence** | TI 3.2.4 | model states a confidence for the value (any instruct model) |
| **C6** | **Attended-region self-report** (report nearby tokens → match to OCR) reliably, **incl. in Bengali** | matched-mechanism *position variant* (§5.2) | supplies the read's bbox; **§5.2 open item** — has a pre-registered fallback |
| **C7** | **Deterministic mode** (temperature=0) | primary extraction pass (optional) | reproducible base extraction if desired |

*(C5 is trivially met by any instruct model; C6 is the load-bearing uncertain one and already has a design fallback. C1–C3 are the hard requirements.)*

---

## 2. Candidate models — expected status (VERIFY in Phase 2; do not treat as confirmed)

Model **availability/versions** must be re-checked at Phase-2 time (2026 availability). API/library **mechanics** (how logprobs are obtained) are stable and given in §3. Shortlist seeded from MKA (all previously shown to run on Bengali).

| Model | ~Params / VRAM (fp16) | C1 logprobs | C2 top-k/entropy | C3 sampling+seed | C6 attended-region | Access / license | Expected verdict |
|---|---|---|---|---|---|---|---|
| **Qwen2.5-7B / Qwen3-8B** | 7–8B / ~15–17 GB | local: full vocab | full vocab (exact entropy) | yes | **TEST** (esp. Bengali) | open weights, local GPU | expected PASS (C1–C3 by construction) |
| **Gemma 2 9B** | 9B / ~18 GB | local: full vocab | full vocab | yes | **TEST** | open weights, local GPU | expected PASS |
| **Aya Expanse 8B** | 8B / ~16 GB | local: full vocab | full vocab | yes | **TEST** (multilingual-tuned → maybe best C6) | open weights, local GPU | expected PASS |
| **GPT-4o** (frontier anchor, scale-up) | hosted | API `logprobs=true` | `top_logprobs` (k≤~20; use 5) → top-k entropy | temperature + `seed` | **TEST** | API, paid | expected PASS with **top-k-approx** entropy caveat |

> For **open models**, C1/C2 are satisfied *by construction* via local logits (full vocabulary), so their audit reduces to: **VRAM fit, Bengali extraction quality, C6 attended-region reliability, license**. For **GPT-4o**, entropy is a **top-k approximation** (as in ExtractConf) — this is an implementation caveat, not a design change; both approaches are recorded per-signal.

---

## 3. Verification procedure (turnkey — run in Phase 2 after OSF freeze)

**C1/C2 — open models (HuggingFace `transformers`), full-vocabulary logprobs + entropy:**
```python
import torch, torch.nn.functional as F
out = model.generate(**inputs, max_new_tokens=32, do_sample=True, temperature=0.7,
                     return_dict_in_generate=True, output_scores=True)
# out.scores: tuple(gen_len) of [batch, vocab] logits
logprobs = [F.log_softmax(s, -1) for s in out.scores]           # per-position distribution
chosen = out.sequences[:, -len(out.scores):]                    # generated token ids
tok_logprob = [lp.gather(-1, c.unsqueeze(-1)) for lp, c in zip(logprobs, chosen.T)]  # C1
entropy    = [-(lp.exp() * lp).sum(-1) for lp in logprobs]       # C2 (exact, full vocab)
# PASS if tok_logprob and entropy are finite for generated tokens.
```

**C1/C2 — GPT-4o (OpenAI API), top-k logprobs:**
```python
resp = client.chat.completions.create(model="gpt-4o", messages=msgs,
        temperature=0.7, seed=123, logprobs=True, top_logprobs=5)
lp = resp.choices[0].logprobs.content            # per token: .logprob (C1) + .top_logprobs (C2, k=5)
# PASS if .logprob present per token and top_logprobs returns k alternatives.
# entropy = top-k approximation over the 5 returned alternatives (record as approx).
```

**C3 — sampling + seed:** draw N=2 (matched pair) and N=k (samples) generations at temperature>0; with a fixed seed, confirm reproducibility (open: `torch.manual_seed`; GPT-4o: `seed` param, note it is best-effort). **PASS** if independent generations vary and a fixed seed reproduces.

**C6 — attended-region micro-test (the load-bearing open item):**
1. Take a small labeled set (~20–30 fields) spanning **Latin and Bengali** fields.
2. Prompt: extract the value **and** list the nearby text tokens used (à la ExtractConf's neighbouring-text).
3. Match reported tokens → OCR tokens → derive a bbox.
4. **Metric:** fraction of fields where reported tokens are matchable to OCR tokens, reported **separately for Latin vs Bengali**.
5. **Provisional gate (tune in Phase 2, not a design commitment):** if the Bengali match rate is materially below the Latin rate *and* below a workable threshold, **trigger the pre-registered fallback** (§5.2: position variant from two minimal image-augmentation OCR reruns instead of self-report). The schema (`attended_region.bbox` nullable) already supports both fillers.

**C5/C7:** C5 — confirm the model returns a parseable confidence when asked (all expected to). C7 — confirm temperature=0 gives a stable base extraction (optional).

**Hardware/access:** confirm each open model **fits local GPU** at the intended precision; if not, record fallback = quantization (note: quantization can slightly perturb logprobs — implementation caveat, log it) or a smaller same-family variant or hosted inference. Confirm current availability + license permits research use.

---

## 4. Decision rules (pass / degrade / swap)

- **C1 or C3 fails** → the model **cannot host the core task-independent signals** → **swap the model** (design doc §7 already mandates this). Not a design change.
- **C2 (top-k) unavailable but C1 present** → entropy signal (3.2.1-entropy) **degrades to logprob-only** for that model; record which signals are unavailable for that backbone. Keep the model only if ≥2 backbones still support the full signal set (so the cross-model claim holds).
- **C4 absent** → semantic entropy uses **unweighted** cluster entropy (nullable path already in schema).
- **C6 fails in Bengali** → use the **pre-registered fallback** (augmentation-rerun position variant). The design does not change; only the filler of `attended_region` does.
- **VRAM fails** → quantize / smaller variant / hosted, with the logprob-perturbation caveat logged.

---

## 5. Blocking-issue escalation (the only thing allowed to touch the freeze)

Proceed with fallbacks for any *single-model* failure. **Escalate to you (stop, do not work around) only if:**
- **All** candidate models fail **C1** (no logprobs anywhere) → the whole task-independent-distributional family is uncomputable → genuine blocker. *(Not expected: open models give full logits locally.)*
- **All** candidate models fail **C6 in Bengali AND** the augmentation-rerun fallback also proves unreliable → the position variant of the matched pair is uncomputable → genuine blocker for H1c specifically (H1/H1b still stand on other signals).
Anything short of "all models fail a core capability" is handled by swap/fallback, silently and within the frozen design.

---

## 6. Audit results (blank — fill during Phase 2)

| Model | C1 | C2 | C3 | C4 | C5 | C6 (Latin) | C6 (Bengali) | C7 | VRAM fit | Available+licensed | Verdict (keep/swap) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-7B / Qwen3-8B |  |  |  |  |  |  |  |  |  |  |  |  |
| Gemma 2 9B |  |  |  |  |  |  |  |  |  |  |  |  |
| Aya Expanse 8B |  |  |  |  |  |  |  |  |  |  |  |  |
| GPT-4o (anchor) |  |  |  |  |  |  |  |  | n/a |  |  |  |

**Target:** ≥2 open backbones of different families passing C1–C3 (and C6 or its fallback) so the cross-model claim holds; GPT-4o as the frontier comparison anchor.

---

### 6.1 Phase-2 entry — 2026-07-28 — Qwen2.5-7B-Instruct (4-bit)

*Appended, not a revision: nothing above this line was changed. Produced by
`research/new_1/model_capability_check.py` (authored from §3 — no such script existed
previously). Host: transformers 5.14.1, torch 2.11.0+cu128, RTX 5070 Laptop 7.96 GB,
bitsandbytes NF4 + double-quant, bf16 compute.*

| Model | C1 | C2 | C3 | C4 | C5 | C6 (Latin) | C6 (Bengali) | C7 | VRAM fit | Available+licensed | Verdict | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct (4bit) | PASS | PASS | PASS | PASS | PASS | **TEST** (n=3 mini-probe) | **TEST** (n=3 mini-probe) | PASS | yes — **5.54 GB reserved / 5.34 GB allocated of 7.96 GB** | open weights, Apache-2.0 | keep | C6 unresolved; §3.4 micro-test still owed |

**C6 is recorded as TEST, deliberately not as a rate.** The built-in probe is 6 fields
(3 Latin / 3 Bengali), not the ~20–30 §3.4 specifies, and it is the load-bearing input to
the §5.2 fallback decision. For the record the observed counts were 2/3 full-cover in each
script, but **n=3 per script cannot decide the Bengali-vs-Latin gate** and must not be read
as passing it. Note an earlier scoring criterion ("any reported token appears in the OCR
context") returned a spurious 1.0/1.0 — it credited a case where the model reported the key
label `['Membership','No.',':']` instead of the value `42395`. Scoring is now anchored to the
gold **value**'s tokens. **The §3.4 micro-test remains owed.**

#### Finding (a) — `output_scores` is post-processing; full-vocab entropy MUST use `output_logits`

§3's snippet (line 50) derives entropy from `out.scores`. Those are the **processed**
distributions — temperature, `top_k` and `top_p` have already been applied. Measured on this
model while inheriting its shipped `generation_config`: **1 finite logit out of a 152,064
vocabulary**. The doc's "exact, full vocab" entropy would therefore have been computed over a
single surviving token and silently returned ≈0 — a degenerate measurement that would still
have looked like a passing C2.

**Required:** compute C1/C2 from `out.logits` (raw, pre-processing, full vocabulary), not
`out.scores`. This is an implementation correction, not a design change: the quantity in
TI 3.2.1 is unchanged. The runner reports both side by side so the gap stays visible.

*Interaction with finding (b):* once sampling is overridden per (b), `out.scores` is no
longer masked (152,064/152,064 finite). `out.logits` is still the correct source, because
`out.scores` remains temperature-scaled — but the catastrophic masking above is specifically
a consequence of the shipped decoding defaults.

#### Finding (b) — Qwen's shipped `generation_config` collapses sampling diversity

`Qwen/Qwen2.5-7B-Instruct` ships `do_sample=True, temperature=0.7, top_p=0.8, top_k=20,
repetition_penalty=1.05`. Inheriting these truncates the sampling pool to ~3 of 152,064
tokens, so nominally independent draws collide. Measured on a high-entropy prompt
(1.34 nats, so variation was genuinely available):

| Sampling settings | seed 1234 | seed 1235 | seed 1236 | finite logits |
|---|---|---|---|---|
| shipped defaults (top_p=0.8, top_k=20) | `Liangfu` | `Liangfu` | `Zhang` | 3 |
| override (top_p=1.0, top_k=0) | `Vossenfeldt` | `Liangfu` | `Zhang` | 152,064 |

**Required:** all sampling that feeds task-independent signals must override to
`top_p=1.0, top_k=0`. Without it, **TI 3.2.2 (value self-consistency) and TI 3.2.3 (semantic
entropy) would be computed over near-duplicate samples** and would understate uncertainty —
a silent validity failure, not a crash. C3 passes only with the override applied.

#### Ancillary — C1/C2 dynamic range

C1/C2 PASS establishes the quantities are **reachable**, not that they discriminate. On an
easy extraction the model is effectively deterministic (mean full-vocab entropy **0.0001**
nats). On a deliberately ambiguous OCR-repair probe (`'1S,4O8.5O'` → `15,408.50`) entropy
rises to **0.0177** mean / **0.0912** max — ~180× more range, confirming the signal moves.
Even so the absolute values stay low: this backbone remains highly confident on genuinely
ambiguous input, which is itself relevant to the calibration question and should be
re-measured on real degraded pages rather than synthetic prompts.

#### Not established here

VRAM fit is confirmed at 4-bit, but **quantization can perturb logprobs** (§3 hardware note)
and that perturbation was **not** quantified — no fp16 comparison was run. Bengali extraction
quality was not assessed. Both remain open for this backbone.
