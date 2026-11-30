# LoopedWSP replication protocol

Use released weights for inference claims. Record the model artifact digest, fixture split, input transform, deadline, verifier and analysis window. Keep a timed-out trial in the denominator. Keep historical authoring and training claims separate from new inference evidence.

| Family | Exact full run | Independent acceptance criterion |
| --- | --- | --- |
| Maze-Hard 30×30 | All 1,000 official test mazes without retuning | Each path is valid and shortest. Record the paper's move-order equality separately. |
| Maze size | Recreate the paper's generator and sample inventory at 60×60 and 100×100 | Verified optimal path by size. Record loops, runtime and deadline misses. |
| Loop reuse and compute | Sweep keyed iteration caps across matched difficulty strata | Compare quality, fallback and latency on the same weights. |
| Compact models | Count weights and run all 1,000 test rows for each released weight cap | Independent shortest path, checkpoint parameter count, model-specific tokenizer and loop rule. |
| Training outcomes | Run random-init copies and learned baselines with the same split, schedule and compute budget | Record every seed, training curve and final accuracy. Reserve the test split. |
| Authoring cost | Run equivalent authoring jobs with the original prompts and provider checkpoints | Count creation API responses at collection prices. Report inference separately. |
| Direct frontier text | Recreate the paper's exact checkpoint, prompts and budget where available | Parse routes and independently verify the same rows. Record invalid outputs and failures. |
| Sudoku-Extreme | Run official full and first-10,000 splits. Repeat for the loop-limited checkpoint. | Preserve clues, validate digits in every row, column and box, and check the unique solution. |
| Hanoi and checker jumping | Run each paper size with its own checkpoint | Stream move legality, goal and optimal move count independently. |
| GraphWalks | Match the named graph and token tiers | Compare node-set F1 against reachability and report memory ceilings. |
| CLRS-Text | Pin SCC, MST and LCS datasets and checkpoints separately | Verify component partitions, minimum tree weight and exact subsequence length. |
| SATLIB | Run the three named splits | Validate assignments and obtain verifiable UNSAT evidence. |
| PlanBench | Replay each domain fixture with its official model | Verify every action, the final goal and plan length in a domain simulator. |
| Remaining reasoning tasks | Pin checker, parity, chains, compact graph and language workloads separately | Use one independently testable checker per task. |

For a new native comparison, register task intake and the deterministic verifier through the generic release harness, restrict each adapter to compatible inputs, then run offline and paired checks before exposing an arm. Use an isolated Flagsmith flag, keyed variant, 0% draft, fixed randomization unit, and scoped rescue. Never send an expected answer to the model. A paper result can be a model benchmark without counting as a live experiment exposure. [LoopedWSP](https://mbzuai-oryx.github.io/LoopedWSP/) · [Kaggle](https://www.kaggle.com/docs/benchmarks) · [DeepEval](https://deepeval.com/docs/evaluation-introduction)
