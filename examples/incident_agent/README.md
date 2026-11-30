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

## Telemetry-triggered installed-skill session

Use a disposable Flagsmith stack with the dispatch-only registry from [the consumer example](../flagged_consumer/README.md). Run `python -m examples.incident_agent.live_lab` inside its operator container. The relay independently verifies twelve requests. The incident endpoint only returns bounded aggregate verifier outcomes for two registered studies on the current boot, and requires operator authentication.

On an authenticated host with access to that relay, run `python -m examples.incident_agent.live_session --codex /path/to/codex --relay RELAY --output run/live`. The installed skill reads actual outcome counts and checks native CLI JSON against the equivalent `--jq` projection. It proposes containment only when one cohort crosses the threshold and the second has verified every observed request.

After human review, run `python -m ops.approved_incident authorize run/live/proposal/summary.json DIGEST run/live/approved.json`. Repeat the session command with `--resume`. The host resumes the same thread, compares the review against current verifier telemetry and applies the exact digest once. Capture serving with `live_lab --canary 7`. Use a fresh case for each dashboard trial or restoration. If the live state or eligible cohort changes, obtain a new proposal before applying.

If the host's tool policy refuses the mutation, the operator can use the signed grant through `python -m ops.live_incident --study AFFECTED --study CONTROL --relay RELAY --approval-file run/live/approved.json --trace run/live/operator.jsonl --operator-apply DIGEST`. This uses the same one-use claim and live checks. Its receipt identifies an operator CLI write. To stage a new disposable cohort pair, supply the same `--trial` to `live_lab` and `live_session`. Trial traffic is sealed with spare waves. Use an unused `--wave` if the review outlasts the 15-minute telemetry window and verify that the exact proposal still matches before applying.

The runner can supply raw or projected native responses with `--detail full` or `--detail compact`. Compare provider events only across trials with equivalent outcomes and approval coverage. A proposal-only run measures inspection and planning.

Use `--audit` for a live read-only enrollment check through an agent tool. Use `--audit-packet` to verify the same native facts locally and pass them with the installed skill in one startup packet. The three observed turns returned the same enrollment and SDK facts. Whole-turn input measured 50,965 for the full tool response, 83,930 for the compact tool response, and 38,149 for the direct packet. [Provider events](../../evidence/live-telemetry-incident.json)
