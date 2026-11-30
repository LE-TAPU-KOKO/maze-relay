# External benchmark and head-to-head workflow

Use the [Kaggle evaluation skill](../../maze-relay-kaggle/SKILL.md) when a teammate supplies a notebook or needs a notebook runner for an edition. Only read that skill on this route.

The evaluator reads `kaggle_eval_rules` before preparing a packet and before verifying returned output. Use the existing release review process for any change to this flag. In the released default configuration the flag starts disabled. An operator can set allowed modes, maximum cases and maximum model count. Changing the policy requires reissuing a packet.

Return the packet digest, verified cases per model, any one-arm wins, and native exposure count. Use the benchmark report for output quality and the native serving scorecard for release decisions.
