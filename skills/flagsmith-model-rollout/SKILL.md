---
name: flagsmith-model-rollout
description: Complete a Flagsmith CLI v2 job from intent, implementation and draft through calibration, evidence collection, containment, release, rollback, and cleanup. Use for model rollouts, native experiment reviews, staged changes, runtime incidents, and handoff.
---

# Flagsmith model rollout

Use the CLI for management and the server SDK for runtime decisions. Work in the identified environment. A request to investigate permits read-only evidence collection. The explicitly approved write is the unit of authorization.

## Start with the user's decision

1. Identify what would change and who would experience it. State the model, runtime, fallback, or policy as a testable hypothesis.
2. If a phase is unclear, run `python -m ops.agent catalog`. Open the job's smallest reference through `python -m ops.job route INTENT --phase PHASE`.
3. Read `ops.agent inspect` for native experiment state and warehouse readiness. Use `ops.agent diagnose` only if effective routing or a segment is in question. Match the environment fingerprint before suggesting a write.
4. Report the smallest evidence needed to choose the next step. Keep full request responses and identity records outside the model context.

| User intent | Load |
| --- | --- |
| Implement and ship a new experiment | [Lifecycle](references/lifecycle.md) |
| Inspect or resolve a CLI command | [Command contract](references/commands.md) |
| Compare evidence and decide | [Measurement](references/measurement.md) |
| Run paired, research or paced evaluation | [Research workflow](references/research.md) |
| Verify an external Kaggle Notebook | [Kaggle workflow](references/kaggle.md) |
| Run a native study on another task | [Task-generic native study](references/universal.md) |
| Contain an active issue | [Containment](references/safety.md) |
| Add a needed plugin, skill or hook | [Extensions and hook contract](references/extensions.md) |
| Hand over a running job | [Workflow table](references/workflows.md) |
| Run without Maze Relay installed | [Portable CLI workflow](references/portable.md) |

## Build for controlled activation

- Separate eligibility, assignment and safe fallback. Define how flags behave during network failure.
- Pin the model resource, runtime options, workload seed and verifier before collecting observations.
- Create the native flag and experiment at zero exposure with a stable key on every variation. Confirm the operator and serving credentials are separate.
- Test the route, shaped-input limits, admission capacity, segment precedence, kill behavior, retry idempotency, and outbox on a staged environment.
- For bench evaluation, compare both adapters on every case. For A/B onward, measure exactly the assigned model on each eligible identity. Keep paired and fallback evidence separate from successful primary occurrences.

## Calibrate and start

1. Inspect the phase, target and connected native warehouse.
2. Finish A/A with the same deployable model in both arms and check stable assignment, count agreement, no material imbalance, native inference and the outbox.
3. Preview the proposed native change through `ops.rollout start --phase PHASE`. Include the scope and numerical exposure rule in the review. A pending approval blocks the write and permits further reads.
4. Use the [before-write hook](references/extensions.md) with the approved digest and environment fingerprint. The hook returns a decision and performs zero writes.
5. Pass the same digest to the mutation command. Read back status and rollout after the write. If an API fails after a mutation attempt, inspect the platform before doing anything again.

## Operate under realistic traffic

- A real participant uses the participant gate. A simulator uses its operator authorization and clearly identified simulated cohort. Keep origin labels on scorecards and demo material.
- In a paced workload, measure observed dispatch versus scheduled time. Give every window an idempotent request ID. Expired slots stay expired.
- Inspect receipt coverage, native exposure, rejects, rescues and outbox lag. Avoid peeking into the candidate's score when the hypothesis requires a fixed horizon.
- During incidents, diagnose routing on standard, strict, boundary and affected segment profiles. Prefer the narrowest existing control that contains the issue. If provisioning or the warehouse fails, inspect the scoped resource before changing rollout.

## Decide, verify and clean up

1. Match the native scorecard to the independent ledger and sample plan. Report counts, interval, tail latency and rescue behavior. Discuss uncertainty when conditions are sparse.
2. Decide hold, promote or rollback. Preserve the strict-latency policy where required. Bind every write to its approved digest.
3. Verify same-process routing and fallback, report meaningful coverage, and archive decision receipts. Stop or finish scheduled traffic for the phase.
4. Remove temporary material only after dependency and scope review. An invitation flag or kill switch may still protect active traffic. A destructive removal requires its own authorization.
5. Save state through `ops.job handoff`. Leave a short Markdown record with platform fingerprint, phase, last verified action and next read-only step when handing over the repository.

## Budget the agent's work

- Start with one tool read and one relevant reference. Load another reference only if the previous one leaves an unanswered decision.
- Prefer Flagsmith CLI `--json --jq` projections, `ops.job verify` and the focused `inspect` or `telemetry` result. Retrieve raw responses only to reconcile a mismatch or build an archive.
- Check significance with the study protocol and confirmed counts. A scheduled time, a benchmark measurement and a model rollout are three different pieces of evidence.
- Use the optional capability registry only if the current tools lack the necessary function. Keep extra skills, browser connectors and MCPs inactive by default.
- Reproduce the measured **431 → 144** response tokens with [the read-only verifier](scripts/check_demo.py). This measures evidence payload tokens, separately from tool schema and model turn usage.

Source of truth order is native experiment lifecycle, independent completed receipts, and the public snapshot. A stale public dashboard does not grant promotion or show whether a write applied. Stop before proposing a write if the active target cannot be established.
