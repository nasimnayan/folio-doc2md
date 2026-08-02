"""
Download the DocILE ANNOTATED subset into ./docile

  *** ACCESS IS GATED. You must obtain a token yourself, first. ***

DocILE is not openly downloadable. Access is granted per-requester "for research
purposes" via a form on the official project page. This script will not, and
cannot, obtain a token for you and does not accept any agreement on your behalf:

    1. Read https://docile.rossum.ai/  (see "Data", plus the linked notice on the
       processing of personal data for scientific research).
    2. Submit the Dataset Access Request form: https://forms.gle/poJqGXrxoftWrUsc8
    3. You receive a secret token. Treat it as a credential.

TOKEN HANDLING — never hardcoded, never committed:
    Preferred (env var):
        export DOCILE_TOKEN=...        # PowerShell: $env:DOCILE_TOKEN="..."
        python download_docile.py
    Or from a file that is gitignored:
        python download_docile.py --token-file ~/.secrets/docile_token
    Or interactively (not echoed, not stored in shell history):
        python download_docile.py --prompt-token

    --token is deliberately NOT offered: it would leak the token into shell
    history and into the process table. The token is never written to the
    manifest, never logged, and is scrubbed from any captured subprocess output.

SCOPE — this script pulls ONLY the 'annotated-trainval' subset (the annotated
train+validation split carrying KILE/LIR field-level ground truth). It will not
download 'unlabeled' (the ~1M-document unsupervised pretraining set), 'synthetic'
(100k synthetic documents), or 'test'. That is intentional and not configurable.

HOW IT WORKS — this wraps the official downloader (download_dataset.sh) from
github.com/rossumai/docile rather than reimplementing its URL scheme, so it stays
correct if Rossum changes hosting. The invocation follows the interface documented
in the official README:

    ./download_dataset.sh TOKEN annotated-trainval data/docile --unzip

Point --docile-repo at a local clone, or let the script clone it into ./.docile_tool.

VERIFICATION: on success the target is scanned, a SHA-256 manifest is written, and
the directory is only declared usable once that scan completes. Any failure leaves
a .DOWNLOAD_INCOMPLETE marker and exits non-zero.

SIZE GATE: per project policy, if the downloaded subset exceeds 20 GB the script
stops and asks for explicit confirmation (--confirm-large) rather than proceeding.
Published per-subset byte sizes are NOT VERIFIED upstream; the annotated set is
6,680 documents.
"""
import argparse
import getpass
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "docile")
TOOL_DIR = os.path.join(HERE, ".docile_tool")
REPO_URL = "https://github.com/rossumai/docile.git"
SUBSET = "annotated-trainval"          # the ONLY subset this script will fetch
INCOMPLETE_MARKER = ".DOWNLOAD_INCOMPLETE"
MANIFEST_NAME = "download_manifest.docile.json"
SIZE_LIMIT_GB = 20

# Bookkeeping/docs that are not dataset content and must never be counted as
# evidence that the download succeeded.
NON_DATA_FILES = {INCOMPLETE_MARKER, MANIFEST_NAME, "HOW_TO_DOWNLOAD.md"}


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
        "as a complete copy.",
        file=sys.stderr,
    )
    sys.exit(1)


def get_token(args):
    """Resolve the token from env var, file, or interactive prompt. Never argv."""
    if args.token_file:
        path = os.path.expanduser(args.token_file)
        if not os.path.isfile(path):
            die(f"--token-file not found: {path}")
        token = open(path, encoding="utf-8").read().strip()
        src = f"file {path}"
    elif args.prompt_token:
        token = getpass.getpass("DocILE access token (input hidden): ").strip()
        src = "interactive prompt"
    else:
        token = os.environ.get("DOCILE_TOKEN", "").strip()
        src = "env DOCILE_TOKEN"

    if not token:
        die(
            "no access token supplied.\n"
            "  DocILE is gated — request access at https://forms.gle/poJqGXrxoftWrUsc8\n"
            "  then supply the token via DOCILE_TOKEN, --token-file, or --prompt-token.\n"
            "  Do NOT paste the token into this file or commit it to the repo."
        )
    print(f"Token source: {src} (value not shown)")
    return token


def scrub(text, token):
    return text.replace(token, "***REDACTED***") if token and text else text


def ensure_tool(args):
    """Return the path to the official download_dataset.sh."""
    if args.docile_repo:
        repo = os.path.expanduser(args.docile_repo)
    else:
        repo = TOOL_DIR
        if not os.path.isdir(os.path.join(repo, ".git")):
            print(f"Cloning official downloader into {repo} ...")
            try:
                subprocess.run(
                    ["git", "clone", "--depth", "1", REPO_URL, repo],
                    check=True,
                )
            except FileNotFoundError:
                die("git is not installed; install git or pass --docile-repo <path>")
            except subprocess.CalledProcessError as exc:
                die(f"git clone failed ({exc.returncode}); pass --docile-repo <path>")

    script = os.path.join(repo, "download_dataset.sh")
    if not os.path.isfile(script):
        die(f"download_dataset.sh not found in {repo}")
    try:
        os.chmod(script, 0o755)
    except OSError:
        pass
    return script


