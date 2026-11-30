# Paired evaluation and replay

Use paired evaluation to answer how two deployed model adapters react to the same input, which failures the verifier catches, and how intake and fallback behave on unsupported inputs. Use the Flagsmith A/B to answer whether a randomized serving policy improves verified outcomes for the registered population. The suites have independent receipt sets and statistical questions.

## Run the suite

```sh
docker compose up -d --build
docker compose run --rm operator ops.evaluate --count 6 --seed 74019 --budget-ms 20000
```

Open **Benchmarks** in the console to see complete paired editions. Open **1v1 arena** to play a match on a shared seeded board or scrub the saved reference match. The service verifies participant membership through Flagsmith. The operator runner uses its local simulator credential. The published report has enough data to reproduce the selected test rows and inspect each normal serving receipt.

For a configured host, run `python -m ops.evaluate --count 6 --output evidence/paired-evaluation.json`. Use `--models CONTROL CANDIDATE` to select registered adapters and `--title TITLE` to name the edition. Use `--run-id UUID` to rejoin a sealed run on the same server boot. A different seed, case count, adapter digest, budget, or boot invalidates that run ID. The manifest includes dataset row IDs and puzzle hashes. The report includes per-pair verdicts, selected model, inference timings and safety HTTP results. The service stores full paths in its authorized receipt ledger.

## Test composition

| Family | Selection | Expected behavior |
|---|---|---|
| Held-out mazes | Rows unused by the sealed primary A/B schedule | Both adapters receive the same board and common per-match budget. |
| Wall shift | Seeded opening of six eligible interior walls on each paired input | Flagsmith sees the shifted trait. The verifier recomputes the new shortest route. Active containment can deliberately block model comparisons on this cohort. |
| Weighted terrain | A short expensive route and a longer cheap route | Independent solver returns a least-cost route. |
| Larger grids | Reachable 40 × 40 square | Safe solver handles it outside the 30 × 30 adapter capability. |
| Malformed and disconnected | Unknown symbols or inaccessible goal | HTTP 422 before model inference. |
| Oversized request | Request body above 16 KB | HTTP 413 before parsing. |

Warm both model workers on a training fixture before measuring held-out pairs. A case marked `verified` has a valid shortest route. A verified finisher wins over a failed model. If both verify, reported model latency decides the match. Equal timings are recorded as ties.

The report gives verified counts, discordant outcomes, exact McNemar p, and the median latency difference among pairs both models verified. Wall-shift siblings derive from the same clean input, so the reports group them by family. An arena win means the verification and latency ordering applied to that one match. The separate occurrence metric determines the A/B release decision.

## Recorded run

| Family | Sapient HRM verified | LoopedWSP verified | Median paired model latency, WSP minus HRM |
|---|---:|---:|---:|
| Clean holdout | 6/6 | 6/6 | +1,062.5 ms |
| Wall shift | 4/6 | 6/6 | +1,015.5 ms |

The suite enrolled zero identities, and all five input safety checks passed. These 12 matches are a reproducible sample for inspecting failures and replays. They do not change the archived 800-identity randomized estimate. [Evaluation JSON](../evidence/paired-evaluation.json) · [A/B scorecard](../evidence/ab-summary.json)

The paired design and replay receipts were inspired by Lux's shared environment and game replay approach. Maze Relay uses a deterministic task verifier, in keeping with test-driven evaluation workflows. The release plan and artifact lock follow the documented research experiments rather than bundling code from external benchmark frameworks. [Lux AI S3](https://github.com/Lux-AI-Challenge/Lux-Design-S3) · [DeepEval](https://github.com/confident-ai/deepeval) · [ML Intern](https://github.com/huggingface/ml-intern) · [Research record](plans/2026-11-29-event-and-research.md)
