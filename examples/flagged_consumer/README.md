# Bring a Flagsmith-routed consumer

This starter mounts a parcel-dispatch verifier and two model revisions into the existing relay. Its registry files and code live in this directory. The overlay starts the generic relay without downloading the Maze weights. The native CLI creates a disposable cohort and flag, then changes the evaluated quarantine policy while the dispatch worker stays online.

Run on a fresh Compose project.

```sh
FLAGS_PORT=8960 RELAY_PORT=8967 docker compose -p dispatch-proof -f docker-compose.yml -f examples/flagged_consumer/compose.yml --profile evaluation up -d --build --wait
docker compose -p dispatch-proof -f docker-compose.yml -f examples/flagged_consumer/compose.yml run --rm -T operator examples.flagged_consumer.rehearse
```

The command asserts a successful dispatch, an independently detected bad dispatch routed to manual review, a rejected request with no exposure during scoped quarantine, and a successful dispatch after restoration in the same relay boot. It checks the code digest against both registered revisions. The small smoke study demonstrates integration behavior. It does not estimate model lift.

The [GitHub Actions workflow](../../.github/workflows/external-consumer.yml) repeats the recipe on a fresh hosted runner and attaches a versioned runtime receipt.
