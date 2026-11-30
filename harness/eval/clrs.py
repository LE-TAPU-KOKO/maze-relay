"""Exact continuation of a sealed CLRS-Text LCS trace."""
import re

from harness.tasks import ARTIFACTS

from .adapters import paper_runner
from .contracts import Verdict
from .registry import Task

ROW = r"\[-?[0-9]+(?: +-?[0-9]+)*\]"
MATRIX = re.compile(r"\[(" + ROW + r"(?:, *" + ROW + r")*)\]")
PROMPT = re.compile(r"lcs_length:\s*string: " + ROW + r", key: " + ROW
                    + r", initial_trace: " + MATRIX.pattern + r"\s*trace \| b:\s*")


def trace(value):
    if not isinstance(value,str) or len(value)>2048 or not MATRIX.fullmatch(value.strip()):
        return None
    rows = [[int(cell) for cell in row[1:-1].split()] for row in re.findall(ROW,value)]
    if not 2 <= len(rows) <= 15 or any(len(row)!=len(rows) or not set(row)<={-1,0,1,2} for row in rows):
        return None
    return rows


def prepare(prompt, expected):
    match = PROMPT.fullmatch(prompt) if isinstance(prompt,str) and len(prompt)<=2048 else None
    if not match:
        raise ValueError("Supply a CLRS-Text LCS continuation prompt")
    actual = trace(expected)
    if actual is None or len(actual) != len(re.findall(ROW,match.group(1))):
        raise ValueError("Supply the sealed trace reference matrix")
    return prompt, actual


def score(prompt, output, reference):
    actual = trace(output)
    matched = actual is not None and actual == reference
    return Verdict(verified=matched, reason="verified" if matched else "trace-mismatch", output=actual)


LCS = Task("clrs-lcs","CLRS-Text LCS trace","clrs-text-lcs-exact-v1","trace",prepare,score,
           {"type":"string","maxLength":2048},{"type":"array","items":{"type":"array"}})


class WrittenLCS:
    loops = None

    def __init__(self):
        root = ARTIFACTS/"LoopedWSP/weights/more_networks"
        checkpoint = root/"clrs_lcs_length"
        self.runner = paper_runner(root/"runner/looped.py","upstream_clrs_lcs")
        self.network = self.runner.load(str(checkpoint))
        self.tokenizer = self.runner.load_tokenizer(str(checkpoint))
        if self.loops is not None:
            self.network["cfg"]["loops"] = {"const":self.loops,"lin":0,"div":1,"log2":0}

    def infer(self, prompt, deadline):
        output, metadata = self.runner.run(self.network,self.tokenizer,prompt)
        return output, metadata["R"]


class WrittenLCS3(WrittenLCS):
    loops = 3
