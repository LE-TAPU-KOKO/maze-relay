---
name: flagsmith-model-rollout
description: Use the Flagsmith v2 CLI to calibrate, evaluate, contain and release a live model change with identity-level evidence and operator approval.
---

Work from the Maze Relay checkout. On Docker, prefix each module command below with `docker compose run --rm operator`; on a configured host use `python -m`. Keep management credentials in the operator environment. The serving process only requires its SDK configuration.

## Read before writing

1. Read `evidence/protocol.json`, the two relevant entries in `adapters.json`, and `ops.agent inspect --phase aa` or `--phase ab`. Use the observed local project, environment fingerprint, flag, experiment status and warehouse connection. If the user selected a different environment, obtain its target before proposing a write.
2. On an unused local stack, verify the connected warehouse, keyed variations, zero ordinary variant weights and zero draft enrollment. Bootstrap with `docker compose up -d --build`. The keyed option must resolve to an approved adapter. Project only required fields. Avoid reading environment dumps, full experiment time series and credentials into context.
3. On a short diagnosis, start with `ops.agent inspect`. Ask for a single receipt if a reason, model or deadline is unclear. Read full native evidence only when counts, exclusions or intervals disagree.

## Execute one experiment

1. Fix population, horizon, split, metric, deadline, guardrails and seed before starting. Review `ops.rollout start --phase aa`. Show target, proposed change and digest. Apply only the reviewed change with `--approve DIGEST`. A stale digest requires another review. Keep the local mutation receipt.
2. Run `ops.traffic aa` then `ops.report aa --refresh`. Read `ops.report aa` after native processing. Check both arms and schedule, drained outbox, exclusions, split and interval. Require a passing A/A before opening A/B. Review the calibration completion at control. Reuse the same IDs on a retry.
3. Repeat for `ab`. Send actual inputs through the service. Only the assigned serving model can produce a conversion. Shadow and arena competitors have no trial claim. Finish the sealed horizon before interpreting the result.
4. Inspect probability, credible interval, absolute gain, p95 and rescue rate. Recommend hold when the evidence or safety gate fails. For a qualified candidate, show `ops.rollout promote`, ask for an operator decision and apply the approved digest. A successful API response needs a fresh SDK dispatch readback from the same participant and process boot.

## Respond to a cohort incident

If the receipt names shifted traffic, compare one affected participant with a clean sentinel. Use `ops.rollout quarantine` to plan the shifted-segment override. Use `ops.rollout kill` for a global emergency. After approval and application, verify the affected requests and the clean sentinel. Use `release` or `resume` to propose the reversal. In a separate unused local draft environment, `ops.rehearse --unused-local-lab` exercises the complete sequence, including a rejected stale approval and restored default.

## Record the cost

For the native scorecard read, install tiktoken in a local analysis environment and run `python -m ops.agent footprint --output evidence/cli-token-footprint.json`. This compares the original native CLI result and its projected equivalent against the same required facts. Report serialized tool-response tokens separately from end-to-end model usage. To capture the latter from a Codex CLI execution, save that agent's JSONL stream privately and run `python -m ops.usage PRIVATE_JSONL`. Record the model and task with the returned usage. Keep raw prompts and unfiltered tool results out of published evidence.

