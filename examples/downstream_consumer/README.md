# Battery inspection consumer

This standalone adapter implements the public registry contract with its own input schema, verifier and two inspection policies. The hosted test archives the consumer source into a separate Git repository, clones it to a sibling directory, generates the revision registry, and mounts the clone read-only. The core relay stays untouched during integration.

From the Maze Relay root, point `DOWNSTREAM_CHECKOUT` to an absolute, independently cloned path containing `adapter.py`, `tasks.json`, and the generated `models.json`. Run `python package_registry.py` in that clone and record its commit as `source-commit.txt`. This example uses simulated inspection records for exercising model routing.

```sh
export COMPOSE_PROJECT_NAME=battery-native FLAGS_PORT=8920 RELAY_PORT=8927
docker compose -f docker-compose.yml -f examples/downstream_consumer/compose.yml up -d --build --wait
docker compose -f docker-compose.yml -f examples/downstream_consumer/compose.yml run --rm -T operator examples.downstream_consumer.rehearse
```

The test requires a calibrated native A/A before A/B opens. It checks actual native assignments and verified challenger responses, independent control fallbacks, and same-boot operation. The seeded fixture models exercise the integration and stop the scored studies at control. A separate smoke study exercises the downstream verifier with a legitimate acceptance, a manual-review fallback, fencing before exposure, and recovery after restoring the segment override.

[Native assignment receipts](../../evidence/downstream-battery-native.json) · [Readbacks for the four policy requests](../../evidence/downstream-battery-policy.json)
