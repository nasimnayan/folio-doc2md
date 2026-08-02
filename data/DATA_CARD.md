# DATA CARD

Source-corpus documentation for the three document-extraction datasets used in this
study. Compiled from each dataset's **official** documentation only (project sites,
GitHub, Hugging Face). No dataset contents were inspected, no statistics were computed,
and no OCR was run. File counts for BaFCo and CORD are read from the downloaded copies in
`data/bafco/` and `data/cord/` (directory listing and file sizes only — no contents read).

Anything that could not be confirmed from an official source is marked **NOT VERIFIED**.

Compiled: 2026-07-27; updated 2026-07-28 (CORD acquired — see acquisition status below).

Acquisition status (updated 2026-07-28):

| Dataset | In `data/` yet? | Payload measured | Files | Blocker |
|---|---|---|---|---|
| bafco  | Yes (`data/bafco/`) | ~330 MB incl. HF cache | 1,443 (incl. `.cache/`) | — |
| cord   | **Yes** (`data/cord/`) | **2,307,287,084 B (2.31 GB)** | **9 dataset files** (+2 bookkeeping) | — |
| docile | **Yes** (`data/docile/`) | **1,680,362,824 B (1.68 GB)** | **17,043** (5,680 docs × pdf/annotation/ocr) | — (access granted; `annotated-trainval` only) |

> **Network note (corrected 2026-07-28):** an earlier revision of this card stated
> that this environment could not reach huggingface.co, zenodo.org, or GitHub's
> download hosts. That is no longer accurate on the current machine —
> huggingface.co, github.com and docile.rossum.ai each returned HTTP 200 on
> 2026-07-28, and CORD was downloaded directly here. DocILE remains outstanding
> for the access-token reason only, **not** for network reasons.
> See the `HOW_TO_DOWNLOAD.md` file inside each subfolder.

---

## 1. BaFCo

- **Official name:** BaFCo — A Document Understanding Benchmark for Complex Bangla Form Comprehension.
- **Source URL (used):** https://huggingface.co/datasets/Mausul/bafco
- **Related links:** code repo https://github.com/mausulazad/BaFCo ; paper https://arxiv.org/abs/2607.05614 (stated as ECCV 2026 in the dataset README).
- **Version / release date:** No explicit version tag on the repo. Release date **NOT VERIFIED** (not stated on the dataset card).
- **Licence:** Dataset **CC-BY-NC-4.0**; accompanying code MIT. Quoted verbatim from the dataset README:
  > `license: cc-by-nc-4.0`
  > "License — Code: MIT, Dataset: CC-BY-NC-4.0."
  - (i) Research use: **permitted** (non-commercial).
  - (ii) Redistribution of derived annotations: **permitted for non-commercial use with attribution and under the same terms** (CC-BY-NC-4.0). Commercial use is **not** permitted.
- **Size:** ≈342 MB (Hugging Face reports 720 files for the repo). Local copy in `data/bafco/` measures ~328 MB on disk (includes the Hugging Face download cache under `.cache/`).
- **File counts (from local `data/bafco/`):** `bafco_dla/` = 473 files; `bafco_kie/` = 244 files; plus top-level `README.md`, `.gitattributes`, `release_loader.py`. (An additional `.cache/` holds the Hugging Face download blobs.)
- **What the annotations contain (from official README):** 200 complex multi-page Bangladeshi government forms, 316 pages, 15 domains.
  - `bafco_dla/` — Document Layout Analysis: layout bounding boxes, inter-box relations, and form-level labels under a 26-entity fine-grained schema (plus a separate 5-type coarse set). Reported totals: 16,382 layout entities and 8,771 inter-field relationships. Images partitioned by domain; annotations in `all_annotations.json`.
  - `bafco_kie/` — Key Information Extraction: 1,926 key-value pairs across 156 forms, split by language (English / Bangla) with `all_annotations.json`, `en_annotations.json`, `bn_annotations.json`.
- **Citation:** No BibTeX is provided on the dataset card — **exact citation NOT VERIFIED**. Associated paper: Mausul Azad et al., "BaFCo: A Document Understanding Benchmark for Complex Bangla Form Comprehension," arXiv:2607.05614 (author list and venue details **NOT VERIFIED**).
- **Redistribution restrictions:** Non-commercial only (CC-BY-NC-4.0); attribution required; derivatives must carry the same licence.

---

## 2. DocILE  — the source corpus

> **ACCESS IS GATED. NOT DOWNLOADED. NO AGREEMENT ACCEPTED.**
> DocILE requires you to submit a data-access request and obtain a secret token
> before any download. This step was intentionally **not** performed on your behalf.

