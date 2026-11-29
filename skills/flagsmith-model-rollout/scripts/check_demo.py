"""Verify the recorded scorecard context comparison in a Maze Relay checkout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--checkout",type=Path,default=Path.cwd())
args=parser.parse_args()
root=args.checkout.resolve()
if not (root/"ops"/"agent.py").is_file():
    parser.error("--checkout must point to a Maze Relay repository")
stats=subprocess.check_output([sys.executable,"-m","ops.agent","footprint","--archive","evidence/ab-native-results.json"],
                              cwd=root,text=True,encoding="utf-8",timeout=30)
data=json.loads(stats)
observed=(data["unfiltered"]["tokens"],data["projected"]["tokens"],data["facts_equal"])
if observed!=(431,144,True):
    raise SystemExit("The archived comparison failed to reproduce")
print(json.dumps({"unfiltered":observed[0],"projected":observed[1],"facts_equal":observed[2],
                  "saved_percent":data["saved_percent"],"encoding":data["encoding"],"scope":data["scope"]}))
