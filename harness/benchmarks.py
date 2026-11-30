"""Create comparable public ranking cards from complete, paired evidence."""


def edition_from_report(identifier, title, report, source=None):
    if report["status"] != "complete" or report["enrolled"] or not report["pass"]:
        raise ValueError("A benchmark edition needs a complete, unscored paired run")
    families = report["paired"]
    size = sum(family["pairs"] for family in families.values())
    if not size or size != report["scheduled_pairs"]:
        raise ValueError("Rankings require the full paired workload")
    scores = [
        {"model": model, "verified": sum(family["verified"][model] for family in families.values()),
         "total": size} for model in report["adapters"]
    ]
    scores.sort(key=lambda entry: -entry["verified"])
    rank_by_score = {}
    for position, entry in enumerate(scores, 1):
        entry["rank"] = rank_by_score.setdefault(entry["verified"], position)
    return {"id": identifier, "title": title, "seal": report["manifest_sha256"],
            "seed": report["seed"], "budget_ms": report["budget_ms"], "scores": scores,
            "paired": families, "safeguards": report["safety"], "source": source}