- **Official name:** DocILE — Document Information Localization and Extraction Benchmark.
- **Source URL (used):**
  - Project / access page: https://docile.rossum.ai/
  - Dataset Access Request form: https://forms.gle/poJqGXrxoftWrUsc8
  - Loader library (code): https://github.com/rossumai/docile
  - Benchmark / evaluation portal: https://rrc.cvc.uab.es/?ch=26
- **Version / release date:** Dataset released 2023 (ICDAR 2023 competition / CLEF 2023 lab). Loader library latest release v0.3.4 (2024-05-15). A dataset version string is **NOT VERIFIED**.
- **Access requirement (registration / agreement):** **YES — required.** Quoted verbatim from the official project page:
  > "Fill out the Dataset Access Request form to get access to the data for research purposes."
  And from the loader README:
  > "First you need to obtain a secret token by following the instructions at https://docile.rossum.ai/."
  You must submit the Google Form and receive a token before downloading. **STOP here and do this yourself.** The benchmark also references a legal notice, "Information duty on the processing of personal data for the purpose of scientific research" (PDF linked on the project page).
- **Licence:**
  - The **code library** `rossumai/docile` is **MIT** (verified on GitHub). *This MIT badge covers the software only — not the data.*
  - The **dataset licence** governing the images/annotations and any redistribution is presented **inside the access-request flow**, which was not completed. Its verbatim terms are **NOT VERIFIED**.
  - (i) Research use: **permitted** — access is granted "for research purposes" (official site, quoted above).
  - (ii) Redistribution of derived annotations: **NOT VERIFIED.** Distribution is token-gated and granted per-requester, which strongly implies redistribution of the data is restricted; whether derived annotations may be shared is not stated in any public source I could access. Confirm within the access agreement before redistributing anything.
- **Subsets and what to download:** The download script `download_dataset.sh` exposes four subsets: `annotated-trainval`, `test`, `synthetic`, `unlabeled`.
  - **Need:** `annotated-trainval` — annotated train+validation with field-level KILE/LIR ground truth.
  - Optional: `test` — test images (test ground truth is held out; evaluation runs through the RRC portal).
  - **Exclude:** `unlabeled` (the large ≈1M-document unsupervised pretraining set) and `synthetic` (100k synthetic documents). Not used by this study.
- **Size:** The official page states the dataset spans **106,680 documents — 6,680 annotated + 100,000 synthetic — plus almost 1M unlabeled documents.** So the annotated portion is **6,680 documents** (verified count). **Officially published per-subset byte sizes remain NOT VERIFIED** (Rossum does not publish them). ⚠️ The `unlabeled` set is understood to be very large and would exceed the 20 GB confirmation threshold — but we are excluding it.
  - **Measured on download (2026-07-28), `annotated-trainval` only:** **1,680,362,824 bytes (1.68 GB)**, **17,043 files** — `pdfs/` 5,680 files (1.1 GB), `annotations/` 5,680 files (96 MB), `ocr/` 5,680 files (437 MB), plus `train.json`, `val.json`, `trainval.json`. Well under the 20 GB rule, so no `--confirm-large` was needed and no confirmation was required.
  - **5,680 documents** in the train+val split. This is consistent with the official 6,680 annotated total (the remaining ~1,000 are the held-out `test` split, which we do not download). This 5,680 figure is *measured from the delivered subset*, not quoted from an official page.
- **What the annotations contain (from official docs):** For each annotated document, key information fields with a `fieldtype` (category/key), page index and bounding box, and optional text; for the LIR task these fields are additionally grouped into line items. Pre-computed OCR (produced with the DocTR library, with word boxes snapped to text) is shipped alongside the dataset.
- **Citation (verified, from repo and project site):**
  ```bibtex
  @misc{simsa2023docile,
      title={{DocILE} Benchmark for Document Information Localization and Extraction},
      author={{\v{S}}imsa, {\v{S}}t{\v{e}}p{\'a}n and {\v{S}}ulc, Milan and U{\v{r}}i{\v{c}}{\'a}{\v{r}}, Michal and Patel, Yash and Hamdi, Ahmed and Koci{\'a}n, Mat{\v{e}}j and Skalick{\`y}, Maty{\'a}{\v{s}} and Matas, Ji{\v{r}}{\'\i} and Doucet, Antoine and Coustaty, Micka{\"e}l and Karatzas, Dimosthenis},
      url = {https://arxiv.org/abs/2302.05658},
      journal={arXiv preprint arXiv:2302.05658},
      year={2023}
  }
  ```
