"""Bind the two declared consumer revisions to the current adapter bytes."""
from hashlib import sha256
import json
from pathlib import Path

root = Path(__file__).resolve().parent
content = (root/"adapter.py").read_text(encoding="utf-8")
digest = sha256(content.encode()).hexdigest()
records = []
for model_id,label,entry in (("battery-threshold","Voltage threshold","Threshold"),
                             ("battery-three-way","Three-way inspection","ThreeWay")):
    records.append({"id":model_id,"label":label,"revision":model_id+"-v1","digest":digest,"task":"battery",
                    "source":"adapter.py","entry":"adapter:"+entry,"device":"cpu","release_eligible":True})
(root/"models.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")
