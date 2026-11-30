export const datasets = [
  { id: "maze-checkpoint-matrix", name: "Maze-Hard", detail: "Can a model return a shortest path?", tag: "SHORTEST PATH", kind: "maze" },
  { id: "maze-recursive-baselines", name: "Recursive baselines", detail: "Replay the alphaXiv TRM reproduction and Energy-Based Reasoner on the shared Maze-Hard cases.", tag: "CHECKPOINT COMPARISON", kind: "maze" },
  { id: "banking-intent", name: "Banking77", detail: "Can a model route a customer request to the right queue?", tag: "INTENT CLASSIFICATION", kind: "intent" },
  { id: "hanoi-legal", name: "Tower of Hanoi", detail: "Can a model finish with a legal minimal sequence?", tag: "PLANNING", kind: "hanoi" },
  { id: "sudoku-extreme", name: "Sudoku-Extreme", detail: "Replay exact solutions from LoopedWSP and EBR on two held-out boards.", tag: "CONSTRAINT SOLVING", kind: "sudoku" },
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
