"""Install the digest-verified Linux CLI in the local operator image."""
import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path
from harness.tasks import ROOT

if __name__=="__main__":
    artifacts=json.loads((ROOT/"docs/plans/reference-artifacts.lock.json").read_text())
    info=next(a for a in artifacts if a["path"].endswith("linux_amd64.tar.gz"))
    archive=urllib.request.urlopen(info["source"],timeout=120).read()
    if hashlib.sha256(archive).hexdigest()!=info["sha256"]:raise ValueError("CLI checksum mismatch")
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz") as tar:
        binary=tar.extractfile("flagsmith").read()
    target=Path("/usr/local/bin/flagsmith")
    target.write_bytes(binary);target.chmod(0o755)

