# Universal evaluation workspace

[Open the workspace](https://maze-relay.vercel.app/) · [Release and recovery runbook](operations.md)

Model release teams need to find the candidate's exact failure cases and decide which cohorts can safely use it. Benchmarks send the same case to every selected checkpoint. Serving studies send each eligible request to the one model assigned by Flagsmith, then record verified outcomes and fallbacks independently.

| View | What you can inspect |
| --- | --- |
| Explore | Scroll a transparent React Three Fiber reconstruction of the recorded LoopedWSP run on `maze-553`. The lime route links to its receipt. The coral branch illustrates a real dead end in the same board. Reduced motion or unavailable WebGL displays a transparent render from the same camera. |
| Task Studio | Edit and export a manifest. Joined participants can seal and queue a private edition when the Flagsmith policy admits its roster and budget. |
| Benchmarks | Browse case receipts and compare revisions on shared inputs. |
| Arena | Replay two recorded outputs on the same timeline or run a live match with the current Flagsmith roster and time budget. |
| Run Monitor | Submit a fixture or custom board on the relay and inspect the assigned model, actual serving result, and shadow. Follow receipts and simulated arrival windows. |
| Flagsmith Control | Compare live cohort routing, browse native scorecards and study receipts, and replay the segment containment drill. |
| Research | Search recorded paper claims and open the actual scale probes, full holdout and compute comparisons. |
| Kaggle Notebook bridge | Package a public sealed edition as a notebook benchmark or head-to-head. Independently verify its returned predictions while the Flagsmith gate admits that packet. See the [bridge guide](../integrations/kaggle/README.md). |

## Start the self-hosted stack

```sh
docker compose --profile evaluation up -d --build --wait
docker compose ps
```

Open [the workspace](http://localhost:8787/workspace/) and [native Flagsmith](http://localhost:8000). Compose includes the native dashboard, task processor, PostgreSQL warehouse, and separate application evaluation store. The evaluation profile consumes queued work. A management-side process publishes read-only native snapshots every 30 seconds. Operator credentials stay in the management volume.

### Queue a private edition in Task Studio

Enable the seeded `evaluation_studio` flag in the intended environment or participant segment. Its value sets the permitted CPU models, case count, request deadline and queue capacity. Open **Task Studio**, join the relay, load the bundled example, and choose **Seal and queue**. Follow the sealed edition in **Benchmarks** as its jobs move from queued to complete. Repeating the same submission in the same session returns the existing edition. A separate participant cannot read its receipts. Closing the flag stops admission while owners can still inspect earlier jobs. [Fresh Compose proof](../evidence/studio-self-hosted-proof.json) · [Screenshot](media/studio-verified.webp)

For remote participant access, the [invite-only HTTPS deployment](../deploy/README.md) keeps the native management surface on the private network.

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
| FPRM compute comparison | LoopedWSP 50/50 · alphaXiv TRM 46/50 · official FPRM at 64 and 256 iterations each 45/50 |
| Maze-Hard full test split | LoopedWSP 1,000/1,000 · Sapient HRM 815/1,000. Canonical matches were 1,000 and 743 respectively. |
| EBR restart selection | One start 49/50 · lowest-energy result of five starts 48/50. Each matched 47 canonical answers. |
| Written weight efficiency | Original and all five released compact LoopedWSP checkpoints each verified and matched 6/6 canonical answers. The 928-weight profile took 91.08 seconds at p95 under the six-lane CPU pilot. |
| CLRS-Text LCS recurrence | The original 12-loop profile matched 12/12 final direction matrices. A three-loop cap matched 2/12. The pilot uses six cases at each of lengths 12 and 15 from a pinned public test shard. |

The full test split uses a 30-second budget per inference across six CPU lanes for LoopedWSP and up to four CUDA lanes for HRM. Treat request latency as an observation of that local setup. The other editions are diagnostic samples. The original matrix used NumPy CPUs for the two written weights and CUDA for HRM and EBR. Both recursive baselines used CUDA. Maze-Hard EBR uses one draw with 16 segments. The upstream evaluation uses five draws. TRM comes from the pinned [alphaXiv reproduction artifact](https://huggingface.co/alphaXiv/trm-model-maze). The [research plan](plans/2026-11-30-loopedwsp-experiment-program.md) tracks the wider protocols and remaining sweep conditions.

Fetch starter assets with `python -m ops.eval_assets`. Use `--profile research` for checked upstream sources, benchmarks, and additional checkpoints. For Docker, set `EVAL_ASSET_PROFILE=research` when creating the stack. Run `ops.assets` for original HRM and LoopedWSP assets. Install `requirements-research.txt` for TRM and FPRM. Configure CUDA-enabled interpreters using `HRM_PYTHON`, `EBR_PYTHON`, `TRM_PYTHON`, `FPRM_PYTHON` or `WSP_PYTHON`. The first four accept a corresponding `_DEVICE=cuda` setting. The written Sudoku adapter uses CUDA when its PyTorch can access it. Banking77 weights can be regenerated with `python -m ops.prepare_suite train --output retrained.npz`. A changed digest needs a new revision. The Banking77 data came from [PolyAI's CC BY 4.0 dataset](https://huggingface.co/datasets/PolyAI/banking77).

### Reproduce the Maze-Hard comparisons

Use `python -m ops.clrs_protocol --count 6 --sizes 12 15 --output clrs.json` followed by `python -m ops.suite run clrs.json` to reproduce the CLRS-Text slice after retrieving the research assets. The verifier compares the final `b` matrix as prescribed by the author brief. Arena shows each model's final matrix.

The paper protocol checks both any independently verified shortest path and exact agreement with the dataset's canonical answer. The reference answer stays in the sealed evaluator manifest. Every scheduled case stays in the denominator, including timeouts. Model recurrence counts keep their original units. Latencies include the actual hardware and worker overhead.

```sh
python -m ops.maze_protocol prepare --count 50 --models wsp trm-alpha fprm-64 fprm-256 --output compute.json
python -m ops.suite run compute.json --output compute-evidence.json
python -m ops.maze_protocol report EDITION_SEAL --output compute-summary.json
```

The FPRM edition uses the [official source](https://github.com/nilskiKonjIzDunava/fprm) and [Maze-Hard checkpoint](https://huggingface.co/fixed-point-reasoners/fprm). The measured profiles use a single deterministic restart and two bounded iteration caps. The upstream scaling result uses a cap of 35,000 iterations and multiple restart seeds. Use `--count 1000 --models wsp hrm` to seal the complete Maze-Hard test split. After `ops.suite seal`, run `ops.suite execute EDITION_SEAL --model wsp --lanes 6` and a separate HRM lane if the hardware permits. Model-scoped leases let interrupted workers resume safely. For a dedicated accelerator worker, give its environment a TLS-protected `EVAL_DATABASE_URL`, the pinned source and model mount, and the matching CUDA runtime. Management credentials stay with the console.

EBR restart selection uses the [authors’ model energy](https://github.com/wwillchen/ebr) to pick an output before independent scoring. Both profiles ran for 16 segments. The sealed 50-case sample uses a stable per-input seed and its own single-request batches. The upstream 1,000-case experiment uses different batch sizes and seed scheduling.

### Native studies and public access

The [task-generic operator workflow](../skills/flagsmith-model-rollout/references/universal.md) covers calibration, evidence reconciliation and cohort containment. Start new Banking77 studies as separate 0% drafts. Archived Banking77 IDs 6 and 7 each reconciled 200 requests and closed at control. The original Maze release includes native calibration, Bayesian inference, promotion and a strict-latency override. The paced Maze study closed at control after 24 scheduled requests. Run Monitor shows the observed time of every accepted dispatch. [Banking77 result](../evidence/banking77-native-release.json) · [Paced schedules](../evidence/paced-traffic-snapshot.json)

The public Vercel workspace serves a read-only release and benchmark archive. A self-hosted relay provides live projections, model inference, enrollment, and operator controls.

Use `python -m ops.paced export --output paced-traffic.json` after the sealed schedule reaches terminal states. The report includes the full window list with only public receipt fields.

The **Routing Lab** follows the live-tuning idea demonstrated in [Flagsmith for Unity](https://github.com/Harindulk/flagsmith-unity/blob/8d74de13af3c55d3de515e2dd639064406ebf7d9/com.flagsmith.unity/Runtime/FlagsmithBehaviour.cs). The relay evaluates three stable readback identities through the same runtime policy as inference. The browser compares changed values every six seconds while visible and shows the process boot and effective Arena policy. The readback calls use passive flag access. An actual request still has to pass admission before its exposure or outcome is recorded. Published evidence uses explicitly recorded probes.

Original `#evaluation`, `#arena`, `#experiments`, `#monitor`, and `#research` links resolve in the workspace. Regenerate the original paired editions with `python -m ops.import_legacy_editions`.

Explore loads its Three.js scene on demand. Lenis and GSAP share one scroll timeline and the canvas renders on scroll or pointer input. The self-hosted studio environment uses Greg Zaal’s [Studio Small 03 HDRI, CC0](https://polyhaven.com/a/studio_small_03). The 1K asset matches the pinned [Drei studio preset](https://github.com/pmndrs/drei-assets/tree/456060a26bbeb8fdf79326f224b6d99b8bcce736/hdri).

### Browser operator console

```sh
CONTROL_CONSOLE_URL=http://127.0.0.1:8799 docker compose --profile control up -d --build --wait
```

Open [the operator console](http://127.0.0.1:8799). Obtain your role credential privately from `/auth/reviewer` or `/auth/operator` in the `console` container. The reviewer can read and preview a registered task-generic study. The operator can apply that preview using its current digest. The console requires an exact origin, signs short-lived sessions, and rereads the native state when applying an action. It records the browser operator role and native readback in the local audit ledger. Keep this service on loopback or behind a private HTTPS access layer. The relay and Vercel build do not mount its credentials.
