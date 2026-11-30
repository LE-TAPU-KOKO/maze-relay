# Kaggle Notebook bridge

Use a Kaggle Notebook as an external runner for a Maze Relay benchmark or a two-model faceoff. A release engineer seals the inputs, roster and verifier locally. The notebook runs one callable per model against the shared cases and returns predictions. Maze Relay re-scores the entire matrix using its own verifier, then writes the same evidence format used by Benchmarks and Arena.

[Replay the verified sample](https://maze-relay.vercel.app/workspace/#view=arena&edition=kaggle-maze-baselines) · [Open the scorecard](https://maze-relay.vercel.app/workspace/#view=benchmark&edition=kaggle-maze-baselines) · [Cloud run receipt](../../evidence/kaggle-cloud-verification.json) · [SDK gate proof](../../evidence/kaggle-bridge-gate.json)

## Run the sample

On a fresh self-hosted stack, platform setup creates `kaggle_eval_rules` disabled. For an existing stack run `python -m ops.kaggle_bridge init` from the configured operator environment. Enable the flag in the selected Flagsmith environment for the duration of the evaluation. The default value admits both modes, up to 100 cases and four models.

```json
{"modes":["benchmark","head-to-head"],"max_cases":100,"max_models":4}
```

The bridge reads the current flag with the server SDK before export and verification. Disabling it immediately gates both operations on subsequent invocations. A changed policy invalidates old packets. If the flag is unavailable or the policy fails validation, resolve the local Flagsmith configuration before retrying.

```sh
python -m ops.kaggle_bridge example --output maze-baselines.json
python -m ops.suite seal maze-baselines.json
python -m ops.kaggle_bridge prepare EDITION_SEAL --mode head-to-head --output notebook-bundle
```

Use the printed seal in the third command. Open `notebook-bundle/maze-relay.ipynb` in a Python 3 notebook from that directory and run both code cells. The [bundled example notebook](example/maze-relay.ipynb) and [packet](example/dataset/packet.json) also run locally without Flagsmith or network access. To import its predictions, first seal the sample and verify that the active Flagsmith policy matches the exported packet. Each case in the demo uses the public Maze-Hard test split and both portable baseline adapters.

```sh
python -m ops.kaggle_bridge verify notebook-bundle/dataset/packet.json notebook-bundle/predictions.json --output kaggle-evidence.json
```

Use `--mode benchmark` for a wider roster and repeat `--case CASE_ID` when you need a sealed subset. To evaluate your own model, register its ID, task, revision and artifact digest. Then bind the notebook adapter to that ID in the final cell. Inputs are normalized by the task verifier at export. Return the model's raw prediction in the same format as the local adapter. A notebook error earns a failed receipt. Compare correctness first and treat notebook timing as an observation of the notebook runtime.

## Push a private notebook to Kaggle

Pass `--kernel OWNER/NOTEBOOK --dataset OWNER/DATASET` to `prepare` to generate Kaggle CLI metadata. Use new slugs for a new dataset and notebook. After authenticating to Kaggle, run these commands from the evaluator. The dataset create command defaults to private. Keep the packet private and only use material your team can share under its data terms. [Kaggle dataset commands](https://github.com/Kaggle/kaggle-cli/blob/main/docs/datasets.md) · [Kaggle notebook commands](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md)

```sh
kaggle datasets create -p notebook-bundle/dataset --keep-tabular
kaggle kernels push -p notebook-bundle
kaggle kernels status OWNER/NOTEBOOK
kaggle kernels output OWNER/NOTEBOOK -p notebook-output
python -m ops.kaggle_bridge verify notebook-bundle/dataset/packet.json notebook-output/predictions.json --output kaggle-evidence.json
```

The generated notebook disables internet access and includes a standard Kaggle dataset mount. If a chosen model needs GPU or weights, configure its notebook accelerator and approved model attachments before running. The upload uses `--keep-tabular` to preserve the exact packet bytes and filename.

Both modes completed in private Kaggle Notebooks. Each downloaded file contained 48 receipts over 24 shared cases. The evaluator matched the sealed packet and verified both baselines on every case. The public receipt includes the packet digest and downloaded file hash.

## What each system verifies

| Property | Authority |
| --- | --- |
| Whether the task can be exported or accepted | The current Flagsmith SDK read of the mode and task-size limits |
| Cases, roster, revisions and verifier | The local sealed edition fingerprint |
| Packet and receipt scope | Maze Relay rebuilds the packet on import, checks reference isolation, and requires exactly one row per case and model |
| Correctness | The evaluator's task verifier using local references |
| Adapter identity and timing | Notebook-reported fields. Review the notebook and its pinned model sources for provenance. |
| Experiment exposure and release decisions | The separate live Flagsmith experiment lifecycle. A notebook import has zero serving exposures. |

The bridge writes a new report, so the original queued edition and its worker ledger stay useful for an independent local comparison. Review reports before publishing them because input and normalized output are included. The gate proof recorded both modes, then restored the flag to disabled. Each mode had 48 receipts on 24 cases. Both baselines verified every case.

The runtime gate follows the live policy idea shown in [Flagsmith for Unity](https://youtu.be/MDTyBDQOfYs?si=CVzgFXRn8FQcQyBp). In Maze Relay, it controls which notebook runs the evaluator can issue and accept. [Unity integration source](https://github.com/Harindulk/flagsmith-unity)
