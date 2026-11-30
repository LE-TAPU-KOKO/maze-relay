# Workflow selection

| Operator's goal | Read first | Next action | Verify |
|---|---|---|---|
| Launch a fresh experiment | Inspect both phases and confirm their audience and warehouse | Seal count, seed, deadline, adapters and occurrence event. Review and start A/A. Collect traffic. Require the A/A gate and completion at control before reviewing A/B. | Draft 0% before approval, stable keys, exact exposure and conversion counts, zero pending events. |
| Review a completed horizon | Inspect A/B and read a compact native scorecard | Explain ship or hold. Review a promotion plan only when the measured outcome passes the published thresholds. | Native state, reconciled count, exclusions, credible interval, latency, rescue rate. |
| Investigate an incident | Diagnose four native policy profiles and read bounded fallback telemetry | Compare clean and shifted readbacks. Review quarantine for a scoped fallback or kill for the global stop. | Affected requests enter fallback while an eligible sentinel follows the expected policy. |
| Restore service | Diagnose the active guardrail and its reason | Review release, resume, or rollback as appropriate. Apply the reviewed digest only. | Expect the native dashboard state and fresh serving route to agree. |
| Verify a post-release report | Inspect, diagnose, and use the recorded scorecard | Compare standard, 1.25 s strict and the 1.5 s boundary. | Standard uses the promoted key and strict stays on HRM when no higher priority guard is active. |

Rollback restores the environment's reviewed control setting. The completed historical experiment retains its original Bayesian evidence. A global stop takes precedence over the strict-latency segment and bypasses model dispatch.

Return a compact operator receipt with environment fingerprint, action or hold, precondition outcome, observed state, few relevant numbers and pending approval. Include elapsed tool time if observed.

| On-demand reference | Use for |
|---|---|
| [Commands](commands.md) · [Measurement](measurement.md) | Resolve a CLI command or reconcile a scorecard |
| [Research](research.md) · [Kaggle](kaggle.md) | Paired, paced, or externally executed workloads |
| [Extensions](extensions.md) | Before-write hooks and optional capabilities |

Use `ops.job route` when selecting a phase and `ops.job handoff` to preserve the last verified state. The [archived footprint check](../scripts/check_demo.py) measures tool-response tokens.
