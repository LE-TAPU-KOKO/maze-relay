# A task-generic native study

Use this workflow for a task other than the original Maze serving release. Open the [lifecycle](lifecycle.md) and [safety](safety.md) references as needed.

## Prepare and calibrate

1. Fix the verifier, ordered model revisions, deadline and cohort. Reserve disjoint inputs for A/A and A/B. Choose the horizon before results arrive.
2. Seal both editions with `ops.suite seal`. Draft each native study with `ops.native_eval draft STUDY --seal SEAL`. Bind the comparison to its calibration with `--calibration CALIBRATION_STUDY`.
3. Check that the native readback shows a 0% draft with keyed variants and the intended audience. The A/A arms point to the same model.
4. Preview start with `ops.native_eval start STUDY`. Pass the reviewed digest and environment fingerprint as JSON on stdin to `ops.job before-write start --study STUDY`. This performs a fresh read and returns the scoped decision with zero writes.
5. Use the approved native change only after confirming the scope. Verify the resulting status and audience before dispatch.

The opt-in self-hosted browser console supports the same review. Reviewers can inspect a plan. Operators type the reviewed digest to invoke the same CLI workflow. Keep the management credentials and console authentication volume out of the participant relay. The [workspace guide](../../../docs/universal-workspace.md) covers the origin and session setup.

## Run, close and recover

- Dispatch `ops.native_eval traffic STUDY --base http://relay:8787` after admission is active. These are explicitly simulated requests. Track the original sealed IDs and resolve an unknown exposure acknowledgement before retrying.
- Refresh native evidence with `ops.native_eval report STUDY --refresh`. Allow the task processor to finish, then read the compact report. Compare the sealed identities, per-arm exposure, outcome counts, ratio, pending events and Bayesian interval.
- Preview `ops.native_eval close STUDY`. Reconcile both arms before closing. Calibration additionally requires a credible interval spanning zero and the sample-ratio checks. Review the close digest, then reread native status before starting the disjoint A/B.
- For a drift alarm, preview `quarantine STUDY` to fence the relevant segment before exposure. Preview `restore STUDY` after diagnosing and confirming recovery. Apply both under the same reviewed-digest workflow.
- The task-generic pilot closes at control. The [complete Maze release workflow](../../../docs/operations.md) covers promotion and rollback.

`eval_verified_in_budget` counts only an assigned model verified within the sealed budget. `eval_safe_fallback` counts safe fallback separately. Retain the seal, platform fingerprint, native experiment ID, decision digest and evidence timestamp when handing off. Start with the compact projection. Read a raw payload only to reconcile an identified mismatch. Use `ops.job extensions find-skills` to discover an optional capability when needed.