- **Redistribution restrictions:** Token-gated, per-requester access "for research purposes." Redistribution terms **NOT VERIFIED** — treat as restricted until confirmed in the access agreement. Note also the benchmark rule (competition context) prohibiting use of external document datasets for benchmark submissions.

---

## 3. CORD  — the same-script foil

- **Official name:** CORD — A Consolidated Receipt Dataset for Post-OCR Parsing.
- **Source URL (used):**
  - Canonical repo: https://github.com/clovaai/cord
  - Data (recommended, v2): https://huggingface.co/datasets/naver-clova-ix/cord-v2
  - Data (v1): https://huggingface.co/datasets/naver-clova-ix/cord-v1
  - Sample (v0): Google Drive links from the repo's "Download Link" table.
- **Version / release date:** v2 released **2022-07-20** (labels corrected; `sub_group_id` attribute added). v1 released 2022-07-20. v0 sample released 2019-12-26. Use **cord-v2**.
- **Access requirement (registration / agreement):** **None.** The Hugging Face dataset is public and not gated; no form or licence-acceptance click is required.
- **Licence:** **CC BY 4.0** (verified: repo `LICENSE-CC-BY` and badge; Hugging Face card lists "License: cc-by-4.0"). Quoted verbatim from the repo:
  > "This work is licensed under a Creative Commons Attribution 4.0 International License."
  Per the CC BY 4.0 deed (creativecommons.org/licenses/by/4.0/): you are free to **Share** ("copy and redistribute the material in any medium or format") and **Adapt** ("remix, transform, and build upon the material for any purpose, even commercially"), under **Attribution** ("You must give appropriate credit ...").
  - (i) Research use: **permitted.**
  - (ii) Redistribution of derived annotations: **permitted**, including commercially, provided attribution is given (CC BY 4.0).
- **Size:** cord-v2 = **2.31 GB** total (verified on the Hugging Face card), 1,000 rows. Under the 20 GB threshold — no confirmation needed. **Measured on download (2026-07-28):** 9 files totalling **2,307,287,084 bytes (2.31 GB)**, byte-exact against the remote repo listing. On disk `data/cord/` reports 2.2 GB (`du`, binary GiB units) plus a 23 KB `.cache/huggingface/` metadata directory — unlike BaFCo, no duplicated blob cache.
- **Subsets / splits & file counts:** One `default` subset of **1,000 samples**, split **train 800 / validation 100 / test 100**. Format: **Parquet** (image + annotation columns). **Parquet shard file count — now verified:** **6 shards** — `train` in 4 shards (`train-0000{0..3}-of-00004-*.parquet`), `validation` 1 shard, `test` 1 shard; plus 3 non-Parquet repo files (`README.md`, `dataset_infos.json`, `.gitattributes`) = 9 files. Source: Hugging Face repo tree API for `naver-clova-ix/cord-v2`, https://huggingface.co/api/datasets/naver-clova-ix/cord-v2/tree/main (recursive listing, retrieved 2026-07-28). Note: the public release is this 1,000-sample subset only; the larger ~11,000-receipt collection is **not** public, and some class labels (`store_info`, `payment_info`, `etc`) were removed for legal reasons.
- **What the annotations contain (from official docs):** Indonesian receipt images with box/text OCR annotations and multi-level semantic parse labels. Schema: five superclasses and 42 subclass labels (30 active). Each record's `ground_truth` holds a `gt_parse` key-value structure plus `valid_line` entries with `quad` (four coordinates), `is_key` flag, `row_id`, `text`, `category`, `group_id`, along with `meta` (version, image_id, split, image_size), optional `roi`, and `repeating_symbol`.
- **Citation (verified, from repo):**
  ```bibtex
  @article{park2019cord,
    title={CORD: A Consolidated Receipt Dataset for Post-OCR Parsing},
    author={Park, Seunghyun and Shin, Seung and Lee, Bado and Lee, Junyeop and Surh, Jaeheung and Seo, Minjoon and Lee, Hwalsuk},
    booktitle={Document Intelligence Workshop at Neural Information Processing Systems},
    year={2019}
  }
  ```
- **Redistribution restrictions:** None beyond CC BY 4.0 attribution. (The full 11k-receipt set is simply not released; only the 1,000-sample subset is public.)

---

## Not-verified items, collected

