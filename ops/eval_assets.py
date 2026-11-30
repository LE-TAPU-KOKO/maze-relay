"""Fetch pinned evaluation assets and prepare the reference classifier weights."""
import argparse
import concurrent.futures
import hashlib
import json
import shutil
from pathlib import Path, PurePosixPath
import zipfile

from harness.tasks import ARTIFACTS, ROOT
from .assets import fetch
from .paper import fetch as fetch_paper
from harness.eval.adapters import INTENT


def unpack_source(name, prefix, directory="universal"):
    root = ARTIFACTS/directory
    source = root/name
    with zipfile.ZipFile(source) as archive:
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if (not path.parts or path.parts[0] != prefix
                    or path.is_absolute() or ".." in path.parts or any("\\" in part or ":" in part for part in path.parts)):
                raise ValueError("Invalid source archive member")
            if entry.is_dir():
                continue
            target = root.joinpath(*path.parts)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(archive.read(entry))


def prepare(profile):
    records=json.loads((ROOT/"configs/eval-artifacts.json").read_text())
    selected=[entry for entry in records if profile=="research" or entry["path"].startswith("universal/bank-")]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch,selected))
    if profile=="research":
        unpack_source("ebr-source.zip", "ebr-5036bda850a3db12f0db381935d1a4cbbfda9c30")
        unpack_source("trm-source.zip", "TinyRecursiveModels-413f2f5c290e4091fda8efd73c7a2b3e329e1527")
        unpack_source("source-main.zip", "fprm-b291252387b2656d7a7bc2719d9317e6d812b283", "universal/fprm")
        fetch_paper()
    bundled=ROOT/"configs"/"starter"/"intent-models.npz"
    expected=next(model["digest"] for model in json.loads((ROOT/"configs/models.json").read_text()) if model["id"]=="word-nb")
    with bundled.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=expected:
            raise ValueError("Bundled Banking77 artifact does not match the configured digest")
    INTENT.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(bundled,INTENT)
    print("Pinned evaluation assets verified")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=["starter","research"],default="starter")
    prepare(p.parse_args().profile)
