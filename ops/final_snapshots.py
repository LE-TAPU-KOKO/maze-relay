"""Reconcile final native Maze Release snapshots against the sealed receipt CSVs."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic, sleep

from harness.tasks import ROOT, STATE
from .platform import Platform, atomic_json


def reconcile(archive, spec, snapshots):
    with archive.open(newline="",encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if len({row["synthetic_identity"] for row in rows})!=len(rows):
        raise ValueError("Archived identities are not unique")
    if not all(snapshot and snapshot["is_final"] for snapshot in snapshots.values()):
        raise ValueError("Native snapshots are still provisional")
    outcomes = snapshots["results"]["payload"]
    traffic = snapshots["exposures"]["payload"]
    if traffic["excluded_identities"]!=0:
        raise ValueError("Native exclusions differ from the sealed release")
    snapshots_by_id = {metric["metric_id"]:metric["variants"] for metric in outcomes["metrics"]}
    exposures, verified, fallback = Counter(), Counter(), Counter()
    for identity in rows:
        arm = identity["variant"]
        exposures[arm] += 1
        verified[arm] += int(identity["timely_verified"])
        fallback[arm] += identity["served"]=="rescue"
    observed = Counter()
    for bucket in traffic["timeseries"]["points"]:
        observed.update(bucket["new_identities"])
    primary = snapshots_by_id[spec["metrics"]["maze_verified_in_budget"]]
    rescue = snapshots_by_id[spec["metrics"]["solver_rescue_used"]]
    if observed!=exposures or not set(primary)==set(rescue)==set(exposures):
        raise ValueError("Native arm counts differ from the sealed archive")
    counts = {}
    for arm,count in exposures.items():
        if (primary[arm]["n"],primary[arm]["sum"],rescue[arm]["n"],rescue[arm]["sum"])!=(
                count,verified[arm],count,fallback[arm]):
            raise ValueError("Native conversion or fallback counts differ from the sealed archive")
        counts[arm] = {"exposures":count,"verified":verified[arm],"fallback":fallback[arm]}
    archive_bytes = archive.read_bytes()
    return {"archive":archive.name,"archive_sha256":sha256(archive_bytes).hexdigest(),
            "archive_sha256_lf":sha256(archive_bytes.replace(b"\r\n",b"\n")).hexdigest(),"arms":counts}


def capture(ctl, *, timeout=90):
    spec = json.loads((STATE/"platform.json").read_text(encoding="utf-8"))
    phases = {}
    for phase,decision in (("aa","control"),("ab","variant")):
        native_id = spec["phases"][phase]["id"]
        endpoint = f"experiments/{native_id}/"
        current = ctl.api(endpoint,projection="{id,status,rollout_decision,ended_at}")
        if current["status"]!="completed" or current["rollout_decision"]!=decision or not current["ended_at"]:
            raise ValueError("Native experiment differs from the sealed completion decision")
        deadline = monotonic()+timeout
        while monotonic()<deadline:
            snapshots = {key:ctl.api(endpoint+key+"/").get(key) for key in ("results","exposures")}
            if all(snapshot and snapshot["is_final"] and snapshot["as_of"]==current["ended_at"]
                   for snapshot in snapshots.values()):
                break
            sleep(3)
        else:
            raise TimeoutError(f"Final native snapshots not available for {phase}")
        reconciliation = reconcile(ROOT/"evidence"/f"{phase}-receipts.csv",spec,snapshots)
        phases[phase] = {"experiment":current,"reconciliation":reconciliation,"snapshots":snapshots}
    return {"source":"Final Flagsmith CLI v2 warehouse result and exposure snapshots","phases":phases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new evidence path")
    atomic_json(args.output,capture(Platform()))


if __name__=="__main__":
    main()
