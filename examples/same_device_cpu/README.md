# Same-device Maze comparison

Use a **new disposable Compose project** with the base relay and CPU weights. Omit the evaluation profile so background paired jobs do not interfere with serving. The fixture writes two separate native studies. Its target gain is five percentage points. It always closes at control after a valid diagnostic. A/A must calibrate before A/B starts.

From the repository root, start a dedicated project and run the three stages independently.

```sh
FLAGS_PORT=8950 RELAY_PORT=8957 docker compose -p relay-cpu-lab up -d --build --wait
docker compose -p relay-cpu-lab run --rm operator examples.same_device_cpu.study prepare --output /state/cpu-proof --isolated-cpu-lab
docker compose -p relay-cpu-lab run --rm operator examples.same_device_cpu.study cpu-proof-aa --output /state/cpu-proof --isolated-cpu-lab
docker compose -p relay-cpu-lab run --rm operator examples.same_device_cpu.study cpu-proof-ab --output /state/cpu-proof --isolated-cpu-lab
```

Preserve the protocol before sending traffic. The 80 requests per phase are divided evenly between clean and eight-wall-opened inputs and two initial path-length strata. Both revisions run on the CPU in the same process configuration. A/A uses HRM in both arms. A/B compares HRM and LoopedWSP. Timing includes worker access and any model cold start. It measures a bounded serial synthetic workload. It does not estimate concurrent production performance.
