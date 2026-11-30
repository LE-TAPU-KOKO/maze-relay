"""Preseal a bounded same-device native comparison in a disposable CPU relay."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sqlite3
from math import ceil
from time import monotonic, sleep

from harness.eval.contracts import Edition, fingerprint
from harness.eval.native import registered
from harness.eval.registry import Registry
from harness.eval.storage import Ledger
from harness.evaluation import perturb
from harness.studies import STUDIES, generated_maze, schedule_for
from harness.tasks import STATE, grid_id, puzzles, shortest
from ops.native_eval import apply, draft, plan, summarize, traffic
from ops.platform import Platform, atomic_json

SEEDS = {"cpu-proof-aa": 80570, "cpu-proof-ab": 711823}
RETAINED = {"cpu-retained-aa":284103, "cpu-retained-ab":592231}
PILOT_ROWS = frozenset({176,533,288,171,204,705})
COUNT = 80
RETAINED_BUDGET_MS = 45000


def retained_cases(study):
    release = STUDIES["ab"]
    reserved = {case["row"] for case in schedule_for("ab",release.count,release.seed)} | PILOT_ROWS
    heldout = sorted((len(shortest(row["question"])), index, row["question"])
                     for index,row in enumerate(puzzles("test")) if index not in reserved)
    middle = len(heldout)//2
    start = 0 if study.endswith("-aa") else COUNT//2
    bands = [heldout[:middle], heldout[middle:]]
    cells = []
    for band,rows in zip(("short","long"),bands):
        random.Random(884530 + len(band)).shuffle(rows)
        selected = rows[start:start+COUNT//2]
        if len(selected)!=COUNT//2:
            raise ValueError("Insufficient release-excluded holdout cases")
        for offset,(_,index,original) in enumerate(selected):
            shifted = offset%2==1
            board = perturb(original,RETAINED[study]+index,count=2) if shifted else original
            cells.append((offset,band,{"id":f"test-{index:04}","input":board,
                                      "group":("shifted" if shifted else "clean")+"-"+band}))
    return [case for _,_,case in sorted(cells)]


def edition_for(study):
    if study in RETAINED:
        return Edition(id=study,title="Same-device CPU held-out Maze · "+study[-2:].upper(),
                       task="maze",verifier="maze-any-shortest-v1",budget_ms=RETAINED_BUDGET_MS,
                       visibility="private",source="Unused Maze-Hard test rows and two-opening wall shifts",
                       cases=retained_cases(study),models=["hrm","wsp"])
    seed = SEEDS[study]
    cases = []
    for offset in range(COUNT):
        long = (offset//2) % 2 == 1
        shifted = offset % 2 == 1
        base = generated_maze(seed+offset,long)
        board = perturb(base,seed-offset,count=8) if shifted else base
        cases.append({"id":f"maze-{offset:03}","input":board,
                      "group":("shifted" if shifted else "clean")+("-long" if long else "-short")})
    return Edition(id=study,title="Same-device CPU Maze · "+study[-2:].upper(),
                   task="maze",verifier="maze-any-shortest-v1",budget_ms=10000,visibility="private",
                   source="Seeded 30x30 perfect mazes with declared eight-opening shift",
                   cases=cases,models=["hrm","wsp"])


def prepare(directory, *, retained=False):
    registry, ledger = Registry(), Ledger()
    seeds = RETAINED if retained else SEEDS
    entries, seen = {}, set()
    for study in seeds:
        edition = edition_for(study)
        boards = {grid_id(case.input) for case in edition.cases}
        if len(boards)!=COUNT or seen & boards:
            raise ValueError("Protocol must use unique and disjoint inputs")
        seen |= boards
        _, models = registry.select(edition)
        if any(model.device!="cpu" for model in models):
            raise ValueError("The preregistered roster requires CPU adapters")
        seal = ledger.seal(edition,models)
        entries[study] = {"seal":seal,"count":COUNT,"seed":seeds[study],
                          "groups":dict(Counter(case.group for case in edition.cases)),
                          "fixture_digest":fingerprint(edition.model_dump(mode="json")),
                          "roster":{model.id:model.public() for model in models}}
    body = {"format":1,"device":"CPU","load":"serial, one submitted request per sealed input",
            "budget_ms":10000,"scope":"generated clean and eight-wall-opened 30x30 mazes with two original path lengths",
            "target_gain_pp":5,"decision":"Always close at control in this isolated diagnostic.",
            "policy":"Report verified-in-budget and rescue counts independently. Require reconciled A/A before starting A/B.",
            "studies":entries}
    if retained:
        body.update(format=2,budget_ms=RETAINED_BUDGET_MS,
                    scope="Unused Maze-Hard test rows and two-opening shifts, balanced by original path-length band",
                    cohort_seed=884530,pilot_rows=sorted(PILOT_ROWS),hrm_cpu_threads=4,wsp_blas_threads=1)
    path = directory/"protocol.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8"))!=body:
        raise ValueError("Use a new output directory for a different preregistration")
    atomic_json(path,body)
    return body


def wait_report(study, ctl):
    native=registered()[study]["native_id"]
    deadline=monotonic()+60
    while monotonic()<deadline:
        for kind in ("results","exposures"):
            ctl.api(f"experiments/{native}/{kind}/refresh/","POST")
        sleep(2)
        report=summarize(study,ctl)
        if report["counts_reconciled"]:
            return report
    raise RuntimeError("Native warehouse did not reconcile before the evidence timeout")


def read_rows(study, native_id):
    # Publish a receipt index. Full paths and validation stay in the local ledger.
    fields = ("case","group","assigned","served","variant","duration_ms","reason","verified","converted")
    with sqlite3.connect((STATE/"runs.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        rows = [json.loads(row[0]) for row in db.execute(
            "SELECT receipt FROM runs WHERE json_extract(receipt,'$.experiment')=? AND json_extract(receipt,'$.phase')=?",
            (native_id,study))]
    return sorted(({key:row.get(key) for key in fields} for row in rows),key=lambda row:row["case"])


def stratify(rows):
    output = {}
    for group in sorted({row["group"] for row in rows}):
        output[group] = {}
        for variant in ("control","candidate"):
            sample = [row for row in rows if row["group"]==group and row["variant"]==variant]
            ms = sorted(row["duration_ms"] for row in sample)
            output[group][variant] = {"requests":len(sample),"verified":sum(row["verified"] for row in sample),
                                      "rescues":sum(row["served"]=="rescue" for row in sample),
                                      "p95_ms":ms[ceil(.95*len(ms))-1] if ms else None}
    return output


def run_phase(study, directory, protocol, ctl, base):
    sealed = protocol["studies"][study]
    local = Ledger().get(sealed["seal"])
    if local is None or fingerprint(local["edition"])!=sealed["fixture_digest"]:
        raise ValueError("The sealed fixture manifest differs from the preregistration")
    calibration = study[:-2]+"aa" if study.endswith("-ab") else None
    if calibration:
        aa = json.loads((directory/(calibration+".json")).read_text(encoding="utf-8"))
        if not aa["native"]["calibrated"] or aa["decision"]!={"status":"completed","decision":"control"}:
            raise ValueError("A/B requires a separately verified A/A review")
    spec = draft(study,sealed["seal"],calibration)
    current = ctl.api(f"experiments/{spec['native_id']}/",projection="{status,rollout:.experiment_rollout.rollout_percentage}")
    if current["status"]=="created" or current["rollout"]==0:
        preview = plan("start",study,ctl)
        apply("start",study,preview["approval"],actor="disposable-cpu-study-fixture")
    if current["status"]!="completed":
        # Transport also covers assignment, worker initialization and receipt persistence.
        traffic(study,base,timeout=max(45,local["edition"]["budget_ms"]/1000+20))
    report = wait_report(study,ctl)
    rows = read_rows(study,spec["native_id"])
    expected = {case["id"]:case["group"] for case in local["edition"]["cases"]}
    if len(rows)!=sealed.get("count",COUNT) or {row["case"]:row["group"] for row in rows}!=expected:
        raise ValueError("Every sealed case must have one scoped terminal receipt")
    decision=None
    if current["status"]=="completed":
        decision=ctl.api(f"experiments/{spec['native_id']}/",projection="{status,decision:.rollout_decision}")
    elif calibration or report["calibrated"]:
        reviewed=plan("close",study,ctl)
        decision=apply("close",study,reviewed["approval"],actor="disposable-cpu-study-fixture")["observed"]
    result = {"registration_sha256":sha256((directory/"protocol.json").read_bytes()).hexdigest(),
              "native":report,"decision":decision,"strata":stratify(rows),"receipts":rows}
    atomic_json(directory/(study+".json"),result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["prepare","prepare-retained",*SEEDS,*RETAINED])
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--base",default="http://relay:8787",choices=["http://relay:8787"])
    parser.add_argument("--isolated-cpu-lab",action="store_true")
    args=parser.parse_args()
    if not args.isolated_cpu_lab:
        parser.error("Use a dedicated disposable CPU Compose project")
    ctl=Platform()
    if ctl.operator["url"]!="http://flagsmith:8000":
        parser.error("The fixture intentionally targets the isolated Compose hostname only")
    if args.stage in {"prepare","prepare-retained"}:
        data=prepare(args.output,retained=args.stage=="prepare-retained")
    else:
        protocol=json.loads((args.output/"protocol.json").read_text(encoding="utf-8"))
        data=run_phase(args.stage,args.output,protocol,ctl,args.base)
        data={key:value for key,value in data.items() if key!="receipts"}
    print(json.dumps(data,separators=(",",":")),flush=True)


if __name__=="__main__":
    main()
