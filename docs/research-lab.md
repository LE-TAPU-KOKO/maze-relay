# Research lab guide

The four workspaces answer different questions.

| Surface | What it measures | What Flagsmith decides |
| --- | --- | --- |
| Run Monitor | The assigned and served model, request latency, fallback and per-request traits | Model route, strict-SLA override, quarantine and global stop |
| 1v1 Arena | Two models on the same generated or archived puzzle with a common deadline | Session access, enabled roster and match budget |
| Benchmarks | Verified solves on a sealed paired edition, per-family latency and discordant cases | Access and containment during evaluation |
| Experiments | Native inference on randomized, exposure-qualified serving traffic | Eligibility, assignment, experiment exposure, metrics and completion |

Public Vercel serves the evidence catalog, the recorded head-to-head match and the benchmark editions. It can replay paths in either direction, display all native scorecards, and link to the underlying receipts. The self-hosted relay runs the models, publishes live serving receipts over SSE, and lets participants start new matches under the environment's `arena_rules`. The flags and native warehouse remain on the persistent Docker stack. [Public lab](https://maze-relay.vercel.app/) · [Operator runbook](operations.md)

## Research questions and outcomes

| Study | Control verified | Candidate verified | Request p95 | Native relative lift |
| --- | --- | --- | --- | --- |
| Iteration budget | Full LoopedWSP · 69/69 | Same weights, maximum 128 loops · 36/75 | 1,797 → 954 ms | −52.00% |
| Wall shift | Sapient HRM · 37/64 | LoopedWSP · 80/80 | 781 → 1,469 ms | +72.97% |

The iteration study generated 144 solvable 30 × 30 mazes. Half have a shortest path of 38–53 moves and half have a path of 94–154. The candidate was 36/36 on short paths and 0/39 on long paths. The control was 36/36 and 33/33 respectively. These stratum counts are descriptive. Both runtimes use the same pinned weight artifact. The experiment changes the maximum number of repeated transformer applications. [Iteration budget report](../evidence/iteration-budget-summary.json) · [Native scorecard](../evidence/iteration-budget-native-results.json) · [LoopedWSP paper](https://mbzuai-oryx.github.io/LoopedWSP/)

The wall-shift study sampled 144 of the source test rows that were unused by the original release and the first paired benchmark. Each grid received eight seeded interior wall openings. The verifier recomputed optimal routes on the modified maze. The candidate's native chance to win was 99.9956%, with a 95% relative-lift interval of 36.49% to 109.46%. Latencies characterize the evaluated CPU LoopedWSP and GPU HRM stacks. The shift covers this specific input perturbation. [Wall-shift report](../evidence/wall-shift-summary.json) · [Native scorecard](../evidence/wall-shift-native-results.json)

The native warehouse counts and independently recorded schedule reconciled for all 288 identities, with zero excluded identities and an empty event outbox at both reads. Both research flags completed at control so that the studies could be archived independently of the production policy. The original experiment and SLA override continue to determine standard and strict serving decisions. The separate paired budget edition recorded 12/12 for uncapped WSP and 1/12 for capped WSP, with zero native exposures. [Native decision readbacks](../evidence/research-decisions.json) · [Paired budget report](../evidence/paired-iteration.json)

## Run a registered research experiment

Four native experiments start at 0%. Complete the A/A calibration at control before starting a comparative study. The start plan carries the study workload hash, the 50/50 variant allocation, and the keyed native options. Research submissions must use the registered phase, identity, grid fingerprint and traffic label before the relay can claim an exposure.

```sh
docker compose run --rm operator ops.agent catalog
docker compose run --rm operator ops.agent inspect --phase iteration-budget
docker compose run --rm operator ops.rollout start --phase iteration-budget
docker compose run --rm operator ops.rollout start --phase iteration-budget --approve REVIEWED_DIGEST
docker compose run --rm operator ops.traffic iteration-budget
docker compose run --rm operator ops.report iteration-budget --refresh
docker compose run --rm operator ops.report iteration-budget
docker compose run --rm operator ops.rollout control --phase iteration-budget
```

Use `wall-shift` for the second native study. Review the current close digest before approving it with `--approve`. A research study is bound to its serving boot, manifest, checkpoint digests and inference settings. Retry on the same boot with the same stable request IDs. If the process changes mid-study, start a new isolated environment for a clean measurement. Give the warehouse processor time to finish before reading the scorecard. Previously committed results stay visible while a new local environment is collecting.

The original release tool response measured 431 tokens unfiltered and 144 with the CLI projection. Reading the current wall-shift result used 364 tokens unfiltered and 143 projected, with equality checks for the required fields. [Projected wall-shift read](../evidence/wall-shift-cli-footprint.json)

## Benchmark an adapter

```sh
docker compose run --rm operator ops.evaluate --models wsp wsp128 --count 6 \
  --seed 74019 --budget-ms 20000 --title 'Iteration budget challenge'
```

The runner pins both adapter specs and a common budget in a versioned manifest. The local Benchmarks screen lists complete editions for participants. Ranks use verified solve count. Latency is reported for correct outputs by family and remains independent of rank. A tied solve count shares a rank. Closed or quarantined cohorts that prevent a full paired run cannot produce a ranked edition.

The reference benchmark and budget edition use the same small diagnostic fixture set with different pairings. The native wall-shift study uses separate source rows. The score does not depend on an LLM judge. A lossless comparison requires identical inputs and a documented runtime budget. [Paired scoring and input probes](evaluation.md) · [Kaggle Benchmarks](https://www.kaggle.com/docs/benchmarks)

## Publish the judge-facing catalog

Use `python -m ops.publish` with the pinned sample assets available. The exporter validates the archived Arena's paths against the verifier, ranks only complete paired runs, requires research reports to reconcile, and emits the allowlisted `web/data/lab.json`. Publish the `web` directory and `vercel.json`. The public files exclude model weights, private identities, SDK and CLI credentials, and held-out grid contents. Vercel's function runtime and the persistent inference stack serve different workloads. [Vercel limits](https://vercel.com/docs/limits)

A deploy with `npx vercel@68.0.0 deploy --prod` uses the root's `.vercelignore`. The first deployment was also isolated in a directory containing only the public assets and deployment configuration. Keep live lab access behind the signed participant gate and retain management credentials in the operator service. [Vercel CLI deployment](https://vercel.com/docs/cli/deploy)
