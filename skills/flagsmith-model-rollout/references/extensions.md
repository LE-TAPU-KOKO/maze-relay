# Select tools on demand

Use native CLI v2 for routine inspection, experiment state, and scoped writes. The runtime SDK handles dispatch and exposure. The management credential belongs to the operator process. The public renderer gets only the approved evidence snapshot.

| Capability | Optional tool | When to load |
| --- | --- | --- |
| Skill discovery | Vercel `find-skills` from `vercel-labs/skills` | The current workflow lacks a specific capability. Search by the capability and review the exact upstream source before installing. |
| Design clarification | `grill-me` from `mattpocock/skills` | Two plausible decisions conflict on eligibility, safety or cost. |
| Scope and maintenance review | `ponytail` from `dietrichgebert/ponytail` | A solution adds dependencies or operational surfaces. Keep independently useful safety checks. |
| Product behavior verification | Playwright or an enabled browser connector | Capture a specific request, path or flag readback. |
| Source and PR evidence | Git CLI or an enabled GitHub plugin | Review diffs and public artifacts. |
| Remote production control | Flagsmith CLI with the approved target | Use scoped readback and reviewed digests. |

Run `ops.job extensions CAPABILITY` to return a single descriptor. This command never installs a skill or starts an MCP server. Use `npx skills find <capability>` to discover candidates, review their source, pin the revision, then install to a project scope only if the environment needs it. Add MCP or connector credentials through their native host setup. Avoid adding duplicate surfaces just because a tool is available.

The before-write hook accepts an operation, phase and compact JSON on standard input. Pass a human-approved plan's exact digest and environment fingerprint, never the entire plan. The same plan is recalculated when the write executes. This is a CLI hook contract suitable for an agent host adapter.

```sh
printf '%s' '{"approval":"REVIEWED_DIGEST","environment_hash":"APPROVED_ENV"}' |
  python -m ops.job before-write start --phase paper-traffic
```

An allowed response authorizes only the displayed fresh plan in the current review. It does not execute the proposed change. On a stale response, inspect the new diff and obtain fresh review. Run `ops.job verify --phase paper-traffic` after applying. Run `ops.job handoff --phase paper-traffic` before an agent session or control-plane handover.

- [Vercel Skills CLI](https://www.skills.sh/docs/cli)
- [Grill Me](https://www.skills.sh/mattpocock/skills/grill-me)
- [Ponytail](https://www.skills.sh/dietrichgebert/ponytail/ponytail)
