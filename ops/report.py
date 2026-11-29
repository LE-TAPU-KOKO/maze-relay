"""Compare native Flagsmith results with complete, independent per-request receipts."""
import argparse
import json
import csv
import hashlib
import math
import sqlite3
import statistics
from pathlib import Path
from .platform import Platform, atomic_json
from .traffic import schedule_for
from harness.tasks import STATE, ROOT

def summarize(phase,publish=True):
    ctl=Platform()
    spec=json.loads((STATE/"platform.json").read_text())
    exp=spec["phases"][phase]["id"]
    raw=ctl.api(f"experiments/{exp}/results/")["results"]
    exposure=ctl.api(f"experiments/{exp}/exposures/")["exposures"]
    if not raw or not exposure or not raw.get("payload") or not exposure.get("payload"):
        raise RuntimeError("Flagsmith has not computed both native reports")
    data=raw["payload"]
    primary=next(m for m in data["metrics"] if m["metric_id"]==spec["metrics"]["maze_verified_in_budget"])
    rescue=next(m for m in data["metrics"] if m["metric_id"]==spec["metrics"]["solver_rescue_used"])
    study=json.loads((STATE/f"study-{phase}.json").read_text())
    with sqlite3.connect(STATE/"runs.sqlite3") as db:
        records=[json.loads(x[0]) for x in db.execute("SELECT receipt FROM runs WHERE json_extract(receipt,'$.experiment')=?",(exp,))]
        pending=db.execute("SELECT count(*) FROM outbox WHERE sent!=1 AND run IN (SELECT id FROM runs WHERE json_extract(receipt,'$.experiment')=?)",(exp,)).fetchone()[0]
    expected={"control","replica" if phase=="aa" else "weight_written"}
    if set(primary["variants"])!=expected or set(rescue["variants"])!=expected:
        raise RuntimeError("Native scorecard does not yet contain both expected variants")
    native_counts={v:0 for v in expected}
    for point in exposure["payload"]["timeseries"]["points"]:
        for variant,count in point["new_identities"].items():
            if variant not in expected:raise RuntimeError("Unexpected exposure assignment")
            native_counts[variant]+=count
    arms=[];matches=True
    for variant,stats in primary["variants"].items():
        rs=[r for r in records if r["variant"]==variant]
        durations=sorted(r["ms"] for r in rs if r.get("ms") is not None)
        wins=sum(r["converted"] for r in rs);rescues=sum(r["served"]=="rescue" for r in rs)
        matches &= (len(rs)==stats["n"]==native_counts[variant] and wins==stats["sum"] and rescues==rescue["variants"][variant]["sum"])
        arms.append({"variant":variant,"exposures":stats["n"],"conversions":int(stats["sum"]),"rescues":rescues,
                     "p95_ms":round(durations[math.ceil(.95*len(durations))-1],1) if durations else None})
    control=next(a for a in arms if a["variant"]=="control")
    candidate=next(a for a in arms if a["variant"]!="control")
    if any(arm["exposures"]<=0 for arm in arms):
        raise RuntimeError("Both variants need exposures")
    result=primary["inference"].get(candidate["variant"]) or {}
    prob=result.get("chance_to_win")
    n=sum(a["exposures"] for a in arms);minor=min(a["exposures"] for a in arms)
    split_p=min(1,2*sum(math.comb(n,k) for k in range(minor+1))/(2**n))
    excluded=exposure["payload"]["excluded_identities"]
    schedule=schedule_for(phase,study["count"],study["seed"])
    expected_schedule={("sim-"+i["identity"],i["puzzle"]) for i in schedule}
    schedule_ok=(expected_schedule=={(r["identity"],r["puzzle"]) for r in records} and
                 study["schedule_sha256"]==hashlib.sha256(json.dumps(schedule,sort_keys=True).encode()).hexdigest())
    counts_ok=bool(schedule_ok and matches and not pending and all(r["status"]=="complete" and r["mode"]=="serve" for r in records) and len(records)==n==study["count"] and len({r["identity"] for r in records})==n and len({r["puzzle"] for r in records})==n)
    healthy=counts_ok and excluded==0 and split_p>.001 and (data.get("srm_p_value") is None or data["srm_p_value"]>.001)
    diff=candidate["conversions"]/candidate["exposures"]-control["conversions"]/control["exposures"]
    guard=(candidate["p95_ms"] is not None and candidate["p95_ms"]<=1000*study["deadline_s"] and
           candidate["rescues"]/candidate["exposures"]<=control["rescues"]/control["exposures"]+.02)
    interval=[result.get("ci_low"),result.get("ci_high")]
    has_inference=all(isinstance(v,(int,float)) and math.isfinite(v) for v in [prob,*interval])
    cal_ok=bool(healthy and minor>=50 and has_inference and interval[0]<=0<=interval[1])
    promote=bool(phase=="ab" and healthy and guard and diff>=.05 and has_inference and prob>.95 and interval[0]>0)
    summary={"phase":phase,"experiment":exp,"identities":n,"arms":arms,"probability":prob,"native_lift":result.get("lift"),
             "ci":[result.get("ci_low"),result.get("ci_high")],"absolute_gain_pp":round(100*diff,3),"as_of":raw["as_of"],
             "native_srm_p":data.get("srm_p_value"),"split_check_p":round(split_p,6),"excluded":excluded,
             "counts_reconciled":counts_ok,"schedule_reconciled":schedule_ok,"guardrails_pass":guard,"pending_events":pending,
             "recommendation":("calibrated" if cal_ok else "investigate") if phase=="aa" else "promote" if promote else "hold",
             "summary":f"{n} simulated identities. Ledger reconciliation {'passed' if counts_ok else 'pending'}. Absolute change {100*diff:+.2f} percentage points."}
    if publish:
        directory=Path(__import__("os").getenv("EVIDENCE_DIR",ROOT/"evidence"))
        directory.mkdir(parents=True,exist_ok=True)
        rows_by_identity={r["identity"]:r for r in records}
        with (directory/f"{phase}-receipts.csv").open("w",newline="",encoding="utf-8") as out:
            writer=csv.writer(out)
            writer.writerow(["synthetic_identity","dataset_row","puzzle_sha256_prefix","variant","assigned","served","timely_verified","reason","request_ms","model_ms","iterations"])
            for item in schedule:
                r=rows_by_identity.get("sim-"+item["identity"])
                if r:writer.writerow([item["identity"],item["row"],r["puzzle"],r["variant"],r["assigned"],r["served"],
                                      int(r["converted"]),r["reason"],r.get("ms"),r.get("model_ms"),r["iterations"]])
        if phase=="aa":atomic_json(STATE/"aa-gate.json",{"pass":cal_ok,"experiment":exp,"as_of":raw["as_of"]})
        atomic_json(STATE/"public-report.json",summary)
        for name,obj in [("native-results",raw),("native-exposures",exposure),("summary",summary),("study",study)]:
            atomic_json(directory/f"{phase}-{name}.json",obj)
    return summary

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("phase",choices=["aa","ab"]);p.add_argument("--refresh",action="store_true");args=p.parse_args()
    if args.refresh:
        ctl=Platform();spec=json.loads((STATE/"platform.json").read_text())["phases"][args.phase]
        for kind in ["results","exposures"]:
            ctl.api(f"experiments/{spec['id']}/{kind}/refresh/","POST")
        print("Requested native refresh. Read the report after the task processor finishes.")
    else:print(json.dumps(summarize(args.phase),indent=2))
