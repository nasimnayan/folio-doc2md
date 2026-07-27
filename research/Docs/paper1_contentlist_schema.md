# Paper 1 — Canonical `content_list` Schema (Intermediate Representation)

**Purpose.** One parser-agnostic JSON representation of a processed document that carries **everything needed to compute every trust signal in the design doc (§3), the ground-truth label, and all condition/stratification metadata** — so signals are computed *downstream* and deterministically, and the same records feed the mechanism test, the ecological test, and the parser-diversity axis.

**Status:** `schema_version 0.2` — engineering prep (assumption-free; touches no data, commits no effect sizes). Companion machine-readable schema: `paper1_contentlist_schema.json`. First real producer: `research/contentlist_producer.py` (see §8 changelog).

**Design doc alignment:** every field below traces to a specific design-doc signal or condition (§traceability). If the design doc changes which signals exist, this schema changes with it.

---

## 1. Design principles

1. **Store raw material, derive signals downstream.** The schema holds OCR tokens+confidences+boxes, LLM reads with per-token logprobs + samples + self-reported regions, gold labels, and metadata. Signal *values* (OCR-conf-over-field, entropy, self-consistency, position-agreement, …) are **computed from this**, not baked in. A `derived_signals` cache slot exists but is optional and always recomputable.
2. **Parser-agnostic.** MarkFeed is the primary producer, but the ingestion layer mirrors the RAG-Anything `content_list` idea (a list of typed blocks with `bbox`/`page_idx`), so MinerU / PaddleOCR / Docling output can be mapped in later without touching the analysis layer.
3. **Multi-read native.** The matched-mechanism control (§5.2) needs **two minimally-different reads of the same frozen LLM over the same OCR output**. The schema therefore makes `reads` an array, not a single object — this is not optional structure.
4. **Condition/stratification is first-class.** Script, field type, corpus, template, transfer role, and OCR engine are explicit fields, because every analysis (mechanism vs ecological, numeral vs free-text stratum, per-engine robustness) slices on them.
5. **Honest nullability.** Fields that depend on unresolved MVE findings or on a specific engine's capabilities are **nullable and flagged** (§open items), never faked.

---

## 2. Structure (three levels)

```
document                     ← one per processed page/document
 ├─ image + capture metadata
 ├─ ocr (engine + token list with text/bbox/confidence/script)   ← OCR-token level
 └─ extractions[]            ← one per (field × model)            ← extraction level
      ├─ gold_value + is_correct         (ground truth)
      ├─ field_type + script             (the manipulation / stratification variables)
      ├─ reads[]                         (≥1; two for the matched pair)
      │    ├─ extracted_value, token_logprobs, token_entropies
      │    ├─ verbalized_confidence
      │    ├─ attended_region (self-reported → matched OCR tokens → bbox)
      │    └─ value_bbox, field_ocr_token_ids
      ├─ samples (N stochastic values)
      └─ derived_signals (optional cache; all recomputable)
```

---

## 3. Field-by-signal traceability (why each field exists)

