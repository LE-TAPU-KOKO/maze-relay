"""Evaluate the pinned alphaXiv Tiny Recursive Model reproduction checkpoint."""
from hashlib import file_digest
import os
import sys
import time

from harness.tasks import ARTIFACTS, SYMBOLS

SOURCE = "TinyRecursiveModels-413f2f5c290e4091fda8efd73c7a2b3e329e1527"
WEIGHTS = "18e090309e90a49e87ac03da0fc1a60da678207744d1bdc605dc2f0b90aa8c6a"


class TRMMaze:
    def __init__(self):
        import torch
        from yaml import safe_load

        root = ARTIFACTS / "universal"
        path = root / "trm-maze.pth"
        with path.open("rb") as handle:
            if file_digest(handle,"sha256").hexdigest() != WEIGHTS:
                raise ValueError("TRM checkpoint digest mismatch")
        source = root / SOURCE
        sys.path.insert(0,str(source/"src"))
        from trm.models.architectures.trm import TinyRecursiveReasoningModel_ACTV1

        config = safe_load((source/"config/arch/trm.yaml").read_text())
        config["puzzle_emb_ndim"] = config["hidden_size"]
        config.update(seq_len=900,batch_size=1,num_puzzle_identifiers=1,vocab_size=6)
        self.torch=torch
        self.device=torch.device(os.getenv("TRM_DEVICE", "cpu"))
        self.steps=config["halt_max_steps"]
        self.model=TinyRecursiveReasoningModel_ACTV1(config)
        state=torch.load(path,map_location="cpu",weights_only=True)
        self.model.load_state_dict({key.removeprefix("model."): value for key,value in state.items()},strict=True)
        self.model.to(self.device).eval()

    def infer(self, grid, deadline):
        if len(grid) != 900:
            raise ValueError("TRM expects a 30×30 grid")
        torch=self.torch
        with torch.inference_mode(), torch.device(self.device):
            data={"inputs":torch.tensor([[1+SYMBOLS.index(c) for c in grid]]),
                  "puzzle_identifiers":torch.zeros(1,dtype=torch.long)}
            carry=self.model.initial_carry(data)
            for step in range(1,self.steps+1):
                if time.monotonic()>deadline:
                    raise TimeoutError()
                carry,result=self.model(carry,data)
                if bool(carry.halted.all()):
                    break
        tokens=result["logits"][0].argmax(-1).tolist()
        return "".join(SYMBOLS[i-1] if 1<=i<=len(SYMBOLS) else "?" for i in tokens),step
