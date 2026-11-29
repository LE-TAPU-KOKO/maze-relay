"""Install the digest-verified Linux CLI in the local operator image."""
import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path
from urllib.error import URLError
import time

ROOT = Path(__file__).resolve().parents[1]

if __name__=="__main__":
    artifacts=json.loads((ROOT/"docs/plans/reference-artifacts.lock.json").read_text())
    info=next(a for a in artifacts if a["path"].endswith("linux_amd64.tar.gz"))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(info["source"],timeout=25) as response:
                archive=response.read()
            break
        except (URLError,TimeoutError):
            if attempt==2:
                raise
            time.sleep(2**attempt)
    if hashlib.sha256(archive).hexdigest()!=info["sha256"]:raise ValueError("CLI checksum mismatch")
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz") as tar:
        binary=tar.extractfile("flagsmith").read()
    target=Path("/usr/local/bin/flagsmith")
    target.write_bytes(binary);target.chmod(0o755)