| Schema field | Type | Feeds which design-doc signal / use |
|---|---|---|
| `ocr.tokens[].ocr_confidence` | float 0–1 | **TD 3.1.1** OCR confidence over field span; **TD 3.1.5** recognition |
| `ocr.tokens[].recognition_score` | float / null | **TD 3.1.5** OCR detection/recognition (null if engine doesn't expose it) |
| `ocr.tokens[].bbox`, `document.image.width/height` | ints | **TD 3.1.2** bbox geometry/layout; grounding for all spatial signals |
| `ocr.tokens[].script` | enum | **Stratification** (numeral vs free-text; §5.3) — letters only as of v0.2, see `numeral_system` |
| `ocr.tokens[].numeral_system` | enum | **Stratification** — numeral-glyph system, split from `script` in v0.2 (resolves §6 numeral-tagging open item) |
| `extractions[].field_type` | enum | **Stratification** + ExtractConf-style field-type conditioning |
| `extractions[].script` | enum | **The manipulation variable** (Latin ↔ Bengali; numeral stratum) |
| `extractions[].gold_value`, `.is_correct` | str, bool/null | **Ground truth** — the field-level correctness label the benchmark rests on |
| `reads[].token_logprobs` | float[] | **TI 3.2.1** sequence uncertainty (length-norm logprob) |
| `reads[].token_entropies` | float[] / null | **TI 3.2.1** token entropy |
| `reads[].verbalized_confidence` | float / null | **TI 3.2.4** verbalized confidence |
| `reads[].attended_region.bbox` | box / null | **TD 3.1.3** positional agreement across two reads (matched pair, TD half) |
| `reads[].extracted_value` (across reads) | str | **TI 3.2.5** value-string agreement across two reads (matched pair, TI half) |
| `reads[].value_bbox` | box / null | **TD 3.1.2** layout; **TD 3.1.4** local image quality (Laplacian at region) |
| `reads[].field_ocr_token_ids` | str[] / null | maps value → OCR tokens, so **TD 3.1.1** aggregates over the right span |
| `samples.values` | str[] | **TI 3.2.2** value self-consistency; **TI 3.2.3** semantic-entropy clustering |
| `document.corpus`, `.role`, `.condition` | enums | mechanism vs ecological test routing; source/target for the frozen-map protocol |
| `document.ocr.engine` | enum | **Parser-diversity robustness axis** (§5.5) |
| `extractions[].model.name/version/frozen` | str/bool | records the frozen backbone (§7) |

> Note: `TD 3.1.4` (Laplacian sharpness) and `TD 3.1.1` (OCR conf over field) are **computed from** `value_bbox` + the image + `ocr.tokens`; they are stored (if at all) only in `derived_signals`.

---

## 4. Worked example (a bilingual-prescription **date** field, Bengali-numeral stratum, two reads)

```json
{
  "schema_version": "0.1",
  "document": {
    "doc_id": "mf_presc_000142_p1",
    "corpus": "markfeed_bilingual",
    "role": "target",
    "condition": "within_doc_cross_script",
    "languages": ["bn", "en"],
    "template_id": "presc_clinic_A",
    "image": { "path": "/data/markfeed/presc/000142_p1.png", "width": 1654, "height": 2339,
               "capture_meta": { "dpi": 200, "source": "scan" } },
    "ocr": {
      "engine": "paddleocr_tesseract_hybrid",
      "engine_version": "markfeed-0.x",
      "tokens": [
        { "token_id": "t18", "text": "১৫/০৩/২০২৬", "bbox": [980,320,1240,372],
          "ocr_confidence": 0.71, "recognition_score": 0.68, "script": "other", "numeral_system": "bengali" },
        { "token_id": "t04", "text": "Date", "bbox": [820,320,970,372],
          "ocr_confidence": 0.99, "recognition_score": 0.99, "script": "latin", "numeral_system": "none" }
      ]
    }
  },
  "extractions": [
    {
      "field_name": "date",
      "field_type": "date",
      "script": "numeral_bengali",
      "gold_value": "2026-03-15",
      "is_correct": null,
      "label_source": null,
      "model": { "name": "qwen2.5-7b", "version": null, "frozen": true },
      "reads": [
        { "read_id": "r1", "temperature": 0.7, "extracted_value": "2026-03-15",
          "token_logprobs": [-0.02,-0.11,-0.05,-0.30], "token_entropies": [0.06,0.20,0.09,0.55],
          "verbalized_confidence": 0.9,
          "attended_region": { "reported_tokens": ["১৫/০৩/২০২৬"], "matched_ocr_token_ids": ["t18"],
                               "bbox": [980,320,1240,372] },
          "value_bbox": [980,320,1240,372], "field_ocr_token_ids": ["t18"] },
        { "read_id": "r2", "temperature": 0.7, "extracted_value": "2026-03-16",
          "token_logprobs": [-0.03,-0.15,-0.08,-0.72], "token_entropies": [0.07,0.24,0.13,1.02],
          "verbalized_confidence": 0.8,
          "attended_region": { "reported_tokens": ["১৫/০৩/২০২৬"], "matched_ocr_token_ids": ["t18"],
                               "bbox": [980,320,1240,372] },
          "value_bbox": [980,320,1240,372], "field_ocr_token_ids": ["t18"] }
      ],
      "samples": { "n": 5, "values": ["2026-03-15","2026-03-16","2026-03-15","2026-03-15","2026-03-15"] },
      "derived_signals": {
        "td_ocr_conf_value_region": 0.71, "td_position_agreement": 1.0,
        "td_local_image_quality_laplacian": null, "td_ocr_recognition": 0.68,
        "ti_seq_logprob_mean": -0.12, "ti_token_entropy_mean": 0.225,
        "ti_value_self_consistency": 0.8, "ti_semantic_entropy": null,
        "ti_verbalized_conf": 0.9, "ti_value_agreement": 0.0
      }
    }
  ]
}
```

*(Reading the example: the two reads **agree on position** (both `t18`, box identical → `td_position_agreement = 1.0`) but **disagree on value** (`2026-03-15` vs `-16` → `ti_value_agreement = 0.0`). This is exactly the matched pair — same mechanism, different evidence — and this single record already supports the H1c contrast once `is_correct` is labeled.)*

---

## 5. Parser mapping (how producers fill the schema)

| Producer | Fills | Notes |
|---|---|---|
| **MarkFeed** (primary) | full `document.ocr` (both engines), `reads`, `samples` | Tesseract-only and hybrid runs → two records differing only in `ocr.engine` (parser-diversity axis) |
| **MinerU / Docling / PaddleOCR** (future) | `ocr.tokens` (map their block/token output → token list) | their content-list blocks → our `ocr.tokens`; keeps analysis layer unchanged |
| **DocILE / CORD** (English foil) | `document` + `gold_value`/`is_correct` per their KIE labels | follow ExtractConf's DocILE/CORD field protocol for comparability |

---

## 6. Open items (flagged — resolved later, not assumed now)

- **`attended_region.bbox` reliability in Bengali.** Depends on the §5.2 MVE finding of whether the frozen LLM self-reports an attended region reliably in Bengali. **Fallback (already in design):** if unreliable, `attended_region` is derived instead from re-running OCR on two minimal image augmentations of the same field. Schema stays the same; only the *filler* changes. Until resolved, `attended_region.bbox` is nullable.
- **`samples.n`.** The stochastic-sample count is **power-dependent** and set in Phase 2 after the power analysis (OSF-first). Schema stores whatever N is chosen; no value assumed here.
- **`recognition_score`.** Nullable — not every OCR engine exposes a separate detection/recognition score (Tesseract vs hybrid differ). Consumers must handle null.
- **`is_correct` labeling protocol.** The exact human/auto labeling procedure for field-level correctness is a Phase-2 data task; schema only reserves the slot + `label_source`.
- **Script tagging of numerals — RESOLVED in v0.2.** `numeral_system` (`bengali`/`western`/`mixed`/`none`) is now a separate deterministic per-token field from `script` (letters only), fixed by `research/contentlist_producer.py::classify_token` (Unicode-range majority-class rule: Bengali letters U+0980–U+09E5 + U+09F0–U+09FB vs Bengali digits U+09E6–U+09EF vs ASCII digits vs Latin letters). `numeral_western`/`numeral_bengali` script enum values from v0.1 are retired; the worked example in §4 above uses the new fields.

---

## 7. Validity rules (for the companion JSON Schema)

A record is **valid** if: `doc_id`, `corpus`, `condition`, `image.width/height`, and `ocr.engine` are present; each `ocr.tokens[]` has `text` + `bbox` + `ocr_confidence` + `script` + `numeral_system`; each `extractions[]` has `field_name`, `field_type`, `script`, `gold_value`, and ≥1 `reads[]`; each `reads[]` has `extracted_value` + `token_logprobs`. `is_correct`, `attended_region.bbox`, `recognition_score`, `token_entropies`, `verbalized_confidence`, and `derived_signals` may be null. `extractions` itself may be an **empty array** — the schema requires the key to exist, not that it hold any records (the LLM-extraction side is a later Phase-2/3 task). The matched-mechanism analysis additionally requires **≥2 reads**.

---

## 8. Changelog

- **v0.2** (`research/contentlist_producer.py`, first real producer against this schema): split `ocr.tokens[].script` (letters-only: `latin`/`bengali`/`mixed`/`other`) from a new `numeral_system` field (`bengali`/`western`/`mixed`/`none`), resolving the §6 "script tagging of numerals" open item with a deterministic Unicode-range classifier. Added `ocr.tokens[].recognition_score_source` (`"tesseract_conf"` — recognition is always Tesseract in MarkFeed's current pipeline, plain or hybrid), `detection_score` (the region's PaddleOCR `paddle_det_score`, hybrid only, null otherwise — the detection-side counterpart to `recognition_score`), and `engine`/`config`/`page`/`reading_order` (`region_reading_order` + `block_num`/`par_num`/`line_num`/`word_num`) for MarkFeed producer traceability back to the raw `tokens/<page>.json` dump. All additions are per-token, nullable/optional except `numeral_system` (now required alongside `script`); no `document`/`extractions`-level fields changed.
- **v0.1**: initial schema (this document's §1–§6, `paper1_contentlist_schema.json`).
