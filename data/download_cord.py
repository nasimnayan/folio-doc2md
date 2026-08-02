"""
Download the CORD dataset (naver-clova-ix/cord-v2) from Hugging Face into ./cord

CORD is openly licensed (CC BY 4.0) and requires no registration or token.

Usage:
    pip install -U huggingface_hub
    python download_cord.py                # download + verify
    python download_cord.py --verify-only  # re-verify an existing copy
    python download_cord.py --no-hash      # skip SHA-256 manifest (faster)

Downloads into a 'cord' folder next to this script, preserving the dataset's
original internal structure. Nothing is renamed or restructured.

Verification: after download, every file listed in the remote repo tree must be
present locally with a byte-exact size match. Any missing file, size mismatch, or
unexpected error leaves a .DOWNLOAD_INCOMPLETE marker in the target directory and
exits non-zero. A directory carrying that marker is never reported as usable.

Expected (from the official dataset card, 2026-07-27): ~2.31 GB, 1,000 rows
(train 800 / validation 100 / test 100), Parquet.
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

REPO_ID = "naver-clova-ix/cord-v2"
REPO_TYPE = "dataset"
TARGET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cord")
INCOMPLETE_MARKER = ".DOWNLOAD_INCOMPLETE"
MANIFEST_NAME = "download_manifest.cord.json"

# Advisory only: informational, not a hard gate. CORD is well under this.
SIZE_SANITY_MAX_GB = 20


def die(msg):
    """Fail loudly: mark the target as untrustworthy and exit non-zero."""
    try:
        os.makedirs(TARGET, exist_ok=True)
        with open(os.path.join(TARGET, INCOMPLETE_MARKER), "w", encoding="utf-8") as fh:
            fh.write(f"{datetime.now(timezone.utc).isoformat()}\n{msg}\n")
    except OSError:
        pass
    sys.stdout.flush()
    print(f"\nFAILED: {msg}", file=sys.stderr)
    print(
        f"Target '{TARGET}' is marked {INCOMPLETE_MARKER} and must NOT be treated "
        "as a complete copy. Re-run this script to resume.",
        file=sys.stderr,
    )
    sys.exit(1)


def remote_files():
    """Map of repo-relative path -> expected size in bytes, from the HF API."""
    from huggingface_hub import HfApi

    try:
        tree = HfApi().list_repo_tree(REPO_ID, repo_type=REPO_TYPE, recursive=True)
        # RepoFolder entries carry no size; only RepoFile entries do.
        return {e.path: e.size for e in tree if getattr(e, "size", None) is not None}
    except Exception as exc:  # network, auth, repo moved, ...
        die(f"could not list remote repo tree for {REPO_ID}: {exc!r}")


def sha256(path, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def verify(expected, write_hashes):
    """Compare local tree against the remote manifest. Returns manifest dict."""
    print(f"\nVerifying {len(expected)} files against the remote listing ...")
    missing, mismatched, manifest = [], [], {}
    total = 0

    for rel, exp_size in sorted(expected.items()):
        local = os.path.join(TARGET, *rel.split("/"))
        if not os.path.isfile(local):
            missing.append(rel)
            continue
        got = os.path.getsize(local)
        if got != exp_size:
            mismatched.append((rel, exp_size, got))
            continue
        total += got
        manifest[rel] = {"size": got}
        if write_hashes:
            manifest[rel]["sha256"] = sha256(local)

    if missing:
        preview = "\n  ".join(missing[:10])
        more = f"\n  ... and {len(missing) - 10} more" if len(missing) > 10 else ""
        die(f"{len(missing)} expected file(s) missing after download:\n  {preview}{more}")

    if mismatched:
        lines = "\n  ".join(
            f"{p}: expected {e} bytes, got {g}" for p, e, g in mismatched[:10]
        )
        die(f"{len(mismatched)} file(s) have the wrong size (corrupt/partial):\n  {lines}")

    gb = total / 1e9
    print(f"  OK: all {len(expected)} files present, {total:,} bytes ({gb:.2f} GB)")
    if gb > SIZE_SANITY_MAX_GB:
        print(
            f"  NOTE: download exceeds the {SIZE_SANITY_MAX_GB} GB advisory threshold.",
            file=sys.stderr,
        )
    return manifest, total


def main():
    ap = argparse.ArgumentParser(description="Download and verify CORD (cord-v2).")
    ap.add_argument("--verify-only", action="store_true",
                    help="skip downloading; only verify what is already on disk")
    ap.add_argument("--no-hash", action="store_true",
                    help="do not compute SHA-256 for the manifest (faster)")
    args = ap.parse_args()

    try:
        from huggingface_hub import snapshot_download  # noqa: F401
    except ImportError:
        die("huggingface_hub is not installed. Run: pip install -U huggingface_hub")

    expected = remote_files()
    if not expected:
        die(f"remote listing for {REPO_ID} returned no files")

    exp_total = sum(expected.values())
    print(f"Repo:     {REPO_ID} ({REPO_TYPE})")
    print(f"Target:   {TARGET}")
    print(f"Expected: {len(expected)} files, {exp_total:,} bytes "
          f"({exp_total / 1e9:.2f} GB)")

    if not args.verify_only:
        os.makedirs(TARGET, exist_ok=True)
        # Mark as untrustworthy for the whole duration of the transfer.
        with open(os.path.join(TARGET, INCOMPLETE_MARKER), "w", encoding="utf-8") as fh:
            fh.write(f"download started {datetime.now(timezone.utc).isoformat()}\n")

        from huggingface_hub import snapshot_download
        try:
            snapshot_download(
                repo_id=REPO_ID,
                repo_type=REPO_TYPE,
                local_dir=TARGET,
            )
        except KeyboardInterrupt:
            die("interrupted by user (partial download left in place; re-run to resume)")
        except Exception as exc:
            die(f"snapshot_download raised {exc!r}")

    manifest, total = verify(expected, write_hashes=not args.no_hash)

    with open(os.path.join(TARGET, MANIFEST_NAME), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "repo_id": REPO_ID,
                "repo_type": REPO_TYPE,
                "verified_utc": datetime.now(timezone.utc).isoformat(),
                "file_count": len(manifest),
                "total_bytes": total,
                "hashes_computed": not args.no_hash,
                "files": manifest,
            },
            fh,
            indent=2,
            sort_keys=True,
        )

    marker = os.path.join(TARGET, INCOMPLETE_MARKER)
    if os.path.exists(marker):
        try:
            os.remove(marker)
        except OSError as exc:
            die(
                f"data verified, but the {INCOMPLETE_MARKER} marker could not be "
                f"removed ({exc!r}). Refusing to report success while the target is "
                "still flagged incomplete — delete the marker by hand once you have "
                "confirmed the contents."
            )

    print(f"\nVerified OK -> {TARGET}")
    print(f"Manifest written: {os.path.join(TARGET, MANIFEST_NAME)}")


if __name__ == "__main__":
    main()
