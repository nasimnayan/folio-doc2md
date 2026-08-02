"""
Download the BaFCo dataset (Mausul/bafco) from Hugging Face into ./bafco

Usage:
    pip install -U huggingface_hub
    python download_bafco.py

Downloads into a 'bafco' folder next to this script.
"""
import os
from huggingface_hub import snapshot_download

TARGET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bafco")

path = snapshot_download(
    repo_id="Mausul/bafco",
    repo_type="dataset",
    local_dir=TARGET,
)
print("Downloaded to:", path)
