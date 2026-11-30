export const datasets = [
  { id: "maze-checkpoint-matrix", name: "Maze-Hard", detail: "Can a model return a shortest path?", tag: "SHORTEST PATH", kind: "maze",
    compute: "Written checkpoints ran on NumPy CPU. HRM and EBR ran on CUDA." },
  { id: "maze-recursive-baselines", name: "Recursive baselines", detail: "Replay the alphaXiv TRM reproduction and Energy-Based Reasoner on the shared Maze-Hard cases.", tag: "CHECKPOINT COMPARISON", kind: "maze",
    compute: "Both profiles ran on CUDA." },
  { id: "maze-fixed-compute", name: "FPRM compute comparison", detail: "Compare fixed-point caps, original LoopedWSP, and the TRM reproduction on 50 held-out mazes.", tag: "COMPUTE SCALING", kind: "maze",
    compute: "FPRM and TRM ran on CUDA. LoopedWSP ran on NumPy CPU. Recurrence counts use each architecture's native unit." },
  { id: "maze-full-holdout", name: "Maze-Hard full test split", detail: "Inspect 2,000 results from LoopedWSP and Sapient HRM on all 1,000 published test boards.", tag: "COMPLETE TEST SPLIT", kind: "maze",
    compute: "LoopedWSP used six CPU lanes. HRM used up to four CUDA workers. Request latency reflects that concurrent configuration." },
  { id: "maze-ebr-breadth", name: "EBR restart selection", detail: "Compare one start with the lowest-energy result of five starts on the same 50 mazes.", tag: "COMPUTE SCALING", kind: "maze",
    compute: "Both profiles ran on CUDA for 16 segments. The five-start profile selects by model energy before verification." },
  { id: "maze-weight-efficiency", name: "Written weight efficiency", detail: "Compare the original LoopedWSP and five compact checkpoints on the same six held-out boards.", tag: "PARAMETER EFFICIENCY", kind: "maze",
    compute: "Six CPU lanes ran together. Each profile used its prescribed recurrence. This is a bounded diagnostic pilot." },
  { id: "clrs-text-lcs", name: "CLRS-Text LCS recurrence", detail: "Inspect final trace matrices from the author profile and an early-exit ablation on sequences of length 12 and 15.", tag: "ALGORITHMIC REASONING", kind: "clrs-lcs",
    compute: "Both profiles used the same written checkpoint and NumPy CPU runner. The comparison changes only the recurrence count." },
  { id: "reference-v1", name: "Reference robustness", detail: "Inspect the original paired run on holdout and generated maze families.", tag: "ROBUSTNESS", kind: "maze", timing: "Model p95" },
  { id: "budget-v1", name: "Iteration budget", detail: "See which cases change outcome with the capped LoopedWSP checkpoint.", tag: "RUNTIME BUDGET", kind: "maze", timing: "Model p95" },
  { id: "banking-intent", name: "Banking77", detail: "Can a model route a customer request to the right queue?", tag: "INTENT CLASSIFICATION", kind: "intent" },
  { id: "hanoi-legal", name: "Tower of Hanoi", detail: "Can a model finish with a legal minimal sequence?", tag: "PLANNING", kind: "hanoi" },
  { id: "sudoku-extreme", name: "Sudoku-Extreme", detail: "Replay exact solutions from LoopedWSP and EBR on two held-out boards.", tag: "CONSTRAINT SOLVING", kind: "sudoku" },
  { id: "kaggle-maze-baselines", name: "Kaggle Notebook faceoff", detail: "Replay independently verified predictions from two portable notebook baselines.", tag: "NOTEBOOK INTEGRATION", kind: "maze", timing: "Notebook p95" },
];

export async function read(path) {
  const response = await fetch(path, { signal: AbortSignal.timeout(6500) });
  if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("This data source is currently unavailable.");
  }
  return response.json();
}

export function scoreRows(data) {
  return Object.values(data.models).map(model => {
    if (data.scores) return { ...model, ...(data.scores[model.id] ?? {total:0,verified:0}) };
    const results = data.receipts.filter(row => row.model === model.id && row.result).map(row => row.result);
    const times = results.map(row => row.duration_ms).sort((a, b) => a - b);
    return { ...model, total: results.length, verified: results.filter(row => row.verified).length,
      p95: times[Math.ceil(times.length * .95) - 1] };
  }).sort((a, b) => b.verified - a.verified);
}

export const describe = value => String(value ?? "waiting").replaceAll("-", " ").replaceAll("_", " ");
export const millis = value => typeof value === "number" ? (value >= 1000 ? (value/1000).toFixed(2) + " s" : value.toFixed(1) + " ms") : "—";
export const percent = value => typeof value === "number" ? (value*100).toFixed(1) + "%" : "—";
