---
name: flagsmith-model-rollout
description: Operate a Flagsmith v2 CLI model release from 0% through A/A and A/B, run sealed research workloads and paired benchmark editions, investigate same-identity routing, contain failures, and verify a human-approved promotion or rollback. Use this skill for model launch, experiment review, policy incident, or rollout audit tasks.
---

Read the evidence that answers the operator's question. Use the authenticated Flagsmith CLI v2 and the service's exposure-free policy endpoint. Use the recognized environment fingerprint in every proposed write. Keep credentials, grids, and raw API responses out of the agent context.

1. **Identify the job.** Use the [workflow table](references/workflows.md) for a new experiment, incident, review, or rollback. Start with `ops.agent catalog` if the study is ambiguous, then use `ops.agent inspect --phase PHASE` or `ops.agent diagnose --phase PHASE` and retain their compact JSON. Read the [command contract](references/commands.md) only for the selected job.
2. **Check the evidence.** Confirm target, warehouse, enrollment horizon, keyed variants, native counts and independent ledger. Review [measurement rules](references/measurement.md) for the A/A gate, promotion thresholds, paired test boundaries and evidence that can support a decision.
3. **Review exact changes.** Use `ops.rollout <action>` to display the flag, current state, target and digest. Ask the operator to approve the displayed change. Pass that exact digest with `--approve` only after approval. A failed precondition requires a fresh plan and review.
4. **Verify the result.** Read the native outcome and probe the serving decision for a clean sentinel, strict budget and any affected segment. For promotion, verify the same participant and input on the same process boot. Report evidence, remaining risk, and the next decision.
5. **Measure context cost.** Run the [read-only demonstration verifier](scripts/check_demo.py) to reproduce the recorded 431 and 144 token counts. Record tool-response tokens and model turn usage as separate measures.

A diagnosis or audit request grants read access. Treat it as read-only. For any target with a scope you cannot establish, stop before proposing a write.

## Choose the evidence surface

- Use `aa` for identity and metric calibration and `ab` for the production serving comparison.
- Use `iteration-budget` or `wall-shift` for a registered research experiment. Check schedule reconciliation, the predeclared population and the native result before reviewing completion at control. A research flag does not write the serving flag.
- Use a paired edition for same-input diagnosis. Run `ops.evaluate --models CONTROL CANDIDATE` as an operator. The run assigns zero experimental exposures. Read the per-family counts, timings and paired discordance before drawing conclusions.
- Use the [research workflow](references/research.md) for the selective commands and publication contract.