- **BaFCo:** release date; exact citation / BibTeX / author list / venue.
- **DocILE:** dataset (as opposed to code) licence verbatim text; redistribution permissions for data and derived annotations; *officially published* per-subset byte sizes; a dataset version string. **Partly resolved 2026-07-28:** `annotated-trainval` measures 1.68 GB / 17,043 files as delivered — comfortably under 20 GB — but that is a measurement of our copy, not an upstream-published figure. The licence questions remain fully **NOT VERIFIED**.
- ~~**CORD:** exact Parquet shard file count.~~ **Resolved 2026-07-28** — 6 Parquet
  shards (train ×4, validation ×1, test ×1), 9 repo files total, verified against
  https://huggingface.co/api/datasets/naver-clova-ix/cord-v2/tree/main and matched
  byte-exactly by the download.
- **Both DocILE and CORD:** no official published per-file checksums exist to verify
  downloads against; see "Caveat on checksums" below.

## Acquisition (reproducible — run the scripts in this folder)

Acquisition is scripted so it can be reproduced from the repo rather than from
pasted commands. Run these on a normally-networked machine, from inside `data/`:

| Dataset | Script | Gated? |
|---|---|---|
| bafco  | `python download_bafco.py`  | No |
| cord   | `python download_cord.py`   | No |
| docile | `python download_docile.py` | **Yes — token required** |

Both `download_cord.py` and `download_docile.py` verify after downloading and
**fail loudly rather than leaving a silent half-download**:

- A `.DOWNLOAD_INCOMPLETE` marker is written into the target before the transfer
  begins and removed **only** after verification passes. A directory still
  carrying that marker must not be treated as a complete copy.
- CORD is checked file-by-file against the remote repo listing (every expected
  path present, byte-exact size match). Any missing file or size mismatch aborts.
- DocILE is checked for non-empty dataset content (documentation and bookkeeping
  files alone do not count) and against the 20 GB policy threshold — exceeding it
  stops the run pending explicit `--confirm-large`.
- Each writes a `download_manifest.*.json` (file list, sizes, SHA-256) into the
  target for reproducibility. Use `--no-hash` to skip hashing, `--verify-only` to
  re-check an existing copy.
- Non-zero exit on every failure path.

### 1. CORD — `python download_cord.py`
Open access, ~2.31 GB, no registration. Under the 20 GB threshold.

### 2. DocILE — `python download_docile.py` (**request access first**)
1. Read https://docile.rossum.ai/ and submit https://forms.gle/poJqGXrxoftWrUsc8
   yourself. **No agreement has been or will be accepted on your behalf.**
2. Supply the returned token **without hardcoding or committing it**:
   ```
   export DOCILE_TOKEN=...            # PowerShell: $env:DOCILE_TOKEN="..."
   python download_docile.py
   ```
   or `--token-file <gitignored-path>`, or `--prompt-token` for hidden input.
   A `--token` flag is deliberately **not** offered — it would leak the token into
   shell history and the process table. The token is never written to the manifest
   and is scrubbed from captured output.
3. The script fetches **only** `annotated-trainval`. It will not pull `unlabeled`,
   `synthetic`, or `test`; this is not configurable. It wraps the official
   `download_dataset.sh` from github.com/rossumai/docile (cloned into
   `.docile_tool/`, or pass `--docile-repo <path>`) rather than reimplementing
   Rossum's URL scheme.
4. Per-subset sizes are unpublished — if the result exceeds 20 GB the script stops
   and asks for confirmation, per project policy. (Measured 2026-07-28:
   `annotated-trainval` = 1.68 GB, so the gate did not trigger.)
5. **Windows note (fixed 2026-07-28).** `download_docile.py` originally passed a
   bare `"bash"` to `subprocess.run`. On Windows that resolves through
   `CreateProcess`, which searches `System32` **before** `PATH`, so it always
   launched `C:\Windows\System32\bash.exe` — the WSL *launcher stub* — and exited 1
   with "Windows Subsystem for Linux must be updated" without ever running the
   downloader. Reordering `PATH` does **not** help. The script now resolves an
   absolute bash via `find_bash()` and explicitly skips `System32`/`Sysnative`,
   falling back to the standard Git for Windows paths. Git Bash is sufficient;
   WSL is not required.

**Do not commit:** `DOCILE_TOKEN`, any token file, `.docile_tool/`, or the
downloaded data itself. DocILE redistribution terms are gated and NOT VERIFIED.

### Caveat on checksums
Neither DocILE nor CORD publishes official per-file checksums to validate against.
CORD is verified against sizes served by the Hugging Face API (and `huggingface_hub`
independently validates file integrity on transfer); DocILE integrity relies on the
official downloader. The SHA-256 values in the manifests record **what was
received**, enabling reproducibility checks between machines — they are **not**
verification against an upstream-published ground truth. Marked **NOT VERIFIED**.
