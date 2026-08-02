# Task for Claude Code: acquire the DocILE + CORD datasets

Open this file in VS Code and tell Claude Code: **"follow ACQUIRE_DATASETS.md"**.

This is a self-contained acquisition task. Everything needed is below.

---

## Context

Research project. `data/` holds the source corpora for a document-extraction study:

| Folder | Dataset | Status |
|---|---|---|
| `data/bafco/` | BaFCo (Bangla forms) | already downloaded |
| `data/cord/`  | CORD v2 (receipts)   | **to download** |
| `data/docile/`| DocILE (invoices)    | **to download — gated** |

Working directory for all commands: the `data/` folder containing this file.

---

## Rules — read before starting

1. **Do not analyse, parse, or OCR any dataset contents.** This is acquisition and
   verification only. Do not compute statistics over the data.
2. **Do not accept any licence or agreement on my behalf.** If a step requires
   registration, a signed agreement, or a licence click-through — **stop and tell
   me exactly what is required.**
3. **Do not rename or restructure** the downloaded files. Preserve each dataset's
   original internal layout.
4. **Never hardcode or commit a token.** If you ever see a token value, do not
   write it into any file.
5. **If a download exceeds 20 GB, stop and confirm with me first.**
6. Prefer the existing scripts over ad-hoc commands. Do not rewrite them unless
   they fail; if they do, report the exact error rather than working around it.

---

## Step 1 — CORD (open access, do this now)

CORD v2 is CC BY 4.0, ~2.31 GB, 1,000 samples (train 800 / val 100 / test 100),
Parquet. No registration, no token.

```bash
pip install -U huggingface_hub
python download_cord.py
```

The script downloads into `data/cord/` and then verifies every file against the
remote Hugging Face repo listing (byte-exact sizes), writes a SHA-256 manifest,
and exits non-zero on any problem.

Useful flags: `--verify-only` (re-check an existing copy), `--no-hash` (skip
hashing, faster).

**Success looks like:** `Verified OK -> .../data/cord` and no
`.DOWNLOAD_INCOMPLETE` file left in `data/cord/`.

**If it fails:** report the error. A `.DOWNLOAD_INCOMPLETE` marker means the copy
is not trustworthy — re-running resumes the transfer. Do not delete that marker
by hand to make things look finished.

---

## Step 2 — DocILE (GATED — stop here and tell me)

**DocILE cannot be downloaded without a token that I must request personally.**

Do **not** attempt to bypass this, do not look for mirrors, and do not submit the
form yourself. What is required of *me*:

1. Read the project page: https://docile.rossum.ai/ — including the linked notice
   on processing of personal data for scientific research.
2. Submit the Dataset Access Request form: https://forms.gle/poJqGXrxoftWrUsc8
3. Receive a secret token by email.

**Claude Code: pause at this step and tell me the above.** Once I confirm I have a
token, continue.

### After I have the token

I will supply it via environment variable — never as a command-line argument
(that would leak it into shell history and the process table):

```bash
export DOCILE_TOKEN=...              # PowerShell: $env:DOCILE_TOKEN="..."
python download_docile.py
```

Alternatives: `--token-file <gitignored-path>`, or `--prompt-token` for hidden
interactive input.

The script:
- fetches **only** the `annotated-trainval` subset (annotated train+val with
  KILE/LIR field-level ground truth) — this is hardcoded and not configurable;
- will **not** fetch `unlabeled` (~1M-doc pretraining set), `synthetic` (100k), or
  `test` — we do not use them;
- wraps the official `download_dataset.sh` from github.com/rossumai/docile,
  cloning it into `.docile_tool/` (or pass `--docile-repo <path>` to an existing
  clone);
- stops and demands `--confirm-large` if the result exceeds 20 GB;
- scrubs the token from all output and never writes it to the manifest.

**Requires `bash`.** On Windows, run this step from Git Bash or WSL.

---

## Step 3 — Report back

When done, tell me:

- Which datasets landed, their on-disk size and file count.
- Whether verification passed for each, and whether any `.DOWNLOAD_INCOMPLETE`
  marker remains anywhere.
- Anything you could not verify — say **"NOT VERIFIED"** rather than guessing.

Then update `data/DATA_CARD.md`: fill in the acquisition-status table near the top
(currently marked "No" for docile and cord) and add the actual measured sizes and
file counts. Leave every existing **NOT VERIFIED** flag in place unless you have
verified it from an official source — and if you do, cite the exact URL used.

---

## Reference — what these datasets are

**CORD** — *A Consolidated Receipt Dataset for Post-OCR Parsing*, Clova AI.
Source: https://github.com/clovaai/cord · Data:
https://huggingface.co/datasets/naver-clova-ix/cord-v2 · Licence **CC BY 4.0**
(research use ✔, redistribution of derived annotations ✔ with attribution).
Indonesian receipts with box/text OCR annotations and multi-level semantic parse
labels (5 superclasses, 42 subclass labels, 30 active).

**DocILE** — *Document Information Localization and Extraction Benchmark*, Rossum.
Source: https://docile.rossum.ai/ · Loader: https://github.com/rossumai/docile ·
6,680 annotated documents. Fields carry a `fieldtype`, page index, bounding box,
and optional text; for the LIR task fields are grouped into line items.
Pre-computed OCR (DocTR) ships alongside.
⚠️ The repo's MIT badge covers the **software library only, not the data**. The
dataset licence sits inside the gated access flow — **NOT VERIFIED**, and
redistribution should be treated as restricted until confirmed.

Full documentation, citations, and licence details: `data/DATA_CARD.md`.
