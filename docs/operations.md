# Operator runbook

Maze Relay separates the server SDK key from management access. The relay accepts participant sessions and an authenticated simulator request. The Compose operator service holds management CLI credentials and shares the receipt state volume. Keep the management volume and local environment files private.

## Verify the lab

```sh
docker compose ps
docker compose logs setup
docker compose run --rm operator ops.agent catalog
docker compose run --rm operator ops.agent inspect --phase aa
docker compose run --rm operator ops.agent diagnose --phase ab
```

A fresh lab has a connected PostgreSQL warehouse, keyed variants and five draft experiments at zero. The diagnosis reads the experiment and warehouse, then evaluates four synthetic profiles on the runtime. It returns the effective route, matched guard reason if one applies, same-boot readback, and the next operator action. The completed local release diagnosis used two CLI reads and four SDK probes in about one second, with zero writes. [Measured diagnosis](../evidence/operator-diagnosis.json)

## Setup reference

| Setting | Default | Effect |
|---|---|---|
| `FLAGS_PORT` | 8000 | Loopback Flagsmith dashboard and API. |
| `RELAY_PORT` | 8787 | Loopback inference console and API. |
| `LOCAL_EVENT`, `EVENT_INVITE` | Local registration | Set `LOCAL_EVENT=0` and generate an invite for a closed pilot. |
| `SCORED_TRAFFIC` | `scheduled` | Only authenticated study simulation can enroll. `participants` also allows first eligible served requests. Keep scripted evidence cohorts separate. |
| `SOLVE_DEADLINE` | 20 seconds | Serving queue, policy lookup, inference, and verification budget. A request may select a tighter SLA. |
| `MAX_INFLIGHT` | 8 | Per-process cap with explicit 429 and Retry-After. |
| `ADAPTER_REGISTRY` | shipped registry | Maps the remote key to an importable adapter and checkpoint digest. |
| `HRM_DEVICE`, `HRM_PYTHON` | CPU, current interpreter | Optional GPU runtime on a configured host. The container starter uses CPU. |
| `HARNESS_STATE`, `CONTROL_STATE` | local state volumes | Receipts and SDK configuration, then private operator credentials. |

## Release and incident decisions

| Observation | Operator action | Verification |
|---|---|---|
| Fresh lab, calm system | Preview `start --phase aa`. After approval, start A/A, send the sealed study schedule, refresh native results and close at control. | Reconcile the ledger and native occurrences before A/B can start. |
| A/B recommendation is promote | Preview `promote`. Show the target, native result digest, guardrails and approval digest. Apply the approved value. | Native completion and fresh serving receipt for the same participant, maze and process. |
| Shifted cohort produces failures | Preview `quarantine`. Scope rescue to the shifted segment. | Shifted users use fallback and a clean sentinel still reaches its assigned model. |
| Emergency across cohorts | Preview `kill`. Apply after operator review. | Fresh requests bypass model dispatch. |
| Cohort recovers | Preview `release` or `resume`. | Eligible traffic reaches the intended model. |
| Completed candidate needs to be pulled | Preview `rollback`. It binds the observed environment default and zeroes the candidate weight while restoring the original control value. | Check the native environment default, then probe the standard and strict runtime routes. Historical experiment evidence remains available. |

Use `python -m ops.rollout ACTION` to preview. Copy the displayed digest only after operator approval and pass it to `--approve`. A stale approval is refused. A partial native start at 0% is safe to resume with a new reviewed digest. If an API call fails after a write, read the platform before retrying.

For serving availability, `GET /api/health` provides the process boot, configured deadline, model digests and any event ingestion error. Run `ops.agent telemetry` for pending item count, oldest pending age, in-flight requests and study-serving fallback reasons by cohort on this boot. Compare `boot` in receipts during a rollout. The event outbox delivers at least once. Verified occurrences use identity-level reconciliation to handle duplicate transport submissions. Keep the sample provenance in the evaluation report and avoid mixing post-launch probes into an active study.

## Recover common failures

- **No results**. Ensure the experiment was opened, local warehouse is connected and task processor is healthy. Publish the full scheduled cohort before refreshing. Refresh has a five-minute native cooldown.
- **No enrollment**. Verify the keyed variation, environment SDK target and audience. Requests below 1,500 ms belong to the strict lane. Arena and evaluation intents are excluded.
- **Model unavailable**. Check artifact digests and worker imports, then inspect the response reason. The default service goes to a verified fallback when it cannot make or complete a safe model dispatch.
- **Replay conflicts**. Use the same identity, request ID and unchanged input for a retry. A different input needs a fresh ID. Continue a sealed paired evaluation on the same boot.
- **External deployment**. Configure authenticated ingress, durable shared state and worker supervision before scaling beyond the local reference host. [Architecture and original protocol](plans/2026-11-29-ml-rollout-plan.md)

For the sealed research workload, fixed cohort flags and paired edition publishing, use the [research lab guide](research-lab.md).
