# From task to archived release

## Establish the decision

Copy the release question into one sentence with the user, baseline and candidate. Record a unit of randomization, source of traffic, verifier, primary metric, guardrails, stop conditions and final review authority. The environment should be explicit. Use `ops.agent catalog` to discover a Maze Relay phase. Use `ops.job route design` to load the next single reference. If the decision cannot be specified, load an optional scope skill and resolve the contradictory requirements before touching flags.

## Ship to an inactive route

Pin artifacts and adapter runtime options. Keep eligibility, assignment and verification on the server. Give every native variation a key. Keep the rollout at 0%. Exercise shape and size validation, private-input hygiene, capacity handling, and failure fallback. Test using a staged or disposable environment. Never take a schema-changing shortcut in the production reference environment.

## Calibrate

Run the same runtime in both A/A arms. Check identity stability, native counts, session eligibility, SDK flag evaluation, ledger outbox lag, sample imbalance and the interval around zero. A/A is a check of measurement and guard routing. Document explicit operator sign-off to close calibration. Keep short smoke runs distinct from a calibrated horizon.

## Evaluate and open

A paired run compares two outcomes for each sealed input. Keep its receipts out of experiment scoring. An A/B run consumes one exposure per stable eligible identity. Decide the fixed horizon before seeing results. View `ops.rollout start --phase PHASE` and confirm the flag, native status, variants, enrollment and workload audit. Feed the exact approved digest into the before-write hook. The separate write still requires `--approve` and fresh readback.

## Supervise

Use `ops.agent inspect` for native state and `ops.agent telemetry` to investigate pending events or fallback. Use `ops.agent diagnose` for same-boot, exposure-free SDK probes. A paced synthetic cohort reports its origin and schedule explicitly. Wait until the planned horizon before comparing the native scorecard for a decision unless a predeclared operational stop condition fires.

## Make and verify the decision

A scorecard, verified request ledger and a guardrail snapshot are required for release. Review the possibility of a higher latency percentile or a failed subgroup. Decide hold, promote or rollback. Verify standard and strict segments, change readback and the visible runtime decision. Use the official `flagsmith api --jq` for a precise disputed field. Archive the calculated statistics and scope of the claim.

## Retire temporary control state

Close the native experiment, record what chose the current allocation, and end synthetic traffic for that phase. Wait for the outbox or escalate an ingestion failure. Save the rollout readback, reference evidence and fallback reason. Confirm dependency removal before proposing deletion of any flag or audience. Treat destructive deletion as its own approval. Keep incident switches and safety gates that still protect serving.

## Budget and handoff

Use compact projected facts for routine reads. Fetch raw results only when troubleshooting a disagreement or building the evidence archive. Never paste secrets, payload bodies or auth context. Maintain a handoff with the phase, environment fingerprint, decisions, unresolved blockers and the next read-only action. `ops.job handoff` creates a machine-readable resume receipt in the runtime directory.
