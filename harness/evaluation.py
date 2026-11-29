"""Independent paired correctness and latency metrics for the arena."""
import math
import random
import statistics
from collections import Counter

from .tasks import neighbours, shortest


def perturb(grid, seed, count=6):
    """Open seeded interior walls that connect traversable cells."""
    side = math.isqrt(len(grid))
    eligible = [
        i for i, cell in enumerate(grid)
        if cell == "#" and 0 < i%side < side-1 and side <= i < len(grid)-side
        and sum(grid[j] != "#" for j in neighbours(i, side)) >= 2
    ]
    if len(eligible) < count:
        raise ValueError("Maze has too few walls for this perturbation")
    cells = list(grid)
    for i in random.Random(seed).sample(eligible, count):
        cells[i] = " "
    shifted = "".join(cells)
    if not shortest(shifted):
        raise ValueError("Perturbed maze is unreachable")
    return shifted


def pick_winner(outcomes):
    verified = [item for item in outcomes if item["reason"] == "verified"]
    if not verified:
        return None, "no_verified_finisher"
    if len(verified) == 1:
        return verified[0]["model"], "only_verified"
    best = min(item["model_ms"] for item in verified)
    fastest = [item["model"] for item in verified if item["model_ms"] == best]
    return (fastest[0], "fastest_verified") if len(fastest) == 1 else (None, "tie")


def paired_summary(runs, models):
    """Compare correctness on shared inputs before comparing verified latency."""
    control, candidate = models
    wins = Counter(r["winner"] for r in runs)
    reasons = Counter(r.get("winner_reason", "unrecorded") for r in runs)
    verified = Counter()
    discordant = Counter()
    failure_reasons = {model:Counter() for model in models}
    latency = {model:[] for model in models}
    paired_latency = []
    for run in runs:
        observations = {item["model"]:item for item in run["arena"]}
        passed = {model for model in models if observations[model]["reason"] == "verified"}
        verified.update(passed)
        if len(passed) == 1:
            discordant.update(passed)
        for model, result in observations.items():
            if model not in passed:
                failure_reasons[model][result["reason"]] += 1
        if len(passed) == 2:
            paired_latency.append(observations[candidate]["model_ms"] - observations[control]["model_ms"])
        for model in passed:
            latency[model].append(observations[model]["model_ms"])

    n = sum(discordant.values())
    tail = min(discordant[control], discordant[candidate])
    exact = min(1.0, 2*sum(math.comb(n,k) for k in range(tail+1))/(2**n))
    p95 = {model:sorted(ms)[math.ceil(.95*len(ms))-1] if ms else None for model, ms in latency.items()}
    return {
        "pairs":len(runs), "verified":{model:verified[model] for model in models},
        "match_wins":{model:wins[model] for model in models}, "tie_or_no_winner":wins[None],
        "winner_reasons":dict(reasons), "discordant":{model:discordant[model] for model in models},
        "exact_mcnemar_p":round(exact,6), "joint_verified":len(paired_latency),
        "paired_latency_delta_ms":round(statistics.median(paired_latency),2) if paired_latency else None,
        "verified_latency_p95_ms":p95,
        "failure_reasons":{model:dict(reasons) for model,reasons in failure_reasons.items()},
    }
