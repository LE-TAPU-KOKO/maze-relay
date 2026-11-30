# Live Flagsmith incident workbench

A coding agent discovers two read-only tools. The tools use Flagsmith CLI v2 for native study state and the server SDK for passive cohort evaluation. Its proposal is scoped to the registered study, native ID, environment fingerprint and current policy. It asks for clarification when the target is ambiguous. No tool can apply a change.

Point `HARNESS_STATE` and `CONTROL_STATE` to a test operator's configuration and provision two disposable registered studies using the [task-generic workflow](../../skills/flagsmith-model-rollout/references/universal.md). Use the separate local lab for rehearsals. The installed Codex executable and an enabled model are required for a real host run.

```sh
python examples/incident_agent/run_codex.py --codex /path/to/codex --model MODEL \
  --study audit-edge --study audit-control \
  --brief "Contain the verification incident in audit-edge and leave audit-control open. Use the Relay tools to inspect and propose for review." \
  --output run/incident
python -m ops.incident_agent inspect --study audit-edge --study audit-control
python -m ops.native_eval quarantine audit-edge
```

The last two commands are the direct operator comparison. Inspect the tool receipts and the native proposal before approving. The human-owned operator invokes `ops.native_eval quarantine audit-edge --approve DIGEST`. The write command independently rebuilds the plan and checks the digest. After applying, use `examples/incident_agent/lab_probe.py --serve` on the lab's operator container to check the affected and comparison studies. If testing repeated attempts, submit a fresh fixture on each path because the service replays completed request IDs. Review and restore the scoped override through the same CLI.

The [matched proof](../../evidence/incident-agent-rehearsal.json) preserves the slower agent wall time alongside the direct CLI workflow. It measures command execution and includes zero human navigation time.
