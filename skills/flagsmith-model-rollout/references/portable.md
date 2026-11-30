# Run this skill outside Maze Relay

Copy this skill directory into a project-scoped Agent Skills installation. The standalone runner uses Python 3.10 or later, Git for archive review, and Flagsmith CLI v2. It works without installing Maze Relay. Set `FLAGSMITH_API_URL`, numeric `FLAGSMITH_PROJECT`, and `FLAGSMITH_ENVIRONMENT`. Use the CLI's scoped authentication for that origin. `FLAGSMITH_BINARY` can select a specific CLI binary.

## Turn a brief into a reversible change

Confirm the flag, environment, default value, intended value, and rollback signal. Read the consumer code for both paths. Use a separate draft when the change requires a randomized experiment. For a straight staged release, preview the disabled draft first.

```sh
python scripts/portable.py plan draft report_export --value baseline
python scripts/portable.py gate draft report_export --value baseline --approve REVIEW_DIGEST
python scripts/portable.py apply draft report_export --value baseline --approve REVIEW_DIGEST
```

Confirm the matching target and digest with the owner before applying. Repeat the steps with `activate --value candidate` after the consumer path is ready. Exercise the actual application route and preserve a short receipt. To contain a regression, preview and apply `rollback --value baseline` to disable the feature and restore the baseline. If a write returns ambiguous output, inspect native state before requesting a new review.

For cleanup, commit the consumer code change that removes the flag reference. Use `plan archive FLAG --repo /path/to/repository`. The preview requires clean tracked source, zero verified identity overrides, no segment overrides, no unfinished native experiment, and a disabled state in each environment of the selected project. Archive and export the readback using the approved digest. Archived flags remain available to the native audit trail.

## Optional Claude Code hook

In a project-scoped Claude Code settings file, register a `PreToolUse` command with matcher `Bash` and an `if` pattern that matches the installed script's apply invocation. Set the command to `python /absolute/path/to/scripts/claude_hook.py`. The hook denies stale or unreadable proposals and leaves the host’s permission rules in force. The standalone apply command independently revalidates the digest, so it also works in a host without hooks. [Claude Code hook schema](https://code.claude.com/docs/en/hooks)

## Reproduce the archived agent review

From a Maze Relay checkout, use `python skills/flagsmith-model-rollout/scripts/review_packet.py evidence/banking77-native-release.json` to render the review prompt. Repeat with `--compact` for the same decision fields in a smaller packet. In separate read-only turns, use the same host, model and settings, then compare the decision JSON and host-reported token usage. [Measured Codex pair](../../../evidence/agent-release-review.json)

The [host rehearsal](../../../examples/incident_agent/measure_skill.py) installs a copy of this skill in each temporary checkout. Its read-only tools provide full or projected evidence for the same four-stage native transcript. Run `python examples/incident_agent/measure_skill.py --codex /path/to/codex --model MODEL --pairs 2 --output run/skill`. The observed tool payload fell from 3,767 to 301 bytes and both conditions produced identical facts. Whole-turn median input rose from 81,219 to 89,927 in those two pairs. [Recorded comparison](../../../evidence/hosted-skill-replay-comparison.json)

For a read-only review, `--only packet --lean-host --pairs 3` verifies the portable transcript locally and sends the copied skill and decision fields in one startup packet. The three matched-output trials used 32,971 median whole-turn input tokens, 59.4% below the historical full-response baseline. The receipt includes the lower-performing tool-based configurations and both cached and output counters. [Bootstrap trial receipts](../../../evidence/skill-bootstrap-optimization.json)
