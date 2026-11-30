"""Describe each published claim with the strongest evidence currently available."""
import json
from pathlib import Path

from harness.tasks import ROOT
from .platform import atomic_json

EVIDENCE = ROOT/"evidence"
TARGET = ROOT/"web"/"data"/"research.json"

CLAIMS = [
    ("Maze-Hard exact solving", "The 19,936-weight checkpoint solves every reported Maze-Hard test maze.",
     "archived deployment + offline sample", ("ab-summary.json","paper-maze-scale.json"),
     "The native A/B compares deployed stacks on 800 total units. The offline probe independently verifies optimal paths on a subset."),
    ("Size generalization", "The same maze network handles 60×60 and 100×100 generated mazes.",
     "offline sample", ("paper-maze-scale.json",),
     "These are seeded spanning-tree mazes. The production input firewall uses its own supported grid contract."),
    ("Weight efficiency", "A separately authored maze checkpoint with 928 weights solves the benchmark.",
     "official example", ("paper-compact.json",),
     "The original network with a loop cap is a compute ablation. The 928-weight artifact is a separate network."),
    ("Loop budget", "Long reasoning becomes possible by repeating one block.",
     "native A/B + paired benchmark", ("iteration-budget-summary.json","paired-iteration.json"),
     "Both arms share the original checkpoint. The 128-loop cap underperformed on longer paths."),
    ("Sudoku-Extreme", "The task-specific checkpoint solves the paper's 141,040-puzzle workload.",
     "official example", ("paper-sudoku.json",),
     "One official example checks provided clues plus every row, column and box."),
    ("Tower of Hanoi", "The task-specific transformer completes the 20-disk puzzle with optimal legal moves.",
     "offline sample", ("paper-hanoi.json",),
     "The current probe simulates each move for 3, 6 and 8 disks. It records exact legality and minimality."),
    ("Other reasoning tasks", "Separate authored networks cover checker jumping, parity, chains, and language reasoning tasks.",
     "upstream only", (), "Bring the official task-specific checkpoints, prompts and deterministic judges into a separate edition."),
    ("GraphWalks", "The paper reports perfect set-level F1 on long prompts up to 1 million tokens.",
     "upstream only", (), "Requires pinned GraphWalks cases, graph traversal ground truth and enough memory for the long-context runner."),
    ("CLRS-Text", "The paper reports graph components, spanning trees and subsequence results.",
     "upstream only", (), "Check component equivalence, minimum spanning-tree cost and exact subsequence length separately."),
    ("SATLIB", "The paper reports perfect results across three random 3-SAT sets.",
     "upstream only", (), "A satisfiable answer needs a checked assignment. An unsatisfiable answer needs a trusted checker or proof."),
    ("PlanBench", "Three task-specific checkpoints produced valid plans on the reported examples.",
     "upstream only", (), "Pin each domain and run an independent action simulator and goal checker."),
    ("Writing cost and training", "The paper compares the cost of authoring and gradient training, and reports unsuccessful random-init training.",
     "upstream only", (), "Requires the historical generation traces, model availability and matching gradient-training runs."),
    ("Direct frontier-model comparison", "The paper compares direct language-model maze answers with the authored transformer.",
     "upstream only", (), "Requires the same checkpoint, prompts, provider access and token budget. Current A/B uses trained HRM."),
]


def export():
    entries=[]
    boards=[]
    for title, claim, label, files, scope in CLAIMS:
        evidence=[]
        observations=[]
        for file in files:
            path=EVIDENCE/file
            if not path.exists():
                continue
            evidence.append(file)
            report=json.loads(path.read_text(encoding="utf-8"))
            if report.get("type")=="independent_sample":
                if report["probe"]=="maze-scale" and not boards:
                    boards=report["results"]
                observations += [{k:v for k,v in row.items() if k not in {"grid","path","runner"}} for row in report["results"]]
        entries.append({"title":title,"claim":claim,"scope":scope,
                        "label":label if evidence else "upstream only","evidence":evidence,
                        "observations":observations})
    arrival=EVIDENCE/"paced-traffic-snapshot.json"
    traffic=json.loads(arrival.read_text(encoding="utf-8")) if arrival.exists() else None
    result={"paper":"https://mbzuai-oryx.github.io/LoopedWSP/","claims":entries,"arrivals":traffic}
    atomic_json(TARGET,result)
    atomic_json(TARGET.with_name("paper-boards.json"),boards,indent=None)
    return result


if __name__=="__main__":
    export()
