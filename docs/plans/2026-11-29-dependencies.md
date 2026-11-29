# Dependency setup and operator handoff

Environment prepared November 29, 2026 in `X:\Downloads\maze`. The [design](2026-11-29-ml-rollout-plan.md) describes the future application. This setup installs third-party dependencies and runs their own reference software. The Flagsmith database presently has a local development environment with a connected warehouse and zero experiment resources.

## Local inventory

| Component | Version or revision | Location and verification |
|---|---|---|
| Flagsmith platform | 2.295.2, released November 23 | Official container with a verified multi-architecture manifest. Development dashboard/API on port 8000, task processor on 8001, migrations exit 0. [Release](https://github.com/Flagsmith/flagsmith/releases/tag/v2.295.2) |
| Database | PostgreSQL 15 Alpine, current 15-series image pinned by digest | Updated within the upstream Compose major. Local persistent volume. Flagsmith warehouse connection uses `warehouse_type=postgres` and `config.source=flagsmith_database`. [Local warehouse setup](https://docs.flagsmith.com/getting-started/run-locally-with-a-coding-agent) |
| Containers | Docker Engine 29.10.1, Compose 5.8.1, Buildx 0.39.1, containerd 2.4.2 | Installed in the pre-existing Ubuntu 24.04 WSL2 distro. Official Docker APT source and signing key added. Thirteen previously absent packages installed. The Windows host uses `wsl -d Ubuntu` for Docker. Docker Desktop is unnecessary for this setup. [Installation source](https://docs.docker.com/engine/install/ubuntu/) |
| Flagsmith CLI | v2.0.0 | Verified official Windows AMD64 and Linux AMD64 release archives against their SHA-256 digests. Binaries are in `.local/bin/`. The Linux binary authenticated to the local project and returned zero features. The similarly named legacy npm package is a different CLI. [Release artifacts](https://github.com/Flagsmith/flagsmith-cli/releases/tag/v2.0.0) |
| Flagsmith Python SDK | 6.7.0 | Imported inside `.local/venv` on Python 3.12.10. Verified experiment evaluation, conversion, buffer settings, flush and close interfaces. SDK minimum for experimentation is 6.3.0. [SDK release](https://pypi.org/project/flagsmith/6.7.0/) · [Instrumentation](https://docs.flagsmith.com/experimentation/run-an-experiment) |
| HTTP service, numerical and test libraries | FastAPI 0.165.0, Uvicorn 0.55.0, HTTPX 0.29.0, NumPy 2.5.5, pytest 9.2.0 | Installed in the isolated environment. Node 24.12.0 on the host is sufficient for the published sparse reference. A canvas and browser-native SSE client can run without a frontend build dependency. [FastAPI](https://pypi.org/project/fastapi/0.165.0/) · [NumPy](https://pypi.org/project/numpy/2.5.5/) |
| HRM CPU reference | PyTorch 2.15.0+cpu, PyYAML 6.0.4 | Official PyTorch CPU wheel for this Python/OS. Four CPU threads in the smoke run. No GPU or API key needed for the measured reference path. [PyTorch CPU wheel index](https://download.pytorch.org/whl/cpu/torch/) |

The [Windows/Python dependency snapshot](requirements-windows-py312.lock) lists all 45 installed distributions. The [upstream artifact manifest](reference-artifacts.lock.json) contains exact URLs, local relative paths, byte sizes and SHA-256 values for the model weights, runners, data, source archives, CLI packages, original Compose file and Kaggle response. Its paths are relative to `.local/references/`. The workspace cache is excluded from Git using its own ignore file. Preserve the manifest with the plans when sharing.

**Container pins used in the working local environment**

```text
docker.io/flagsmith/flagsmith:2.295.2@sha256:48905c664152d8ae2c843ec9cee72ff197e7caff6e91b959bb851a235915ea35
docker.io/library/postgres:15-alpine@sha256:71280c83ff4f237f613c69f706729310e1ab65f70f6c06824bc53ba6b7480875
```

The untouched [upstream Compose](https://github.com/Flagsmith/flagsmith/blob/v2.295.2/docker-compose.yml) is cached under `.local/references/Flagsmith/`. The dependency-only copy at `.local/flagsmith/docker-compose.yml` pins the images, binds published ports to loopback, uses generated secrets and gives the database container a project-specific name. Both server and worker inherit `EXPERIMENTATION_ENABLED=true`. The complete application Compose with harness, workers and auto-bootstrap belongs to the build phase.

## Two usable model references

| Arm | Inputs and loader | Qualification evidence |
|---|---|---|
| **Candidate · LoopedWSP** | Use the maze files under `.local/references/LoopedWSP/weights/networks/` at main revision `2752cd9f2d2e1e3e30e6686b3dbc23d8bcab875c`. The authors' [browser reference](https://github.com/mbzuai-oryx/LoopedWSP/blob/5e67d93617ffadea5734e913de442663bef1eb3d/demo/maze.html) and [sparse weights](https://github.com/mbzuai-oryx/LoopedWSP/blob/5e67d93617ffadea5734e913de442663bef1eb3d/demo/maze_model.js) are cached in `LoopedWSP-demo/`. Encode each cell as row, column, character index. The published generic functions load weights, embed, loop and read out a grid. Use the authors' whole-state fixed-point stop or the full cap. | On training row 0 the published Float64 kernel under Node reached an unchanged state after 226 iterations, took **7.03 s** in the timed loop and matched all 900 target cells. The plain NumPy CLI exceeded the **120 s** process cap on the same row with one BLAS thread. Confirm multi-fixture parity for the service adapter. |
| **Control · Sapient HRM** | [Original checkpoint](https://huggingface.co/sapientinc/HRM-checkpoint-maze-30x30-hard/tree/0091ad91ff3f32b3562a5ac25a9bd06ad9154b2e), `all_config.yaml` and [original source](https://github.com/sapientinc/HRM/tree/ac15626f8db096a63c775b84c9dc868776a6feda). The original runtime imports FlashAttention. For this CPU host, cache the model modules from [community PR 54](https://github.com/sapientinc/HRM/pull/54) at `b3d6be35f2f35ea3efc0535d5184b0e1d21ac021`. Its attention fallback uses PyTorch SDPA. This is an unmerged upstream proposal. Label this runtime in any service results. | Loaded all 39 entries from the original checkpoint with strict key matching after removing its wrapper prefix. Used upstream character IDs (`# SGo` in order, offset by one), puzzle ID 0, batch 1, length 900, vocabulary size 6, evaluation mode and the configured 16 ACT steps. On the same training row, forward execution took **11.46 s**, predicting all 900 target cells correctly. |

The smoke used genuine weights and a single **training** input. No held-out maze was sent through a model. Both timings exclude parts of the request lifecycle and differ in what their reference drivers time. A service-level comparison needs equal admission conditions, warm engines, the same ingress-to-response clock, a decided resource budget and multiple mazes. If the CPU control implementation changes, repeat a fixed set of golden predictions against the official GPU runtime before claiming backend equivalence. On this machine there is a 6 GiB RTX 4050, but the verified setup uses CPU. The release claim is about these serving policies on declared hardware.

**Public data.** `.local/references/maze-30x30/{train,test}.csv` comes from [revision 549754de3d67eebe57b6b22c7d226b9412d55b07](https://huggingface.co/datasets/sapientinc/maze-30x30-hard-1k/tree/549754de3d67eebe57b6b22c7d226b9412d55b07). Each CSV is 1,807,030 bytes. Questions, answers and rating stay paired inside the verifier/data pipeline. Model workers receive questions only. Fetch directly from the pinned upstream location when packaging the public starter. The research cache includes an original Kaggle notebook response and the HRM source archive for reference, outside the public distribution.

## Operating the prepared dependency stack

In Ubuntu WSL, from the mounted workspace, these commands use the existing Compose project and keep the dashboard available during development. The first command in the foreground also keeps the WSL session active.

```sh
cd /mnt/x/Downloads/maze/.local/flagsmith
sudo docker compose --env-file /home/vkram/.config/maze-flagsmith/compose.env -p maze-flagsmith-dev up
```

In a second Ubuntu terminal, verify health, local CLI access and the feature inventory.

```sh
curl -fsS http://127.0.0.1:8000/health/liveness/
. /home/vkram/.config/maze-flagsmith/cli.env
cd /mnt/x/Downloads/maze
.local/bin/flagsmith-linux project list --json --jq '.[].name'
.local/bin/flagsmith-linux feature list --project 1 --json --jq 'length'
```

Expected results are a healthy response, `Maze Rollout Lab` and initially `0`. Local organization is `Local ML Rollouts`, environment `Development`. Operator credentials are in the WSL user's private `~/.config/maze-flagsmith/operator.json`. Management CLI and SDK environment settings are kept separately in `cli.env` and `sdk.env` there. Only load those files in the corresponding process. The operator is a local development administrator. Do not use that credential in an inference worker or browser. In a public starter, bootstrap a fresh account on the user's own instance.

To stop the dependency stack while preserving its database, run from the same Compose directory:

```sh
sudo docker compose --env-file /home/vkram/.config/maze-flagsmith/compose.env -p maze-flagsmith-dev stop
```

To check the Python runtime from PowerShell at workspace root:

```powershell
& .\.local\bin\flagsmith.exe --version
& .\.local\venv\Scripts\python.exe -c "import flagsmith, fastapi, uvicorn, numpy, torch; print(torch.__version__)"
uv pip check --python .local/venv/Scripts/python.exe
```

For a clean Windows Python 3.12 environment, the lock points directly to the SHA-256-pinned official PyTorch CPU wheel and resolves the remaining packages from PyPI. The lock is platform-specific. A release image should generate its own Linux lock and run a fresh-clone acceptance test.

```powershell
uv venv --python 3.12 .local/venv
uv pip install --python .local/venv/Scripts/python.exe --default-index https://pypi.org/simple -r docs/plans/requirements-windows-py312.lock
```

## CLI and API contract for implementation

CLI v2 is the operator tool. The versioned HTTP endpoints below are from the pinned platform. Use environment-scoped paths, CLI-managed credentials and response projections. Validate payloads against the installed server before a live write. [Official setup workflow](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent) · [Pinned API views](https://github.com/Flagsmith/flagsmith/blob/v2.295.2/api/experimentation/views.py) · [Pinned serializers](https://github.com/Flagsmith/flagsmith/blob/v2.295.2/api/experimentation/serializers.py)

| Operation | Interface and invariant |
|---|---|
| Warehouse | Read `api/v1/environments/<env>/warehouse-connections/`; require connected. For the local example, setup uses `{"warehouse_type":"postgres","config":{"source":"flagsmith_database"}}`. Runtime SDK event processor base `http://localhost:8000/api/` resolves to the v1 events endpoint. For a worker on the Compose network use the service hostname. |
| Flag | Create the project feature with its base/control value enabled. Add each treatment separately using `feature variant add` with `--key`, `--value` and `--weight 0`. Check the full definition locally and return only name, key, value and weight to the agent. A null key silently loses exposures. |
| Metric | `POST …/experiment-metrics/`; occurrence, direction up, definition version 1, event `maze_verified_in_budget`. Attach as expected increase. Guardrail events use their own names and directions. Use a persistent identifier across SDK calls. |
| Draft and start | `POST …/experiments/` with feature ID, hypothesis, attached metric, control state, candidate option ID, split and rollout. Fix audience at draft time with the native `audience.match` and `segment_ids` fields. Keep actual enrollment at zero through preflight. Approved `…/<id>/start/` and, when needed, `PATCH …/<id>/rollout/` activate the declared rollout. Maintain the same internal allocations throughout measurement. |
| Result | `POST …/<id>/results/refresh/`, then `GET …/<id>/results/`; honor the five-minute refresh limit. The service stream can be live while the native statistics show their last-computed time. |
| Finish | `POST …/<id>/complete/` with `rollout_decision=control` or `rollout_decision=variant` plus the integer `rollout_variant` option ID. The endpoint also supports `disable`. Completion freezes results and sets the environment's serving default. Read back the serving value and sample identities. |
| Runtime | Normal reads evaluate safety and access. `get_experiment_flag` both resolves and records eligible exposure. `track_event` at successful outcome uses the same identifier. The pinned Python SDK supports `flush_events()` and `close()`. Count application receipts and compare to the native aggregates. |

The next proof is one end-to-end request through a prospective harness with a native exposure and conversion. The project deliberately has no A/A results, A/B winner, application UI, agent token count or submission video yet. Those require implementation and measured evidence.
