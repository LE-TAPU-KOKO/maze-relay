# Bring a model

A worker entry is an importable module and a class name. The constructor opens the model once. The method receives the input and an absolute monotonic deadline. Return the model prediction and the iteration count. The parent process enforces the remaining time even if the adapter ignores the deadline.

For a maze model, the prediction has the original grid dimensions. Walls, start and goal stay intact. Mark the path through open cells with `o`. Add the class to a trusted adapter registry, mount your code and model assets into the relay container, and set `ADAPTER_REGISTRY` to that registry's path. Register its key as the Flagsmith variation value. Model artifacts, runtime versions, hardware and deadlines belong in the study protocol.

## A second task

`reverse_spelling.py` implements a minimal spelling model, independent verifier and fallback. To run it through the real worker protocol with no downloaded models, run the following from the checkout.

```sh
python -u -m harness.worker examples.custom-adapter.reverse_spelling:ReverseSpelling
```

After the ready message, send one JSON line, for example `{"input":"radio","seconds":5}`. The response includes `"prediction":"oidar"`. For a full integration, import the module with `importlib.import_module`, construct `Task(module.verify, module.fallback)`, then call `harness.release.serve`. Supply a native feature name, evaluated identity flags, trial claim, worker mapping, proof and request deadline. Store receipts using occurrence names for your task. See the executable `test_custom_task_conversion` and `test_custom_worker_process` examples in [the release tests](../../tests/test_release.py). The maze console, puzzle generator and native maze metrics are application-specific.
