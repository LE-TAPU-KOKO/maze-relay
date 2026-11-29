"""Fetch pinned model/runtime inputs and verify bytes before use."""
import argparse
import concurrent.futures
import hashlib
import json
import os
import tempfile
import urllib.request
from pathlib import Path
from harness.tasks import ARTIFACTS, ROOT

def selected(item):
    path = item["path"]
    return path.startswith(("HRM-checkpoint/", "HRM-cpu-reference/", "maze-30x30/", "LoopedWSP/weights/")) or path in {"LoopedWSP/LICENSE", "LoopedWSP/CITATION.cff"}

def fetch(item):
    path = ARTIFACTS / item["path"]
    def valid(p):
        if not p.is_file() or p.stat().st_size != item["bytes"]:
            return False
        with p.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"]
    if valid(path):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        urllib.request.urlretrieve(item["source"], tmp)
        if not valid(tmp):
            raise RuntimeError("Invalid artifact digest for " + item["path"])
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

if __name__ == "__main__":
    items = list(filter(selected, json.loads((ROOT/"docs/plans/reference-artifacts.lock.json").read_text())))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, items))
    print(f"Verified {len(items)} artifacts")
