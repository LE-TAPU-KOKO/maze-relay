"""Reproject the original paired editions into the workspace receipt format."""
import json

from harness.tasks import ROOT
from .platform import atomic_json


def reproject(root):
    data=root/"data"
    catalog=json.loads((data/"lab.json").read_text(encoding="utf-8"))
    index=json.loads((data/"cases/index.json").read_text(encoding="utf-8"))["benchmarks"]
    for edition in catalog["editions"]:
        key=edition["id"]
        cases=[]
        jobs=[]
        models={}
        for filename in index[key]["pages"]:
            for case in json.loads((data/"cases"/filename).read_text(encoding="utf-8")):
                ident=f"case-{len(cases)}"
                cases.append({"id":ident,"input":case["grid"],"group":case["family"],"dataset_row":case["row"]})
                for lane in case["arena"]:
                    model=lane["model"]
                    source=catalog["models"][model]
                    models[model]={"id":model,"label":source["label"],"source":"recorded-workspace",
                                   "revision":source["sha256"][:12]}
                    jobs.append({"model":model,"result":{"case":ident,"verified":bool(lane["path"]),
                        "reason":lane["reason"],"duration_ms":lane["model_ms"],"iterations":lane["iterations"],"output":lane["path"] or None}})
        if len(cases)!=index[key]["count"]:
            raise ValueError(f"Unexpected case count for {key}")
        atomic_json(data/"eval"/(key+".json"),{"edition":{"id":key,"title":edition["title"]},"seal":edition["seal"],
            "counts":{"complete":len(jobs)},"models":models,"total":len(cases),"cases":cases,"receipts":jobs},indent=None)


if __name__=="__main__":
    reproject(ROOT/"web")
