# Commands and trust boundaries

Commands below run from the checkout. On Docker use `docker compose run --rm operator <module> ...` in place of `python -m <module> ...`.

```sh
python -m ops.agent inspect --phase aa
python -m ops.agent diagnose --phase ab
python -m ops.rollout start --phase aa
python -m ops.rollout start --phase aa --approve REVIEWED_DIGEST
python -m ops.traffic aa
python -m ops.report aa --refresh
python -m ops.report aa
```

The operator owns the approval. Use `control --phase aa` to close a calibrated A/A at control. Inspect its native result, then repeat start, traffic, and report for A/B. The default seeded datasets, horizons, and time budget are described in the project protocol. Refreshes can be rate-limited by the native task processor.

For production operations use the same review and apply procedure with `promote`, `quarantine`, `release`, `kill`, `resume`, or `rollback`. The reviewed payload binds the target, preconditions, native version and proposed values. An operator must review again when the state changes. If an API times out after a write, inspect the current state before retrying.

The local HTTP diagnostic endpoint accepts the simulator bearer token. It uses synthetic policy profiles and reads decisions without emitting exposure. The service container receives only the SDK key and simulator state. Management CLI credentials stay with the operator container.

`ops.evaluate` runs paired inference plus intake checks and publishes replayable arena receipts. A separate simulation intent keeps these cases outside the occurrence experiment.
