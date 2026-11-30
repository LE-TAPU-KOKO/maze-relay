---
name: maze-relay-kaggle
description: Run a sealed Maze Relay benchmark or head-to-head from a Kaggle Notebook. Use when exporting public cases, translating notebook adapters, independently verifying predictions, or reviewing the Flagsmith Kaggle admission gate.
---

# Evaluate from a Kaggle Notebook

1. Identify the two adapter revisions for a head-to-head or the full roster for a benchmark. Put them in the registry with immutable artifact digests. An open-ended notebook entry is not proof of an artifact revision.
2. Seal the edition with `python -m ops.suite seal MANIFEST`. Keep expected outputs and nonpublic inputs on the evaluator.
3. Confirm the current environment and read the operator-approved `kaggle_eval_rules` flag. The flag is disabled on a fresh stack. A closed, unreadable, or invalid state denies packet export and receipt verification.
4. Follow [the notebook runbook](../../integrations/kaggle/README.md) to prepare the bundle and bind the adapters. Use the 24-case baseline to test the round trip before replacing checkpoints. The generated notebook does not contain service credentials.
5. Import `predictions.json` with `ops.kaggle_bridge verify`. Accept a result only after the packet is reconstructed from its stored seal and each expected case and model appears exactly once.
6. Report independently checked correctness, the complete denominator and verifier revision. Describe timing and adapter identity as notebook-reported. Report the both/neither/one-arm verified counts in head-to-head mode.
7. Route requests for a randomized model promotion to [the Flagsmith rollout skill](../flagsmith-model-rollout/SKILL.md). A notebook run cannot add warehouse events or authorize a serving change.

Use `python -m ops.capabilities find kaggle --stage evaluate --limit 4` to discover the CLI and integrations. Use `show ID` to resolve one pinned source. Load no additional skills when the current command and reference cover the task.
