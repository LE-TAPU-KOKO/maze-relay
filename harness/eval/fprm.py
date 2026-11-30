"""Pinned FPRM Maze-Hard checkpoint with budgeted fixed-point inference."""
from hashlib import file_digest, sha256
import os
import sys
import time

from harness.tasks import ARTIFACTS, SYMBOLS


SOURCE = "fprm-b291252387b2656d7a7bc2719d9317e6d812b283"
WEIGHTS = "f7470825b3398e1cc56282e220a8aef7b33cb78cdd156ec27dee0d6f0cbd0c7d"
CONFIG = "4ccda9ba213553fc569a26ef4091147f12adba83c5e3944cba563708a9b9cadd"


def checked(path, digest):
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError("Pinned FPRM artifact digest mismatch")
    return path


class FPRMMaze:
    """One seeded restart, decay .996, patience 10, at most 256 iterations."""
    iterations = 256

    def __init__(self):
        import torch
        from yaml import safe_load

        root = ARTIFACTS / "universal/fprm"
        sys.path.insert(0, str(root / SOURCE))
        from models.fixed_point_reasoning.fprm import FixedPointReasoningModel_ACTV1

        self.torch = torch
        self.device = torch.device(os.getenv("FPRM_DEVICE", "cpu"))
        self.cuda = self.device.type == "cuda"
        config = safe_load(checked(root/"config.yaml", CONFIG).read_text(encoding="utf-8"))["arch"]
        config.update(batch_size=1,seq_len=900,vocab_size=6,num_puzzle_identifiers=1,max_iter_eval=self.iterations,
                      stepsize_decay_eval=.996,decay_patience=10)
        if not self.cuda:
            config["forward_dtype"] = "float32"
            torch.set_num_threads(4)
        checkpoint = torch.load(checked(root/"maze-checkpoint.pth", WEIGHTS), weights_only=True, map_location="cpu")
        state = {name.removeprefix("_orig_mod.model."): value for name,value in checkpoint.items()}
        with torch.device(self.device):
            self.model = FixedPointReasoningModel_ACTV1(config)
        self.model.load_state_dict(state, strict=True)
        self.model.eval()
        self.model.set_num_iters()

    def infer(self, grid, deadline):
        if len(grid) != 900:
            raise ValueError("FPRM requires Maze-Hard 30×30 inputs")
        torch = self.torch
        torch.manual_seed(int.from_bytes(sha256(grid.encode()).digest()[:4], "big"))
        with torch.inference_mode(), torch.device(self.device), torch.autocast("cuda",dtype=torch.bfloat16,enabled=self.cuda):
            batch = {"inputs":torch.tensor([[1+SYMBOLS.index(cell) for cell in grid]]), "puzzle_identifiers":torch.zeros(1,dtype=torch.long)}
            carry = self.model.initial_carry(batch)
            for iteration in range(1, self.iterations + 1):
                if time.monotonic() >= deadline:
                    raise TimeoutError()
                carry, output = self.model(carry,batch)
                if bool(carry.halted.all()):
                    break
        prediction = output["logits"][0].argmax(-1).tolist()
        return "".join(SYMBOLS[token-1] if 1 <= token <= len(SYMBOLS) else "?" for token in prediction), iteration


class FPRMMaze64(FPRMMaze):
    iterations = 64
