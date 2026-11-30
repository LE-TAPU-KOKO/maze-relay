# Universal evaluation workspace

[Open the workspace](https://maze-relay.vercel.app/workspace/) · [Original release archive](https://maze-relay.vercel.app/) · [Release and recovery runbook](operations.md)

Model release teams need to find the candidate's exact failure cases and decide which cohorts can safely use it. Benchmarks send the same case to every selected checkpoint. Serving studies send each eligible request to the one model assigned by Flagsmith, then record verified outcomes and fallbacks independently.

| View | What you can inspect |
| --- | --- |
| Task Studio | Edit a manifest and export it to the CLI for authoritative validation and sealing. |
| Benchmarks | Browse case receipts and compare revisions on shared inputs. |
| Arena | Replay two recorded outputs on the same timeline. The local live Arena is in the original lab. |
| Run Monitor | Follow observed and scheduled receipts from the simulated traffic dispatcher. |
| Flagsmith Control | Check native experiment state, warehouse and Bayesian results. Browse the original 800 release cases and replay the segment containment drill. |

## Start the self-hosted stack

```sh
docker compose --profile evaluation up -d --build --wait
docker compose ps
```

Open [the workspace](http://localhost:8787/workspace/) and [native Flagsmith](http://localhost:8000). Compose includes the native dashboard, task processor, PostgreSQL warehouse, and separate application evaluation store. The evaluation profile consumes queued work. A management-side process publishes read-only native snapshots every 30 seconds. Operator credentials stay in the management volume.

### Seal and run a starter benchmark

```sh
docker compose run --rm operator ops.prepare_suite intent --count 20 --output /state/intent.json
docker compose run --rm operator ops.suite seal /state/intent.json
docker compose run --rm operator ops.suite inspect EDITION_SEAL
```

The seal command prints the edition fingerprint. Read a page of cases with `GET /api/eval/editions/{seal}/cases?offset=20` from an authenticated session. After completing a synchronous local run, `python -m ops.suite run manifest.json --output edition.json` can export a public manifest and its receipts. Private editions stay in the local store. Exported projections strip reference answers from the case inputs.

In the local workspace, choose **Join relay**. Public sealed editions from that store appear in the catalog once the Flagsmith participant gate grants access. Their scorecards aggregate across the edition, with individual case receipts loaded 20 at a time.

To add a task, register its worker and verifier entry points using the [registry](../harness/eval/registry.py) and [model config](../configs/models.json). A manifest defines inputs, model revisions, task verifier, request budget, and visibility. The model worker receives only the normalized input and deadline. The job ledger reclaims expired leases and fences late writers.

### Measured benchmark samples

| Edition | Verified |
| --- | --- |
| Maze-Hard checkpoint matrix | LoopedWSP 12/12 · WSP-928 12/12 · official EBR 12/12 · Sapient HRM 10/12 |
| Maze-Hard recursive baselines | Official EBR 12/12 · alphaXiv TRM reproduction 11/12 |
| Banking77 | Character centroid 166/200 · word Naive Bayes 151/200 |
| Tower of Hanoi | LoopedWSP and the classical reference each returned 6/6 legal optimal sequences |
| Sudoku-Extreme | LoopedWSP and official EBR each verified 2/2 held-out boards within the 180-second budget |

These selected samples are diagnostic runs. The matrix used NumPy CPUs for the two written weights and CUDA for HRM and EBR. Both recursive baselines used CUDA. The Maze-Hard EBR edition uses one draw with 16 segments. The upstream evaluation uses five draws. TRM comes from the pinned [alphaXiv reproduction artifact](https://huggingface.co/alphaXiv/trm-model-maze). The [research plan](plans/2026-11-30-loopedwsp-experiment-program.md) tracks the wider paper protocols, including FPRM, depth, FLOP and scaling sweeps.

Fetch starter assets with `python -m ops.eval_assets`. Use `--profile research` for additional checked sources, benchmarks, and checkpoints. Run `ops.assets` for original HRM and LoopedWSP assets. Install `requirements-research.txt` for TRM. Configure the adapter's CUDA-enabled interpreter using `HRM_PYTHON`, `EBR_PYTHON`, `TRM_PYTHON`, or `WSP_PYTHON`. Set `EBR_DEVICE=cuda` or `TRM_DEVICE=cuda` when available. Banking77 weights can be regenerated with `python -m ops.prepare_suite train --output retrained.npz`. A changed digest needs a new revision. The Banking77 data came from [PolyAI's CC BY 4.0 dataset](https://huggingface.co/datasets/PolyAI/banking77).

### Native studies and public access

The [task-generic operator workflow](../skills/flagsmith-model-rollout/references/universal.md) covers calibration, evidence reconciliation and cohort containment. Banking77 native A/A and A/B are separate 0% drafts. The archived Maze release contains the completed native calibration and A/B, with verified occurrences, Bayesian inference, promotion and a strict-latency override. The paced Maze study uses seeded slots with one dispatch per 15-minute window and preserves expired slots.

The public Vercel workspace serves a read-only release and benchmark archive. A self-hosted relay provides live projections, model inference, enrollment, and operator controls.
