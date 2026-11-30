# Failure containment

| Symptom | First read | Action to review |
| --- | --- | --- |
| A subset fails verification | `ops.agent diagnose` and fallback causes | Quarantine the affected segment |
| A global spike or unknown assignment | Native route and relay telemetry | Emergency stop |
| Traffic replay is sending unwanted work | `ops.paced status` | Pause synthetic arrivals |
| Measurements lag or disagree | Native exposure, receipt count, sample ratio and outbox | Wait or investigate the metric contract |
| Candidate passed quality and missed strict latency | Same-session standard and strict probes | Preserve strict override or hold promotion |
| Release regressions after completion | Native state and last known good variant | Approved rollback with a same-process readback |

The relay validates the payload before exposure, verifies model output independently, and can serve an explicitly labeled rescue. Authentication checks precede local overrides. A paused worker stops claiming new synthetic slots. Expired slots are marked missed and do not backfill another time window. A control decision uses context from the target environment, never a previous chat's approval digest.

Audit each native write with the prior status, reviewed digest, readback and owner. A before-write hook itself only reads. It cannot approve or execute arbitrary shell commands. Keep the same check in the mutation command, even if the agent host cannot register hooks.
