---
name: flagsmith-model-rollout
description: Run a Flagsmith CLI v2 model rollout, experiment review, incident response or cleanup.
---

# Flagsmith model rollout

Use CLI v2 for writes and the SDK for serving readback. Confirm the environment and cohort. Inspect with a narrow JSON projection. Open only the reference for the requested job.

- [Launch, assess, or roll back a Maze Relay release](references/lifecycle.md)
- [Run a native study for another task](references/universal.md)
- [Contain or restore an affected cohort](references/safety.md)
- [Draft, activate, roll back, and archive from any repo](references/portable.md)
- [Other workflows and optional tools](references/workflows.md)

Seal workload, model revisions and metric before enrollment. Draft at 0% with keyed variants. Require reconciled A/A before A/B. Separate paired runs and fallbacks from assigned-arm success.

Show each proposed action, scope, before/after and review digest. Pause for human approval of that digest. Recheck with the write gate, apply once, then verify native and affected/control SDK outcomes. Reinspect after an uncertain write. Archive only after dependency checks. Keep raw receipts on disk and return only decision fields.