def find_bash():
    """Absolute path to a real bash, or None.

    A bare "bash" is unsafe on Windows: subprocess resolves it through
    CreateProcess, which searches System32 *before* any PATH directory. It
    therefore picks C:\\Windows\\System32\\bash.exe — the WSL launcher stub —
    even when Git Bash sits first on PATH. On a machine without WSL that stub
    exits 1 with "Windows Subsystem for Linux must be updated", which looks
    like a download failure but never ran the downloader at all. So: resolve
    to an absolute path and skip the stub.
    """
    candidates = [shutil.which("bash")]
    candidates += [
        r"C:\Program Files\Git\usr\bin\bash.exe",
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\usr\bin\bash.exe",
    ]
    root = os.environ.get("SystemRoot", r"C:\Windows").lower()
    stub_dirs = (os.path.join(root, "system32"), os.path.join(root, "sysnative"))

    for path in candidates:
        if not path or not os.path.isfile(path):
            continue
        if os.path.dirname(path).lower().startswith(stub_dirs):
            continue  # WSL launcher stub, not a usable bash
        return path
    return None


def dir_stats(root):
    """(file_count, total_bytes) counting dataset content only."""
    count = size = 0
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if name in NON_DATA_FILES:
                continue
            fp = os.path.join(dirpath, name)
            if os.path.isfile(fp):
                count += 1
                size += os.path.getsize(fp)
    return count, size


def sha256(path, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def build_manifest(root, write_hashes):
    files = {}
    for dirpath, _dirs, names in os.walk(root):
        for name in names:
            if name in NON_DATA_FILES:
                continue
            fp = os.path.join(dirpath, name)
            rel = os.path.relpath(fp, root).replace(os.sep, "/")
            entry = {"size": os.path.getsize(fp)}
            if write_hashes:
                entry["sha256"] = sha256(fp)
            files[rel] = entry
    return files


def main():
    ap = argparse.ArgumentParser(
        description="Download and verify the DocILE annotated-trainval subset.",
        epilog="DocILE requires an access token you must request yourself.",
    )
    ap.add_argument("--token-file", help="path to a gitignored file holding the token")
    ap.add_argument("--prompt-token", action="store_true",
                    help="prompt for the token (hidden input)")
    ap.add_argument("--docile-repo",
                    help="path to an existing clone of github.com/rossumai/docile")
    ap.add_argument("--confirm-large", action="store_true",
                    help=f"proceed even if the result exceeds {SIZE_LIMIT_GB} GB")
    ap.add_argument("--no-hash", action="store_true",
                    help="do not compute SHA-256 for the manifest (faster)")
    ap.add_argument("--verify-only", action="store_true",
                    help="skip downloading; only verify/manifest what is on disk")
    args = ap.parse_args()

    print(f"Subset:   {SUBSET}  (annotated only; unlabeled/synthetic/test excluded)")
    print(f"Target:   {TARGET}")

    if not args.verify_only:
        token = get_token(args)
        script = ensure_tool(args)

        os.makedirs(TARGET, exist_ok=True)
        with open(os.path.join(TARGET, INCOMPLETE_MARKER), "w", encoding="utf-8") as fh:
            fh.write(f"download started {datetime.now(timezone.utc).isoformat()}\n")

        bash_exe = find_bash()
        if bash_exe is None:
            die(
                "no usable bash found. Install Git for Windows (Git Bash) or WSL.\n"
                "  Note: C:\\Windows\\System32\\bash.exe is only a WSL launcher stub "
                "and is deliberately skipped."
            )

        cmd = [bash_exe, script, token, SUBSET, TARGET, "--unzip"]
        printable = " ".join(
            [bash_exe, os.path.basename(script), "***REDACTED***", SUBSET, TARGET, "--unzip"]
        )
        print(f"Running:  {printable}")
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True,
                cwd=os.path.dirname(script),
            )
        except FileNotFoundError:
            die("bash not found. On Windows run this from Git Bash or WSL.")
        except KeyboardInterrupt:
            die("interrupted by user")

        if proc.stdout:
            print(scrub(proc.stdout, token))
        if proc.returncode != 0:
            die(
                "official download_dataset.sh exited with code "
                f"{proc.returncode}:\n{scrub(proc.stderr, token)}"
            )

    count, size = dir_stats(TARGET)
    gb = size / 1e9
    if count == 0:
        die(
            "no dataset files found in the target directory — nothing was retrieved. "
            "(Documentation/bookkeeping files alone do not count as a download.)"
        )
    print(f"\nOn disk:  {count:,} files, {size:,} bytes ({gb:.2f} GB)")

    if gb > SIZE_LIMIT_GB and not args.confirm_large:
        die(
            f"downloaded data is {gb:.2f} GB, above the {SIZE_LIMIT_GB} GB policy "
            "threshold. Stopping for confirmation. Re-run with --confirm-large if "
            "this is expected, or check that no unlabeled/synthetic data was pulled."
        )

    print("Building manifest ...")
    files = build_manifest(TARGET, write_hashes=not args.no_hash)
    with open(os.path.join(TARGET, MANIFEST_NAME), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "dataset": "DocILE",
                "subset": SUBSET,
                "source": "https://docile.rossum.ai/",
                "downloader": "github.com/rossumai/docile download_dataset.sh",
                "verified_utc": datetime.now(timezone.utc).isoformat(),
                "file_count": len(files),
                "total_bytes": size,
                "hashes_computed": not args.no_hash,
                "note": "No official published checksums exist to compare against; "
                        "these hashes record what was received, for reproducibility.",
                "files": files,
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
    print("Reminder: DocILE redistribution terms are gated; do not re-publish the data.")


if __name__ == "__main__":
    main()
