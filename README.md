# Maze Relay

Maze Relay is a model evaluation and release lab built on Flagsmith. ML engineers can compare revisions on the same cases, inspect individual failures, and release a better model to the cohorts it can serve safely. Task verifiers check model outputs against the edition's contract. Flagsmith selects the serving revision, sets eligibility and fallback policies, and computes the native experiment scorecard.

[Open the public Vercel workspace](https://maze-relay.vercel.app/workspace/) · [Self-hosting guide](docs/universal-workspace.md) · [Operator runbook](docs/operations.md) · [Kaggle Notebook bridge](integrations/kaggle/README.md) · [Agent Skill](skills/flagsmith-model-rollout/SKILL.md)

[Supplemental release evidence and independent rubric review](docs/plans/2026-11-30-release-proof.md)

[Rubric optimization evidence](docs/plans/2026-11-30-rubric-optimization.md) · [Live incident agent](examples/incident_agent/README.md) · [External Flagsmith consumer](examples/flagged_consumer/README.md) · [Hosted consumer proof](evidence/dispatch-hosted-rehearsal.json) · [Same-device CPU lab](examples/same_device_cpu/README.md)

The [battery inspection consumer](examples/downstream_consumer/README.md) runs from a separate Git clone in hosted CI. A/A calibrated and native Flagsmith assigned the challenger 62 live requests. All 62 verified, and the threshold-only control verified 38 of 82. A second run verified ordinary acceptance, fallback to manual review, fencing before exposure, and restoration on the same relay boot. [Hosted native receipts](evidence/downstream-battery-native.json) · [Downstream policy receipts](evidence/downstream-battery-policy.json)

[![Explore showing the tilted 3D Maze-Hard board, lime verified route, and coral dead end](docs/media/explore-3d.webp)](https://maze-relay.vercel.app/workspace/)

The workspace evaluates multiple tasks with one sealed case and model contract. Compare Maze-Hard checkpoints, replay Banking77 intent predictions, or inspect legal Hanoi moves. The Flagsmith Control Room connects each native experiment to the warehouse, its Bayesian scorecard, and its safety evidence. The original Maze release includes an interactive archive of all 800 recorded inputs, paths, and outcomes.

On **Explore**, scroll the transparent Three.js terrain to trace a dead end and reveal the recorded LoopedWSP route. The lime route links to the exact benchmark case. Reduced motion and browsers without WebGL display a transparent render of the same tilted board. In the [FPRM compute comparison](https://maze-relay.vercel.app/workspace/#view=benchmark&edition=maze-fixed-compute), the 64- and 256-iteration caps both verified 45 and matched 44 canonical answers on the same 50 held-out mazes. The longer cap increased median iterations from 64 to 114 in that sample.

The [complete Maze-Hard edition](https://maze-relay.vercel.app/workspace/#view=benchmark&edition=maze-full-holdout) contains **2,000 case receipts**. On the 1,000-case split, LoopedWSP verified and matched the canonical answer on all 1,000 mazes. HRM returned 815 verified shortest paths, including 743 canonical matches. Both models used a 30-second per-request budget.

The [EBR comparison](https://maze-relay.vercel.app/workspace/#view=benchmark&edition=maze-ebr-breadth) measured **49/50 verified** with one start and **48/50** when the model selected its lowest-energy result from five starts. Both matched 47 canonical answers. The [Routing Lab](https://maze-relay.vercel.app/workspace/#view=control) shows native route, fallback, and match policy across standard, strict-latency, and shifted-input profiles. On a self-hosted relay it compares live SDK readbacks and keeps changes visible within the same boot.

In the [isolated Arena drill](web/data/eval/arena-hot-swap.json), disabling the native `arena_rules` flag closed matches on the current relay. Restoring it reopened the same process. A weighted request used verified fallback, and the reopened Arena returned a two-model match. The Control Room replays these three policy readbacks.

[Watch the 2:50 universal workspace film](https://maze-relay.vercel.app/media/maze-relay-universal-launch.mp4) · [Captions](evidence/universal-launch.vtt)

**On 800 held-out mazes, LoopedWSP solved 394 of 394 requests within 20 seconds. Sapient HRM solved 331 of 406.** The observed gain was 18.47 percentage points. The trade-off was higher p95 request latency, 1.92 seconds versus 0.99 seconds. With operator approval, Experiment 2 completed at `weight_written` (`LoopedWSP`), rolling it out to 100% of standard traffic without a server restart. Post-promotion, a Flagsmith segment override (`sla_ms < 1500`) routes strict-latency traffic back to Sapient HRM (`750 ms`, verified) while standard requests use LoopedWSP (`1.34–1.36 s`, verified). [Native results](evidence/ab-native-results.json) · [Reconciled report](evidence/ab-summary.json) · [Promotion receipt](evidence/promotion.json) · [SLA routing proof](evidence/sla-routing.json) · [Protocol](evidence/protocol.json)

[![Watch Maze Relay’s 2:38 launch film](evidence/launch-cover.jpg)](evidence/maze-relay-demo.mp4)

The film reconstructs the request paths, Bayesian scorecard and routing changes from the original evidence. [Launch film](evidence/maze-relay-demo.mp4) · [Captions](evidence/walkthrough.vtt) · [Editable film source](film/README.md) · [Native Bayesian scorecard](evidence/media/bayesian-analysis.png) · [800 request receipts](evidence/ab-receipts.csv)

## Open the evidence

| Evidence | What was measured |
|---|---|
| [Native Maze release](https://maze-relay.vercel.app/workspace/#view=control) | 800 eligible requests, +18.47 percentage points verified within budget. The native Bayesian estimate was 22.66% relative lift with a 95% interval of 16.97–28.34%. [Native scorecard screenshot](evidence/media/bayesian-analysis.png) |
| [Runtime flags and fallback](web/data/eval/arena-hot-swap.json) | Closing and reopening Arena in self-hosted Flagsmith changed runtime admission on the same boot. The weighted request used verified fallback. [Live readback screenshot](docs/media/runtime-policy-closed.webp) |
| [Full Maze-Hard benchmarks](https://maze-relay.vercel.app/workspace/#view=benchmark&edition=maze-full-holdout) | 2,000 paired receipts. LoopedWSP 1,000/1,000 and HRM 815/1,000 independently verified. [Benchmark screenshot](docs/media/benchmarks-full-holdout.webp) |
| [Kaggle Notebook Arena](https://maze-relay.vercel.app/workspace/#view=arena&edition=kaggle-maze-baselines) | Both private Kaggle Notebook runs returned 48 predictions across 24 shared cases. The local evaluator verified every result with the real Flagsmith gate. [Arena screenshot](docs/media/kaggle-faceoff.webp) · [Cloud run receipt](evidence/kaggle-cloud-verification.json) |
| [Agent evidence budget](skills/flagsmith-model-rollout/SKILL.md) | 431 raw response tokens reduced to 144 projected tokens while preserving the same decision facts. [Reproduction](skills/flagsmith-model-rollout/scripts/check_demo.py) |
| [Banking77 native A/B](https://maze-relay.vercel.app/workspace/#view=control&study=intent-ab) | 200 A/A and 200 A/B requests reconciled with the native warehouse. The team kept word Naive Bayes because the challenger showed −2.96 percentage points and its relative lift interval crossed zero. [Protocol and decision](evidence/banking77-native-release.json) |
| [Private Task Studio](docs/universal-workspace.md#queue-a-private-edition-in-task-studio) | A fresh Compose relay accepted a browser submission, completed two PostgreSQL-backed jobs, and denied a second participant access to the edition. [Proof](evidence/studio-self-hosted-proof.json) · [Screenshot](docs/media/studio-verified.webp) |
| [Written weight efficiency](https://maze-relay.vercel.app/workspace/#view=benchmark&edition=maze-weight-efficiency) | All five compact LoopedWSP revisions and the original checkpoint verified all six pilot boards. [Measured CPU results](evidence/maze-weight-efficiency.json) |
| [CLRS-Text LCS recurrence](https://maze-relay.vercel.app/workspace/#view=arena&edition=clrs-text-lcs) | The 12-loop checkpoint matched 12/12 final matrices. A three-loop cap on the same artifact matched 2/12. [Case receipts](web/data/eval/clrs-text-lcs.json) |
| [15-minute traffic study](https://maze-relay.vercel.app/workspace/#view=control&study=paper-traffic) | All 24 scheduled simulated arrivals reconciled. LoopedWSP verified 13/13 and HRM 9/11. Flagsmith returned no posterior for this sample and the trial closed at control. [Schedule](evidence/paced-traffic-snapshot.json) · [Native report](evidence/paper-traffic-summary.json) |

<details>
<summary>More workspace screenshots</summary>

![Flagsmith Control Room showing recorded routing probes and the same-process Arena drill](docs/media/flagsmith-control.webp)

![Maze Relay showing the assigned model and its shadow solving the same maze](evidence/console.png)

![The tilted maze and verified path rendered in reduced-motion mode](docs/media/explore-reduced-motion.webp)

[![Research register showing the calibrated same-CPU Maze-Hard comparison](docs/media/same-cpu-research.png)](https://maze-relay.vercel.app/workspace/#view=research)

[![Sudoku Arena replay with two independently evaluated candidate grids](docs/media/sudoku-arena.png)](https://maze-relay.vercel.app/workspace/#view=arena&edition=sudoku-extreme)

</details>

## Choose your workflow

| I want to | Where to start |
|---|---|
| Review this Toggle Wars entry | Play the 2:38 film, then use the evidence map below. |
| Explore the judge-facing demo | Open the public lab, scrub the recorded 1v1 match, or compare all four native scorecards. |
| Run new inference | Follow **Start the lab**. Join the participant segment, then dispatch a serving request or start an Arena match. |
| Reproduce a model comparison | Use **Reproduce a release** for native A/A and A/B. |
| Evaluate two models on the same inputs | Run the paired suite and open **Benchmarks** to inspect the sealed edition. |
| Run my own models in a Kaggle Notebook | Use the **Kaggle Notebook bridge** to export a sealed packet, run your adapters, and verify the complete result matrix. |
| Operate and contain an incident | Use the read-only diagnosis and the approval-bound controls in the operator runbook. |
| Add an adapter, task or CI check | Start with the adapter contract and the CI template. |
| Give a coding agent the workflow | Install the packaged skill and run its reproducible context check. |

[Operator runbook](docs/operations.md) · [Paired evaluation](docs/evaluation.md) · [Adapter contract](examples/custom-adapter/README.md) · [CI starter](examples/ci/checks.yml) · [Agent Skill](skills/flagsmith-model-rollout/SKILL.md)

## Kaggle Notebook integration

Choose head-to-head for two revisions or benchmark for a wider roster. The evaluator reads `kaggle_eval_rules` from Flagsmith before issuing or accepting a packet. The flag controls the modes and case and model limits, starts disabled, and can be changed without rebuilding the notebook. The notebook runs with input-only data and reports predictions. Maze Relay rebuilds the sealed packet, checks that every case and model has one result, and scores those predictions locally. The portable report can be opened in Arena and Benchmarks. Notebook timings and adapter identity are reported by the notebook. The bridge produces zero serving exposures.

[Setup, sample notebook and Kaggle CLI commands](integrations/kaggle/README.md) · [Kaggle evaluation skill](skills/maze-relay-kaggle/SKILL.md)

## On-demand agent harness

The catalog exposes **120 capabilities**. It ships 11 local skills, integrations and hooks alongside 109 optional upstream skills pinned to exact source commits. Each lookup returns at most ten capability IDs. Opening a descriptor is a read-only action. The harness activates zero external skills or plugins by default.

```sh
python -m ops.capabilities check
python -m ops.capabilities find kaggle --stage evaluate --limit 4
python -m ops.capabilities show agent-design/grill-me
python -m ops.job route notebook
python -m ops.capabilities guard-output --bytes 4096 < projected-evidence.json
```

The rollout skill covers design, staging, native A/A, A/B, reconciliation, containment, promotion and cleanup. Its hooks verify review freshness before a CLI write, read back status after a change, and save a bounded handoff. The evidence budget hook rejects oversized tool outputs before an agent loads them. [Workflow and hook contract](skills/flagsmith-model-rollout/references/extensions.md)

The portable skill runner completed draft, activation, rollback, and archive in a fresh Flagsmith project using a separate consumer repository. It blocked stale review digests and refused archive while the consumer code still referenced the flag. [Portable guide](skills/flagsmith-model-rollout/references/portable.md) · [Measured lifecycle](evidence/portable-lifecycle-proof.json)

A two-condition Codex CLI check gave the same agent the skill text and either the full published Banking77 evidence or a compact projection. Both returned the same ten decision facts and held the baseline. The compact turn used **21,518 input tokens versus 22,307** in this single matched pair. This count includes the shared host context. [Agent receipt](evidence/agent-release-review.json) · [Prompt generator](skills/flagsmith-model-rollout/scripts/review_packet.py)

## What the system does

A model can dominate an offline benchmark and still be a poor fit for tight latency, malformed inputs, or a shifted traffic segment. Maze Relay lets a release team test the whole serving decision while keeping the model's prediction checkable. The control plane uses Flagsmith for eligibility, assignment, native exposure, scorecards, promotion, and fallback policy.

```mermaid
flowchart LR
  User[Participant or simulator] --> API[FastAPI ingress]
  API --> SDK[Flagsmith SDK]
  SDK --> FS[Self-hosted Flagsmith]
  API --> Workers[Isolated model workers]
  Workers --> Check[Independent path verifier]
  API --> Rescue[Safe fallback]
  Check --> Ledger[Receipt ledger and outbox]
  Rescue --> Ledger
  Ledger --> FS
  FS --> Warehouse[PostgreSQL experimentation warehouse]
  Agent[Operator CLI v2 and Agent Skill] --> FS
  FS --> Bridge[Kaggle admission policy]
  Bridge --> Notebook[Kaggle Notebook on sealed public inputs]
  Notebook --> Check
  Agent --> API
  Ledger --> Monitor[Run Monitor SSE]
  SDK --> Arena[Allowed Arena roster and match budget]
  Arena --> Pair[Isolated paired workers]
  Pair --> Benchmark[Sealed editions]
  Warehouse --> Public[Verified public catalog on Vercel]
  Benchmark --> Public
```

Eligibility and safety are evaluated at request time. The same service can host an assigned worker and a shadow model. Arena execution gives both models one input and a common deadline in a separate worker pool. Runtime receipts retain the native assignment, actual serving result, verification verdict, duration and process boot.

## Start the lab

Requires Docker with Compose, Linux/amd64 support and network access on the first run to fetch the pinned platform, CLI and model assets. CPU inference works without a provider key. Give Docker several GB of memory and disk. The first build and model download can take a few minutes.

```sh
docker compose up -d --build
docker compose ps
```

Open the [local research lab](http://localhost:8787). In **Run monitor**, join the local session, select a fixture and latency budget, then dispatch inference. Select a request to inspect its Flagsmith identity, traits, assignment and serving outcome. In **1v1 arena**, choose two adapters and a deterministic board seed, start the match, then scrub the verified results.

A fresh lab seeds five native experiment drafts at **0%**. The original studies use the standard audience (`sla_ms >= 1500`). The three research studies also require their registered study trait. `solver_route` has the strict-latency override pointing to HRM. Use the [research lab guide](docs/research-lab.md) to reproduce the new studies.

The [Flagsmith dashboard](http://localhost:8000) runs on the same machine. The setup container creates a private local operator account, participant, experiment and safety segments, keyed variations, occurrence metrics and a connected PostgreSQL warehouse. To sign into your own dashboard, retrieve your local credentials privately with `docker compose run --rm --no-deps --entrypoint cat operator /operator/login.json`. The relay container has no access to that volume. For nondefault ports, set `FLAGS_PORT` and `RELAY_PORT` before starting. To stop the stack and keep the data, run `docker compose stop`.

## Reproduce a release

The default study enrolls only operator-authenticated simulation requests. Interactive participants can still inspect live model assignments. For an independent study using real participant requests, set `SCORED_TRAFFIC=participants` in a separate environment and use a corresponding analysis cohort.

The commands below run the Flagsmith v2 CLI inside the operator container. The environment uses separate calibration and comparison flags. A study is resumable with the same seed, request IDs and sealed schedule.

```sh
docker compose run --rm operator ops.agent inspect --phase aa
docker compose run --rm operator ops.rollout start --phase aa
# After reviewing the proposed change, supply its current digest.
docker compose run --rm operator ops.rollout start --phase aa --approve REVIEWED_DIGEST
docker compose run --rm operator ops.traffic aa
docker compose run --rm operator ops.report aa --refresh
docker compose run --rm operator ops.report aa
```

Wait for the native task processor between refresh and report. With a passing A/A, review and apply `ops.rollout control --phase aa`. Then use the same start, traffic, refresh and report sequence with `ab`. A/B defaults to 800 unique test mazes. Flagsmith can rate-limit a native refresh for five minutes. Repeat the read after the processor finishes. Faster smoke runs can use a separate draft environment and a smaller declared horizon. The published release figures use the full schedule.

Read `ops.agent inspect` and the final native result. Use `ops.rollout promote` to propose completing at the candidate or `ops.rollout control` to propose retaining the baseline. Review and approve the digest from the desired command. The CLI reads the native state again and rejects a stale approval. The runtime fetches remote decisions at request time, so the next eligible request can change models on the same server boot.

## Measured comparison

| Phase and assignment | Timely verified / exposed | Rescue | Request p95 |
|---|---:|---:|---:|
| A/A · WSP control | 101 / 101 | 0 | 2.09 s |
| A/A · WSP replica | 99 / 99 | 0 | 2.09 s |
| A/B · trained HRM | 331 / 406 | 75 | 0.99 s |
| A/B · weight-written WSP | 394 / 394 | 0 | 1.92 s |

The 75 HRM rescues came from path verification. The verifier found 34 broken or branched paths and 41 nonoptimal or disconnected paths. None of these 75 was a request timeout. [Per-request evidence](evidence/ab-receipts.csv)

The native Bayesian relative lift was **22.66%**, with a **95% interval of 16.97% to 28.34%** and a probability above 99.99% of beating control. Exposure and conversion counts matched the independent receipt ledger. Both studies had zero excluded identities and zero events waiting for delivery at reconciliation. Native SRM was null, so the separately reported exact 50/50 split check was used (A/B p = 0.697). [Native exposures](evidence/ab-native-exposures.json) · [A/A calibration](evidence/aa-summary.json)

These are serial, simulated requests on unique 30 × 30 Maze-Hard inputs. The control ran on an RTX 4050 using the original HRM weights, and the candidate ran on one CPU BLAS thread using the original LoopedWSP maze weights. The estimate applies to those deployed policies. It does not establish performance on arbitrary reasoning tasks, real customer traffic, identical hardware or concurrent service load. The Docker quick start uses CPU for both models and may produce different timing and results.

A separate 144-case same-CPU A/B passed native A/A calibration and reconciled every receipt. LoopedWSP verified **60/60** cases against HRM’s **67/84**, a **20.24 percentage-point** gain on this held-out serial workload. The native 95% credible interval was **+11.79% to +38.96% relative lift**. [CPU protocol and readbacks](examples/same_device_cpu/README.md) · [Hosted artifact](https://github.com/LE-TAPU-KOKO/maze-relay/actions/runs/46445551129/artifacts/15393742042)

The final native results and exposure snapshots for the original Maze Release were independently exported after completion. Both native snapshots report `is_final: true` at the experiment end time and reconcile with the archived A/A and A/B CSVs. [Final snapshot and reconciliation](evidence/maze-release-final-native.json)

A separate CPU serving check ran three waves of eight concurrent clients. All 24 paths independently verified with zero experiment enrollments. The 1.25-second lane met **12/12** deadlines through fallback. The 20-second lane met **11/12** deadlines and fell back on **11/12** requests. [Preregistered workload](evidence/cpu-concurrent-sla-protocol.json) · [HTTP and verifier receipts](evidence/cpu-concurrent-sla.json)

The candidate-policy run repeated the same workload on a fresh hosted runner. Flagsmith assigned LoopedWSP to the standard lane and HRM to the strict lane. All **24/24** requests met their deadlines. Standard requests verified without fallback, and strict requests used verified fallback. The disposable flag returned to its original value after the run. [Policy and restoration receipts](evidence/cpu-concurrent-candidate-sla.json)

### Promotion & strict-latency routing (post-experiment)

After the fixed 800-maze trial cleared all release gates, the operator approved digest `ec70ac758a91cf79` to complete Experiment 2 at `weight_written` (`LoopedWSP`), rolling it out to 100% of standard traffic. Replaying the same participant and puzzle on the same running server (`boot 91b1ab737ca0`) shifted assignment from `hrm` (`813 ms`, `verified`) to `wsp` (`4219 ms`, `verified`) with zero restart. [Promotion receipt](evidence/promotion.json) · [Before](evidence/before-promotion.json) · [After](evidence/after-promotion.json) · [Completed dashboard](evidence/media/completed-dashboard.png)

Separately from the sealed Bayesian study, a post-experiment Flagsmith segment rule (`sla_ms LESS_THAN 1500` on `solver_route`) acts as an SLA-aware policy router on the promoted stack (`boot 45ce2334a7de`):

| Request SLA trait | Native Flagsmith decision | Served model | Request latency | Outcome |
|---:|---|---|---:|---|
| 20,000 ms (Standard) | `wsp` (`weight_written`) | `wsp` | 1,359 ms | `verified` |
| 1,500 ms (Boundary) | `wsp` (`weight_written`) | — | — | SDK threshold readback |
| 1,499 ms (Boundary) | `hrm` (`control`) | — | — | SDK threshold readback |
| 1,250 ms (Strict) | `hrm` (`control`) | `hrm` | 750 ms | `verified` |

Those live requests demonstrate policy routing after promotion. In this probe, budgets below 1,500 ms selected GPU HRM and budgets at or above the boundary selected LoopedWSP. [SLA probe](evidence/sla-routing.json) · [Segment override UI](evidence/media/sla-feature-dashboard.png) · [Live SLA capture](evidence/media/sla-routing.png)

## Research reproducibility

Browse **24** head-to-head replays and **1,288** recorded serving inputs, with observed verdicts, timing, and independently verified paths. The public Research view links source claims to the evidence actually collected. Local native experiment 5 registers a separate 24-request cohort, with one explicitly simulated request per seeded 15-minute window. See the [research lab guide](docs/research-lab.md) for workloads, pinned artifacts, and the complete Flagsmith operator workflow.

## New experiments after submission

| Native study | Control | Candidate | What the result changes |
| --- | --- | --- | --- |
| Iteration budget | Full LoopedWSP, 69/69 | 128-loop cap, 36/75 | Lower p95 (1,797 → 954 ms) came with 0/39 verified on long paths. Retained the full inference budget. |
| Wall shift | HRM, 37/64 | LoopedWSP, 80/80 | LoopedWSP gained 42.19 percentage points on 144 unused rows with seeded wall openings. The result informs robustness without writing the serving flag. |

Both studies completed in native Flagsmith at control with fully reconciled outcomes. [Iteration scorecard](evidence/iteration-budget-native-results.json) · [Wall-shift scorecard](evidence/wall-shift-native-results.json) · [Completion readbacks](evidence/research-decisions.json) · [Run the new studies](docs/research-lab.md)

## Paired robustness and replay

```sh
docker compose run --rm operator ops.evaluate --count 6 --seed 74019 --budget-ms 20000
```

The suite reserves unused test rows, generates seeded wall shifts, warms both workers, and sends each pair through the deployed route. It also checks weighted terrain, a 40 × 40 maze, malformed input, an unreachable goal, and the 16 KB ingress cap. Open **Benchmarks** to review the ranked edition and paired breakdown. Open **1v1 arena** for path replay. Model digests, budget, case hashes, boot ID, and winner reasons travel with the report.

| Recorded family | HRM verified | LoopedWSP verified | Notes |
|---|---:|---:|---|
| Unused clean rows | 6 / 6 | 6 / 6 | HRM was faster in all six pairs. |
| Seeded wall shift | 4 / 6 | 6 / 6 | LoopedWSP was the only verified model twice. |

All five boundary checks passed. The 12 paired matches had zero native experiment enrollments. This small diagnostic suite supports replay and failure inspection. The 800-request native experiment remains the release evidence. [Run report](evidence/paired-evaluation.json) · [Reproduction and scoring](docs/evaluation.md)

## How decisions and events work

| At runtime | Responsibility |
|---|---|
| Eligibility | The server signs participant sessions and supplies the membership trait. Flagsmith's participant segment gates inference, race results and the event stream. Localhost registration is open by default. Set `LOCAL_EVENT=0` and `EVENT_INVITE` for an invitation-only pilot. |
| Assignment | `calibration_route` compares WSP with itself; `solver_route` compares HRM control with the keyed `weight_written` option. A request can claim one exposure per experiment and identity. Native exposure evaluation occurs at dispatch. |
| Primary metric | An occurrence of `maze_verified_in_budget` requires the assigned model to return a valid shortest path within the original request deadline. A fallback keeps the user moving and records `solver_rescue_used`. Arena calls and shadow competitors do not emit experimental events. |
| Safety | The global `solver_emergency_stop` takes precedence, then the `solver_safe_mode` segment override. A lookup outage routes existing signed participants to the independent solver. Oversized, malformed or unreachable inputs are rejected before exposure. Valid square grids outside 30 × 30 and weighted terrain use a verified fallback. |
| Operator evidence | Flagsmith's built-in database warehouse and native Bayesian engine compute the scorecard. SQLite commits each terminal receipt and its eligible events in one transaction and maintains a replayable SSE cursor. A transport timeout can yield repeated event submissions; the occurrence analysis counts distinct identities. Reports compare native counts with receipts before allowing promotion. |

Workers receive only the question. Queue waiting counts toward the serving deadline. The independent verifier accepts any connected, unbranched shortest path. Each serving model has a persistent subprocess; arena and shadow use separate workers. Native request latency includes queueing, verification and fallback selection. A conversion is based on server completion and observable connection state. It does not measure browser acknowledgement or user satisfaction.

**Safe rehearsal.** In a fresh lab, run `docker compose run --rm operator ops.rehearse --unused-local-lab`. It verifies a shifted participant's override, a healthy sentinel, malformed and weighted inputs, a global stop and restoration on one process boot (`boot b18b5059dce8`, all verified without restart). It first checks that both experiments are unused drafts. It also changes the default model (`hrm` → `wsp` → `hrm`), replaying the same maze on the same boot. A separate 16-request burst (`8` served + `8` rate-limited `429` in `5.2 s`) exercises backpressure, retry and privacy. [Safety drill](evidence/safety-drill.json) · [Burst results](evidence/load-check.json)

## Integrate a model or a new task

For a new maze solver, implement `infer(input, deadline)`, add its Python entry point and artifact digest to an adapter registry, configure `ADAPTER_REGISTRY`, then create a keyed variation whose value matches the registry entry. The worker protocol is newline-delimited JSON, with model imports and weights isolated from request handling. [Adapter example](examples/custom-adapter/README.md) · [Registry](adapters.json)

For a different task, embed the same asynchronous `harness.release.serve` function with your validator, proof, verifier, rescue policy and chosen Flagsmith feature. Configure occurrence names on `Ledger` and in the corresponding native metrics. The spelling example and regression test exercise a second task with the same routing code and subprocess interface. [Release function](harness/release.py) · [Adapter](examples/custom-adapter/reverse_spelling.py) · [Tests](tests/test_release.py)

The HTTP surface is documented in [local OpenAPI](http://localhost:8787/api/docs). `POST /api/join` creates a session. `POST /api/solve` accepts `grid`, `request_id` (UUID) and `mode` (`serve`, `shadow` or `arena`). The same ID and input returns the receipt. Conflicting reuse returns 409. `GET /api/stream` streams updates and accepts `Last-Event-ID`; `GET /api/runs/{id}` retrieves an authorized receipt. Synthetic serving receipts from the primary release are visible to participants. Participant runs stay scoped to their owner, and paired or research requests stay outside the serving feed. The participant-gated `GET /api/evaluation` returns the latest paired report. `GET /api/operator/routing` and `GET /api/operator/telemetry` require the simulator bearer token.

## Operate with a coding agent

Copy the entire `skills/flagsmith-model-rollout` directory into your coding agent's project skill directory. It includes a short entrypoint, workflows, commands, measurement rules and an executable demo check. Give the agent a task such as “Explain which adapter a standard request and a strict request would receive in the local environment. Show the evidence and stop before writes.” Start in a configured operator environment so the agent can run the CLI without exposing its credentials. [Skill entrypoint](skills/flagsmith-model-rollout/SKILL.md) · [Workflow selection](skills/flagsmith-model-rollout/references/workflows.md)

## Run the regression checks

In a local Python 3.12 environment with the harness dependencies installed, run `python -m unittest discover -s tests -v`. The suite covers operator authentication, exposure isolation, paired scoring, alternate paths, weighted routes, second-task adapters, deadlines, replay and crash recovery. To exercise the actual HTTP service, run `docker compose run --rm operator ops.loadcheck --unused-local-lab` against a fresh draft stack. [Recorded load check](evidence/load-check.json)

## Rollout diagnostics and recovery

`ops.agent diagnose` reads the native experiment and warehouse, then evaluates standard, strict, exact-boundary, and shifted profiles in the serving process. The recorded run used two CLI reads and four SDK probes in 1.04 seconds with zero writes. `ops.agent telemetry` summarizes recent same-boot serving receipts, fallback reasons by traffic cohort, and pending event delivery. The operator can inspect both without loading private participants or full result time series.

`ops.rollout rollback` restores the reviewed control value and clears the candidate weight after approval. The isolated rehearsal refused a stale digest, restored standard traffic to HRM on the same boot, and preserved the completed experiment record. [Diagnosis](evidence/operator-diagnosis.json) · [Rollback rehearsal](evidence/rollback-rehearsal.json)

For verifier-driven incidents, the operator endpoint aggregates recent terminal outcomes from the current relay boot. The installed-skill session observed 1/7 verified requests in the affected cohort and 7/7 in the control. It prepared a zero-write quarantine proposal and paused for the exact human-reviewed digest. The live CLI projection preserved decision fields while reducing each native response from 1,429 to 87 bytes. [Live proposal and token receipts](evidence/live-telemetry-incident.json) · [Reproduce the drill](examples/incident_agent/README.md)

### Replay the Track 04 measurement

```sh
python -m pip install tiktoken==0.12.0
python skills/flagsmith-model-rollout/scripts/check_demo.py
```

The archived scorecard reproduces **431 → 144 tool-response tokens**, a **66.6% reduction** under `o200k_base`. The live command `docker compose run --rm operator ops.agent footprint` uses two CLI reads and compares their normalized facts. Arm exposure counts, conversions and native inference survive the projection. In two matched pairs of read-only host runs, the discovered skill shrank the evidence response from 3,767 to 301 bytes and recovered identical facts. Median whole-turn input increased from 81,219 to 89,927 tokens. [CLI measurement](evidence/cli-token-footprint.json) · [Hosted trial receipts](evidence/hosted-skill-replay-comparison.json) · [Skill workflows](skills/flagsmith-model-rollout/references/workflows.md)

The compact read-only startup packet used **32,971 median whole-turn input tokens** across three fresh runs with exact decision-fact parity. The host verified the recorded transcript locally, loaded the shorter installed skill and sent both in one packet. The receipt records successful and unsuccessful tool-based alternatives. Live changes still use the digest-gated CLI workflow. [Bootstrap comparison](evidence/skill-bootstrap-optimization.json)

## Event evidence and credits

| Track | Where to look in the film | Evidence to inspect |
|---|---|---|
| 01 · Test Something Real | 0:34 draft and keyed split, 0:42 A/A, 0:49 A/B, 1:12 native Analysis | [Protocol](evidence/protocol.json), [800 receipts](evidence/ab-receipts.csv), [native scorecard](evidence/ab-native-results.json). |
| 02 · AI Agents and Feature Flags | 1:20 approval and serving readback, 1:33 segment override, 1:52 operator workflow | [Diagnosis](evidence/operator-diagnosis.json), [promotion](evidence/promotion.json), [rollback](evidence/rollback-rehearsal.json). |
| 03 · Build on Open Source Flagsmith | 0:28 1v1, 2:20 Compose and adapter contract | [Compose](docker-compose.yml), [paired eval](docs/evaluation.md), [other-task adapter](examples/custom-adapter/README.md). |
| 04 · Flagsmith Agent Skills | 1:52 complete CLI job, 2:09 measured projection | [Skill package](skills/flagsmith-model-rollout), [measurement protocol](skills/flagsmith-model-rollout/references/measurement.md), [431-to-144 check](skills/flagsmith-model-rollout/scripts/check_demo.py). |

The event scores core Flagsmith use, impact, creativity, and clarity of the demo. Each track has its own evidence above. [Toggle Wars scorecard](https://www.wemakedevs.org/hackathons/flagsmith#judging)

The [research brief](docs/plans/2026-11-29-event-and-research.md) covers every event page, four tracks, judging, related projects and source limitations. The [design](docs/plans/2026-11-29-ml-rollout-plan.md) records the original hypothesis and trade-offs. The [artifact lock](docs/plans/reference-artifacts.lock.json) lists upstream revisions, sizes and SHA-256 hashes.

The LoopedWSP weights and reference algorithm come from Abdelrahman Elsayed and Ahmed Heakl. The baseline checkpoint and Maze-Hard dataset come from Sapient. This project supplies the serving integration, optimized CPU execution, verifier, experiments, safety controls, operator tooling and console. Model weights and datasets are fetched from their original sources under their respective terms. Fonts include their licenses under `web/fonts`. Original harness code is [MIT licensed](LICENSE). [LoopedWSP research](https://mbzuai-oryx.github.io/LoopedWSP/) · [HRM](https://github.com/sapientinc/HRM) · [Maze-Hard](https://huggingface.co/datasets/sapientinc/maze-30x30-hard-1k) · [Flagsmith](https://github.com/Flagsmith/flagsmith)

This starter runs one ASGI process and one bounded queue per model on a local host. SQLite receipt ownership and workers assume a single application replica. A multi-host deployment needs shared transactional claims, worker scheduling, authenticated ingress and load testing at its target concurrency.
