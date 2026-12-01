# Same-device Maze comparison

Use a **new disposable Compose project** with the CPU overlay and pinned weights. Leave the evaluation profile off to reserve the relay for serial serving. The fixture writes two separate native studies. Its target gain is five percentage points. It always closes at control after a valid diagnostic. A/A must calibrate before A/B starts.

From the repository root, start a dedicated project and run the three stages independently.

```sh
export FLAGS_PORT=8950 RELAY_PORT=8957
compose_cpu() { docker compose -p relay-cpu-lab -f docker-compose.yml -f examples/same_device_cpu/compose.yml "$@"; }
compose_cpu up -d --build --wait
compose_cpu run --rm operator examples.same_device_cpu.study prepare --output /state/cpu-proof --isolated-cpu-lab
compose_cpu cp relay:/state/cpu-proof/protocol.json ./cpu-protocol.json
compose_cpu run --rm operator examples.same_device_cpu.study cpu-proof-aa --output /state/cpu-proof --isolated-cpu-lab
compose_cpu run --rm operator examples.same_device_cpu.study cpu-proof-ab --output /state/cpu-proof --isolated-cpu-lab
compose_cpu cp relay:/state/cpu-proof/. ./cpu-receipts
```

Preserve the protocol before sending traffic. The 80 requests per phase are divided evenly between clean and eight-wall-opened inputs and two initial path-length strata. Both revisions run on the CPU with one inference thread. A/A uses HRM in both arms. A/B compares HRM and LoopedWSP. Timing includes worker access and any model cold start. The reported timings apply to this serial synthetic workload. A phase interrupted by a client timeout can resume with the same command on the same stack. The relay returns existing terminal receipts and refuses to rerun an exposure that still needs reconciliation.

On the recorded Ryzen 7 8845HS run, both arms assigned HRM and reached 40/40 native exposures. All 80 requests hit the 10-second inference deadline and reached the manual-review fallback. Flagsmith reconciled the verifier and fallback counts with zero excluded identities. With zero verified solves, it returned no Bayesian interval. The A/B command refused the start before drafting an experiment. This establishes the calibration boundary and the outcome for this HRM CPU configuration. [Sealed protocol](../../evidence/same-device-cpu-protocol.json) · [All A/A receipts](../../evidence/same-device-cpu-aa.json) · [Native readback](../../evidence/same-device-cpu-readback.json)

## Held-out protocol

Use `retained.compose.yml` in a dedicated project and run `prepare-retained`, `cpu-retained-aa`, and `cpu-retained-ab`. The `Held-out CPU Maze calibration` GitHub workflow runs the same commands and captures the protocol before traffic. It uses the 30×30 Maze-Hard test split, excludes the 800 original release rows and six pilot rows, and splits 160 unique inputs into two disjoint 80-case cohorts. Both arms in each cohort see randomized assignment over equal quotas for clean and two-opening inputs, stratified by original solution length.

The prospectively fixed verifier budget is 45 seconds. Both checkpoints run on the same CPU machine. HRM uses four torch threads and LoopedWSP uses one BLAS thread. Treat the comparison as a result for those runtime policies under serial load. A/B remains contingent on calibrated A/A, and the lab always closes at control.

The 80-case run passed reconciliation and recorded 42/47 and 27/33 verified solves on the same HRM checkpoint. Neither arm met the native sample floor, so the scorecard withheld inference and the A/B command refused enrollment. [Protocol](../../evidence/same-device-cpu-retained-protocol.json) · [A/A receipts](../../evidence/same-device-cpu-retained-aa.json) · [Hosted artifact](https://github.com/LE-TAPU-KOKO/maze-relay/actions/runs/46438939856/artifacts/15388929116)

The hosted workflow now defaults to `prepare-floor`, `cpu-floor-aa` and `cpu-floor-ab`. This separate protocol uses 144 requests per phase to plan for the native floor of 50 identities and five primary conversions in each arm. Calibration draws from the dataset's train partition, excluding the original A/A rows. A/B uses the test partition, excluding the original A/B and pilot rows. Prior outcomes play no role in selection. Some A/B inputs can recur from the earlier CPU run, so the protocol records that relationship explicitly. [Flagsmith statistics glossary](https://docs.flagsmith.com/experimentation/statistics#collecting-data)

The final hosted run used an Intel Xeon 6975P-C with four visible vCPUs. Both phases closed at control in the disposable lab.

| Phase | Control verified | Candidate verified | Native 95% relative-lift interval |
|---|---:|---:|---:|
| A/A · HRM vs HRM | 62/65 | 76/79 | −6.17% to +7.88% |
| A/B · HRM vs LoopedWSP | 67/84 | 60/60 | +11.79% to +38.96% |

In A/B, verifier success increased by 20.24 percentage points. HRM produced 17 manual-review fallbacks and LoopedWSP produced zero. Inference p95 was 6.80 s and 0.86 s, respectively. Both phases reconciled the exact 144 receipts to Flagsmith with zero pending events. The native result snapshots capture the reconciled analysis used for the close decision. Each receipt also contains the completion readback. [Protocol](../../evidence/same-device-cpu-floor-protocol.json) · [A/A receipt](../../evidence/same-device-cpu-floor-aa.json) · [A/B receipt](../../evidence/same-device-cpu-floor-ab.json) · [Hosted artifact](https://github.com/LE-TAPU-KOKO/maze-relay/actions/runs/46445551129/artifacts/15393742042)

For a concurrent serving check, dispatch the [CPU SLA workflow](../../.github/workflows/cpu-serving-sla.yml). It preregisters three waves of eight clients across strict and standard SLA lanes and clean and shifted inputs. The HTTP receipt records late responses and verified fallback separately. Its disposable release lanes remain unstarted. [Protocol](../../evidence/cpu-concurrent-sla-protocol.json) · [Observed trial](../../evidence/cpu-concurrent-sla.json)

Dispatch with `candidate_policy=true` to exercise the candidate as the default while keeping the native HRM strict override. The script checks the policy for clean and shifted requests before traffic and restores the original environment flag afterward. [Candidate-policy trial](../../evidence/cpu-concurrent-candidate-sla.json)
