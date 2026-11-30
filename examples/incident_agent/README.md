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

The last two commands are the direct operator comparison. Inspect the tool receipts and the native proposal before approving. The human-owned operator invokes `ops.native_eval quarantine audit-edge --approve DIGEST`. The write command independently rebuilds the plan and checks the digest. Use `examples/incident_agent/lab_probe.py --slot INDEX` on the lab's operator container to check the affected and comparison studies. Use a fresh fixture index at each stage because the service replays completed request IDs. Review and restore the scoped override through the same CLI.

The [matched proof](../../evidence/incident-agent-rehearsal.json) preserves the slower agent wall time alongside the direct CLI workflow. It measures command execution and includes zero human navigation time.

## Run the human approval and dashboard timing trial

Keep both disposable studies open at the start of each arm. Use the same operator, endpoint and brief in both arms. Have the operator sign in to the Flagsmith dashboard before starting either clock. Use a fresh canary slot for each write and restore the original segment override between arms, outside the measured interval.

1. Start the proposal command above with `--use-skill`. Capture a before state with `python -m examples.incident_agent.lab_probe` before starting the agent.
2. After the operator reviews the affected segment, copy the exact digest into `python -m ops.approved_incident authorize run/incident/summary.json DIGEST run/approved.json`.
3. Run `run_codex.py` with the same two `--study` values and `--approval-file run/approved.json --output run/executed`. The agent tool claims the approval one time and reads back native and SDK state. Capture fresh requests with `lab_probe --slot 0`.
4. Restore the disposable policy. From a separate terminal run `python -m examples.incident_agent.timing watch-ui --slot 1 --output run/manual.json`. The printed brief starts the clock. In the official Flagsmith dashboard, open **Development → eval_safe_route → Segment Overrides** and enable only **Eval cohort audit-edge**. The observer stops on verified serving readback.
5. Use `python -m examples.incident_agent.timing compare --manual run/manual.json --proposed run/incident/summary.json --applied run/executed/approved-receipt.json --before run/before.json --protected run/protected.json`. Record whether the reviewer is the same operator and which arm ran first. This trial includes waiting for approval and actual canaries. Human training, prior navigation and familiarization can affect timings.

The single-use approval record and terminal verification serve different purposes. If the write outcome is uncertain, inspect Flagsmith and both cohorts before deciding on a new action.
