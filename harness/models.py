"""Frozen model adapters. The only input to infer() is the puzzle."""
import importlib.util
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from .tasks import ARTIFACTS, SYMBOLS


class WeightWritten:
    """Reuse attention coefficients only when their input coordinates cannot change."""
    loop_limit = None

    def __init__(self):
        runner = ARTIFACTS / "LoopedWSP/weights/run.py"
        spec = importlib.util.spec_from_file_location("wsp_reference", runner)
        self.ref = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.ref)
        self.net = self.ref.load("maze")
        self.layer = self.net["layers"][0]
        layer = self.layer
        read = set(layer["Wq"].rows) | set(layer["Wk"].rows)
        written = set(layer["Wo"].cols) | set(layer["W2"].cols) | set(np.flatnonzero(layer["b2"]))
        if read & written:
            raise ValueError("Checkpoint is incompatible with static attention optimization")

    def infer(self, grid, deadline):
        n = len(grid)
        side = math.isqrt(n)
        positions = np.arange(n)
        tokens = np.array([SYMBOLS.index(c) for c in grid])
        er, ec, es = self.net["emb"]
        h = er[positions // side] + ec[positions % side] + es[tokens]
        layer = self.layer
        q, k = h @ layer["Wq"], h @ layer["Wk"]
        heads = []
        qoff = voff = 0
        for dk, dv in layer["heads"]:
            head_q, head_k = q[:, qoff:qoff+dk], k[:, qoff:qoff+dk]
            columns, weights, counts = [], [], []
            block = n if n <= 1600 else 192
            for start in range(0, n, block):
                probs = self.ref.softmax(head_q[start:start+block] @ head_k.T / math.sqrt(dk))
                rows, cols = np.nonzero(probs)
                columns.append(cols)
                weights.append(probs[rows, cols, None])
                counts.append(np.bincount(rows, minlength=len(probs)))
            starts = np.r_[0, np.cumsum(np.concatenate(counts))[:-1]]
            heads.append((np.concatenate(columns), np.concatenate(weights), starts, slice(voff, voff + dv)))
            qoff += dk
            voff += dv
        limit = min(2*n, self.loop_limit) if self.loop_limit else 2*n
        for step in range(1, limit + 1):
            if time.monotonic() >= deadline:
                raise TimeoutError("inference_deadline")
            previous = h
            v = h @ layer["Wv"]
            attended = [np.add.reduceat(v[cols, window] * weights, starts, axis=0)
                        for cols, weights, starts, window in heads]
            h = h + np.hstack(attended) @ layer["Wo"]
            h = h + np.maximum(h @ layer["W1"] + layer["b1"], 0) @ layer["W2"] + layer["b2"]
            if np.array_equal(previous, h):
                break
        out = (h @ self.net["W_out"] + self.net["b_out"]).argmax(axis=1)
        return "".join(SYMBOLS[i] for i in out), step


class WeightWritten128(WeightWritten):
    """The same verified checkpoint with a fixed maximum iteration budget."""
    loop_limit = 128


class TrainedHRM:
    def __init__(self):
        import torch
        import yaml
        sys.path.insert(0, str(ARTIFACTS / "HRM-cpu-reference"))
        from models.hrm.hrm_act_v1 import HierarchicalReasoningModel_ACTV1
        self.device = os.getenv("HRM_DEVICE", "cpu")
        self.torch = torch
        torch.set_num_threads(int(os.getenv("HRM_THREADS", "4")))
        cfg = yaml.safe_load((ARTIFACTS / "HRM-checkpoint/all_config.yaml").read_text())["arch"]
        self.limit = cfg["halt_max_steps"]
        self.model = HierarchicalReasoningModel_ACTV1(dict(cfg, batch_size=1, seq_len=900,
                                                    num_puzzle_identifiers=1, vocab_size=6))
        weights = torch.load(ARTIFACTS / "HRM-checkpoint/checkpoint", map_location="cpu", weights_only=True)
        self.model.load_state_dict({k.removeprefix("_orig_mod.model."): v for k,v in weights.items()}, strict=True)
        self.model.to(self.device).eval()

    def infer(self, grid, deadline):
        if len(grid) != 900:
            raise ValueError("HRM requires 30 by 30 inputs")
        torch = self.torch
        with torch.inference_mode(), torch.device(self.device):
            batch = {"inputs": torch.tensor([[1 + SYMBOLS.index(c) for c in grid]]),
                     "puzzle_identifiers": torch.zeros(1, dtype=torch.long)}
            carry = self.model.initial_carry(batch)
            for step in range(1, self.limit + 1):
                if time.monotonic() >= deadline:
                    raise TimeoutError("inference_deadline")
                carry, outputs = self.model(carry, batch)
                if bool(carry.halted.all()):
                    break
            tokens = outputs["logits"][0].argmax(-1).tolist()
            return "".join(SYMBOLS[i-1] if 1 <= i <= len(SYMBOLS) else "?" for i in tokens), step

