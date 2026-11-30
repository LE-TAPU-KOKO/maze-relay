"""Bounded inference profiles for the upstream EBR checkpoints."""
from hashlib import file_digest, sha256
import os
import sys
import time
from types import SimpleNamespace

from harness.tasks import ARTIFACTS, SYMBOLS

SOURCE = "ebr-5036bda850a3db12f0db381935d1a4cbbfda9c30"
WEIGHTS = "812d1092870f30a7becc169a3526ec43b0c48a532107f69cd3cca2c8feb87cde"


class EBRMaze:
    artifact = "ebr-maze.pth"
    digest = WEIGHTS
    metadata = SimpleNamespace(seq_len=900,vocab_size=6)
    depth = 16
    draws = 1

    def __init__(self):
        import torch

        directory = ARTIFACTS / "universal"
        path = directory / self.artifact
        with path.open("rb") as stream:
            if file_digest(stream,"sha256").hexdigest() != self.digest:
                raise ValueError("EBR artifact digest mismatch")
        sys.path.insert(0, str(directory / SOURCE))
        from evaluators.common import eval_config, load_model

        from utils.checkpoint import _upgrade_checkpoint

        self.torch = torch
        self.device = torch.device(os.getenv("EBR_DEVICE","cpu"))
        torch.set_num_threads(4)
        checkpoint = _upgrade_checkpoint(torch.load(path, map_location="cpu", weights_only=True), where=self.artifact)
        config = eval_config(checkpoint,device=self.device)
        config.arch.energy_compile = False
        self.train_depth = config.arch.halt_max_steps
        self.model, _ = load_model(checkpoint,config,self.metadata,device=self.device,build_device=self.device)
        self.configure(config)

    def configure(self,config):
        from evaluators.common import apply_arch_overrides

        self.train_depth = self.depth
        apply_arch_overrides(self.model,{"halt_max_steps":self.depth,"noise_cosine":False,
            "noise_scale":float(config.arch.__pydantic_extra__["training_noise_scale"]),"init_std":1.0,"step_size":250.0})
        self.model.model.inner.eval_full_batch_reset = True

    def infer(self, grid, deadline):
        if len(grid) != 900:
            raise ValueError("EBR uses the Maze-Hard 30×30 tokenizer")
        indexes=self.predict(grid,[1+SYMBOLS.index(c) for c in grid],deadline)
        return "".join(SYMBOLS[i-1] if 1 <= i <= len(SYMBOLS) else "?" for i in indexes), self.depth

    def predict(self,value,tokens,deadline):
        torch = self.torch
        torch.manual_seed(int.from_bytes(sha256(value.encode()).digest()[:4],"big"))
        data = {"inputs":torch.tensor([tokens],device=self.device).repeat(self.draws,1),
                "labels":torch.full((self.draws,len(tokens)),-100,device=self.device,dtype=torch.long),
                "puzzle_identifiers":torch.zeros(self.draws,device=self.device,dtype=torch.long)}
        with torch.inference_mode():
            carry = self.model.initial_carry(data)
            for segment in range(self.depth):
                if time.monotonic() > deadline:
                    raise TimeoutError()
                if segment >= self.train_depth:
                    carry.halted = torch.zeros_like(carry.halted)
                carry, _, _, output, _ = self.model(carry=carry,batch=data,return_keys={"preds"})
            winner = 0 if self.draws == 1 else self.lowest_energy(carry)
        return output["preds"][winner].tolist()

    def lowest_energy(self, carry):
        torch = self.torch
        inner = self.model.model.inner
        level = inner.level
        normalized = level.normalize_descent_state(carry.inner_carry.z)
        embedded = inner.input_embeddings(carry.current_data["inputs"])
        energy = level.energy(normalized,embedded,inner.cos_sin()).float().reshape(self.draws,-1).sum(1)
        if not bool(torch.isfinite(energy).all()):
            raise ValueError("EBR returned a non-finite energy")
        return int(energy.argmin())


class EBRMazeFive(EBRMaze):
    """Five batched starts. The checkpoint's energy selects the output."""
    draws = 5


class EBRSudoku(EBRMaze):
    artifact = "ebr-sudoku.pth"
    digest = "541e57489d8239e36f4124ab63e6ce1ca73322d352e64e8b507f35a83016bd7a"
    metadata = SimpleNamespace(seq_len=81,vocab_size=11)
    depth = 64

    def configure(self,config):
        self.model.model.inner.eval_full_batch_reset = True

    def infer(self,board,deadline):
        indexes=self.predict(board,[1+int(cell) for cell in board],deadline)
        return "".join(str(i-1) if 2<=i<=10 else "0" for i in indexes),self.depth
