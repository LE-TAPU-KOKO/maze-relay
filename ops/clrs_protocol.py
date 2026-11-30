"""Seal CLRS-Text LCS continuation comparisons from a pinned test shard."""
import argparse
from hashlib import file_digest
from pathlib import Path

from harness.eval.clrs import MATRIX
from harness.eval.contracts import Edition
from harness.eval.registry import Registry
from harness.tasks import ARTIFACTS

from .platform import atomic_json

DATA = "universal/clrs/test_1.parquet"
SOURCE = "https://huggingface.co/datasets/smcleish/CLRS-Text-test/tree/83205bf85c630749da410e784226364cf4a2d7eb"
DIGEST = "7cc96ef25201d7e7dad3b78e8cecdb0775654b85b940a402d5d27b02f5bea5d2"


def manifest(sizes, cases_per_size):
    import pyarrow.parquet as pq

    path = ARTIFACTS/DATA
    with path.open("rb") as stream:
        if file_digest(stream,"sha256").hexdigest() != DIGEST:
            raise ValueError("CLRS-Text shard does not match its pinned digest")
    cases = []
    for size in sizes:
        rows = pq.read_table(path,columns=["question","answer"],filters=[
            ("algo_name","=","lcs_length"),("length","=",size)
        ]).slice(0,cases_per_size).to_pylist()
        if len(rows) != cases_per_size:
            raise ValueError(f"Requested cases exceed the sealed shard at length {size}")
        for i,row in enumerate(rows):
            # The author brief strips the prompt and compares the final b matrix.
            # Dataset answers may include intermediate matrices before it.
            final = row["answer"].rsplit("|",1)[-1].strip()
            if not MATRIX.fullmatch(final):
                raise ValueError("No final reference matrix in the pinned answer")
            cases.append({"id":f"lcs-{size}-{i:03}","input":row["question"].strip(),
                          "expected":final,"group":f"length-{size}"})
    edition = Edition(id="clrs-text-lcs",title="CLRS-Text LCS recurrence",task="clrs-lcs",verifier="clrs-text-lcs-exact-v1",
                      budget_ms=20000,visibility="public",source=SOURCE,cases=cases,models=["wsp-lcs-12","wsp-lcs-3"])
    Registry().select(edition)
    return edition


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes",type=int,nargs="+",default=[12,15],choices=range(4,16))
    parser.add_argument("--count",type=int,default=6,choices=range(1,101))
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=manifest(sorted(set(args.sizes)),args.count)
    atomic_json(args.output,result.model_dump(mode="json"))
    print(f"Prepared {len(result.cases)} exact trace comparisons")


if __name__=="__main__":
    main()
