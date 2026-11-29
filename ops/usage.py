"""Read only provider-reported turn usage from a Codex CLI JSONL transcript."""
import argparse
import json
from pathlib import Path

def summarize(path):
    turns=[]
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            event=json.loads(line)
            if event.get("type")=="turn.completed" and isinstance(event.get("usage"),dict):
                u=event["usage"]
                if not all(isinstance(u.get(k),int) for k in ("input_tokens","output_tokens")):
                    raise ValueError("Incomplete turn usage")
                turns.append(u)
    if not turns:
        raise ValueError("No provider-reported completed turn usage found")
    counts={k:sum(u.get(k,0) for u in turns) for k in ("input_tokens","cached_input_tokens","output_tokens")}
    return {"completed_turns":len(turns),**counts,"total_tokens":counts["input_tokens"]+counts["output_tokens"]}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("transcript",type=Path)
    print(json.dumps(summarize(p.parse_args().transcript),indent=2))
