# Host an invite-only relay

Run the relay, native Flagsmith, task processor, warehouse, and PostgreSQL evaluation queue on a persistent Docker host. The optional gateway serves the workspace and participant API on the same HTTPS origin. Vercel can also serve the replay catalog independently.

Point a hostname at the Docker host. Allow inbound TCP 80 and 443. Set `RELAY_PUBLIC_HOST` to that hostname without a scheme. Set `EVENT_INVITE` through the host's secret manager. Then run this command from the repository root.

```sh
docker compose -f docker-compose.yml -f deploy/gateway.compose.yml --profile evaluation up -d --build --wait
```

Visit `https://YOUR_HOST/workspace/`. The gateway keeps native administration and simulated-traffic endpoints on the private network. The relay uses secure participant cookies and exact-origin browser writes. Enable `evaluation_studio` in a participant segment when you want private browser submissions. The default policy offers the bundled CPU models.

Back up the Flagsmith and evaluation databases and the relay, operator, and TLS volumes using your host's encrypted backup system. Pair the persistent evaluation store and the assets that identify each sealed revision when testing a restore. Keep management credentials on the Docker host and use a private tunnel or SSH for the native dashboard.

The public instance needs a provisioned host and DNS. The [workspace URL](https://maze-relay.vercel.app/workspace/) continues to offer read-only evidence and the model replays.
