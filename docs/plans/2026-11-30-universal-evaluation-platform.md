# Maze Relay universal evaluation platform implementation plan

**Status** Planning only. Resume from `ffad979`. This plan governs the next implementation pass once requested.

**Goal** Give model teams one environment to author an evaluation, compare models on identical cases, and ship an inference policy through native Flagsmith with a verifiable rollback.

**Architecture** Task, benchmark, model, and rollout contracts are separate. A shared evaluator runs checkpoints and model APIs through isolated adapters, and server-side verifiers issue durable receipts. Self-hosted Flagsmith owns runtime eligibility, assignment, exposure, Bayesian inference, and release controls. A dedicated dashboard combines native readbacks with operator telemetry and case evidence.

**Proposed stack** Keep FastAPI, Python adapters, and the Flagsmith SDK and CLI v2 management path. Use PostgreSQL for the shared evaluation ledger, with a separate database or credentials from Flagsmith. Use React, TypeScript, Vite, Motion, and a focused canvas renderer for the workspace. Use Docker Compose for the full reference deployment and Vercel for the public judge experience.

Companion plans cover the [LoopedWSP experiment program](2026-11-30-loopedwsp-experiment-program.md) and the [motion UI, custom dashboard, and demo](2026-11-30-platform-motion-and-demo-plan.md).

## Repository baseline and scope

| Works in the current branch | Gap the next release must close |
| --- | --- |
| `adapters.json` registers HRM, LoopedWSP, and a capped runtime of the same WSP checkpoint. | Add distinct paper checkpoints and modern provider adapters with verifiable provenance. Publish observed results across several model families. |
| `harness/release.py` already separates a verifier and fallback. `harness/service.py` still accepts a maze grid and uses a fixed study enum. | Make task registration, benchmark editions, run submission, task-specific playback and native studies work through common contracts. |
| `ops/evaluate.py` evaluates a selected two-model maze pair. The archive has 24 paired matches and 1,288 scored serving cases. | Make cases, scores, output artifacts, and failures available for new suites as they execute. Expand same-input comparisons to a configurable roster. |
| `ops/paced.py` supports one sealed scheduled Maze-Hard arrival per real 900-second window. | Make pacing, cohort creation, expiry and restart portable to any compatible task. Show receipts and schedule state live. |
| `ops/paper.py` can probe selected upstream weights offline. Sudoku hit the local deadline. | Turn paper claims into named, runnable protocols with source evidence, budgets, artifacts, and explicit results or blockers. |
| `web/app.js` adds research in the same page shell. | Replace the product shell with a meaningfully different workspace driven by live UI state and task-specific visualizations. |
| Native Flagsmith and CLI exist. The agent has helper scripts and a digest check. | Deliver a genuine custom experiment-control dashboard, a workflow agent that executes the lifecycle, and a portable skill with triggerable hooks and tested cleanup. |
| The Vercel deployment presents a redacted archive. | Publish the public portal and wire a real persistent executor and dashboard read model for live views. Expose an accurate offline state. |

Read the old [paper-lab handoff](2026-11-30-paper-lab-handoff.md) for historical operations. Its running-process observations are historical. Check current health when implementation begins. The event submission is already locked. The new release has its own evidence and video.

## Product decisions

1. **Universal evaluation at the core.** A researcher registers a versioned task with inputs, output schema, verifier and renderer. A benchmark is a versioned set of cases. A model is an adapter with capabilities and immutable provenance. A platform operator turns a compatible comparison into a Flagsmith rollout.
2. **Three independent run intents.** Benchmarks evaluate every compatible enrolled model on each sealed input. Arena evaluates two or more models on the same input, with no production exposure. Serving experiments expose each eligible unit to one native assignment. Shadow runs are tagged and excluded from the primary metric.
3. **A custom dashboard over an upgradeable instance.** Use supported Flagsmith APIs and CLI for native reads and writes. Keep the app's case traces and operational charts in a separate integration. An upstream patch is a contingency after an API contract gap is demonstrated. Document its tests, minimal change and upgrade path first.
4. **One full benchmark-to-release story.** Start with a Maze-Hard challenger using genuinely different weights. Prove portability with a non-maze task that can also go through a real native rollout. Sudoku is a paper lane. Use intent classification as the developer starter so the generic contract reaches a practical service beyond puzzle solving. [Banking77 task candidate](https://huggingface.co/datasets/PolyAI/banking77)
5. **Explicit publication.** Publish only approved public fixtures, redacted outcomes and historical or live source labels. Keep management credentials, private inputs, organizational controls and unpublished benchmark answers within the persistent deployment.

Extending the fixed maze routes would deliver another domain-specific demo. A generalized replacement of the Flagsmith engine would increase maintenance and lose the native inference and operator integration the event rewards. The selected route adapts the existing verified release primitive into a task platform and makes the native dependency observable.

## System flow

```mermaid
flowchart LR
    Studio[Task Studio] --> Edition[Sealed benchmark edition]
    Edition --> Pair[Paired evaluation and Arena]
    Requests[Live and simulated requests] --> Admission[Workload firewall]
    Admission --> SDK[Flagsmith SDK assignment]
    SDK --> Serving[Assigned serving run]
    Pair --> Worker[Isolated model adapters]
    Serving --> Worker
    Worker --> Verify[Task verifier]
    Verify --> Ledger[Case receipt and event outbox]
    Ledger -->|Eligible serving events| Native[Self-hosted Flagsmith and warehouse]
    Native -->|Flags and experiments| SDK
    Native --> Control[Custom Flagsmith dashboard]
    Ledger --> Control
    Ledger --> Portal[Public benchmark and replay portal]
    Agent[CLI and approved agent actions] --> Native
```

## Target contracts

| Contract | Required fields and invariants |
| --- | --- |
| Task revision | `task_id`, revision, typed input and output schemas, verifier revision, optional fallback and renderer, supported modes, resource limits. The verifier gets expected answers or reference state, and model inference gets the public input only. |
| Model revision | Family, adapter, source revision and digest or dated provider model ID, prompt/decoding configuration, capability matrix, runtime/image digest, limits, license and allowed eval modes. A changed checkpoint or serving configuration gets a new revision. |
| Benchmark edition | Fixture digests, train/development/public/private split, sampling seed, judge and model revision seals, budget, primary score, aggregate policy and publication visibility. Coverage explicitly includes timeout, abstention, skipped incompatibility and failure. |
| Run / case receipt | UUID and idempotency key, mode, edition or study, case digest, assignment and effective model, timers, budget/cost, verifier version, outcome, output artifact pointers, fallback reason and immutable evidence provenance. A retried HTTP submission resolves to the same logical unit. |
| Native experiment mapping | Environment fingerprint, native experiment and flag IDs, keyed variants bound to model revisions, audience and traits, metric IDs, planned horizon and stop rule, approval digest and readback. The registration never invents a native arm. |
| Public read model | Environment, source and last observed timestamps, release and reconciliation states, redacted receipts, stable deep links, and explicit coverage. Serving and Arena receipts keep their mode in exports. |

Preserve current maze URLs, published case links, and old experiment receipts through adapters and legacy import. Route old models through the same verifier and compare archived aggregate totals before switching reads. New persistent studies get distinct native flags. Reuse the existing release primitive, proof isolation, scheduler behavior, and receipt export where the new contracts permit it.

## Flagsmith and workload firewall

- Native state governs member and cohort access, keyed routing, rollout weights, time/strict-customer overrides, shadow admission, worker capability policies, scheduled traffic pause, and emergency stop. All changes get a scoped plan and fresh readback. Demonstrate a real segment-only policy change and restoration on one process boot.
- Split credentials for public readers, SDK evaluation, simulator, and approved management. Validate schemas, media and payload limits before queueing. Namespace idempotency by subject and operation. Rate-limit by workspace and model. Bound queue wait, wall-clock inference, iterations, output size, GPU reservation and provider spend.
- Load pinned artifacts. Use isolated worker profiles, filesystem boundaries and outbound provider allowlists. Task plugins added by an administrator run in the appropriate worker environment. User-uploaded data is treated as data. Secret material never goes into example prompts, output URLs, public exports, or agent transcripts.
- Record the gate that handled each request. For example, invalid input rejects before exposure; a protected segment can use its baseline; a failed model can receive an explicit verified rescue or typed safe failure. Degraded routing stays visible. Flagsmith or the measurement warehouse unavailable blocks new scored enrollment and control-plane changes. A configured, verified safe policy may serve with an explicit fallback status.
- Commit terminal receipts and outbound event intents together. Reconcile native exposure/event counts and warehouse lag before interpreting results. Check replay and logical deduplication under retry. Use a dedicated ingestion/warehouse profile for sustained traffic after load testing. The built-in PostgreSQL warehouse remains a practical self-hosted demo configuration. [Native exposure and conversion semantics](https://docs.flagsmith.com/experimentation/run-an-experiment) · [Self-hosted warehouse limits](https://docs.flagsmith.com/experimentation/self-hosting)

## Implementation sequence and measurable exit checks

All paths below are repository-relative. New names are proposed boundaries and may be adjusted during design review. Each stage has its own reviewable changes, a verification run, and an evidence record. Run the existing suite before the first change.

After Stage 0 defines the interfaces, advance three workstreams together. Build task contracts with the non-maze starter. Qualify EBR and WSP-928 against the same Maze-Hard fixtures. Build the new workspace and Flagsmith control route using real current receipts while new adapters qualify. The first review should include distinct page layouts and native readback. Integrate the streams for the first public release.

| Stage | Implementation slice and file boundaries | Exit checks |
| --- | --- | --- |
| 0. Contracts and inventory | Document intent and incompatibility rules in `docs/architecture/evaluation.md`. Inventory model sources, hardware, activity profiles and licenses in `configs/model-sources.yaml`. Seal legacy fixture checksums and record current routes and archive counts. | Legacy contracts recorded. TRM, EBR, FPRM, LDT and Looped Flows have individual artifact tickets and source status. A model's name can never substitute for a verified artifact. |
| 1. Task API and durable scheduler | Introduce `harness/eval/contracts.py`, `registry.py`, `runner.py` and `storage.py`; reuse `harness/release.py` and the existing API through a maze compatibility layer. Add migration and events in `harness/migrations/`. Add versioned task, model, edition, run and case API routers. | Register a task via config and package entrypoint, run an edition, query all receipts and resume an interrupted job. Parallel workers claim each case/model once logically. Unavailable or incompatible adapters yield typed results. Existing paths and historical evidence are reproducible. |
| 2. Reference integrations and real model results | Package `tasks/maze`, `tasks/sudoku`, `tasks/hanoi`, and `examples/intent-routing`. Move matrix dispatch out of `ops/evaluate.py` into the shared runner and extend `ops/paper.py` to emit common case evidence. Add prepared WSP-928 and EBR adapters before the first expanded Maze-Hard run, then TRM and FPRM. | First public release shows observed WSP, WSP-928, HRM and EBR results for one shared Maze-Hard edition, pending source/runner preflight. Sudoku has a separately scored paper comparison and Hanoi has a task-native replay. The intent starter can be added without a core app edit and runs two independent models through one verifier and one real native A/B. |
| 3. Native release controls and reusable traffic | Add `harness/experiments.py`, projected read APIs, and generalized manifests around `ops/rollout.py` and `ops/paced.py`. Replace hardcoded phase enrollment with a task/study contract. Add calibrate, start, pause, review, promote, rollback, and archive audit receipts. | Pre-register frozen cases and thresholds. A/A reconciles before the challenger study. Observed arrivals land in their own 900-second windows, survive restart without double exposure, and stop or expire cleanly. A scoped containment drill leaves an unaffected cohort running. One completed native decision uses actual verified events. |
| 4. Rebuilt frontend and custom dashboard | Build `frontend/src/routes/` with separate browse, Arena, Run Monitor and Flagsmith control routes. Replace the legacy hash shell through a link migration. Add case renderers, accessible state-driven animation and query/filter state. See the motion desk plan. | Show one distinct visual entry point per workflow. Public viewers inspect a paired case, click through a native result to a redacted receipt, and compare paper claim evidence. Operators view a policy explanation, staged diff, warehouse and fresh SDK evaluation. No fake live animation. |
| 5. Agent product and portable skill | Extend `ops/job.py` into a resumable CLI state machine with installable hooks, capability manifests, approval evidence and stale-flag dependency analysis. Package the portable core in `skills/flagsmith-model-rollout/` with scripts, references, fixtures and host adapters. Add a run review UI. | From a fresh installation, an agent takes a release brief through draft, A/A, reviewed start, live troubleshooting, decision, rollback, and safe cleanup. In an isolated re-run it denies stale approval, wrong environment and partial warehouse data. A second Flagsmith project can use the documented CLI path without importing Maze Relay. |
| 6. Docker, Vercel and operations | Extend `docker-compose.yml`, `Dockerfile`, `vercel.json` and deployment docs. Provide API, worker, scheduler, database, warehouse/task processor, operator and public read publisher. Separate baseline CPU, heavy GPU, and provider credential profiles. | Fresh Compose starts sample workloads without provider credentials. Restart during a study and verify resume. Public Vercel URLs show replay and live/snapshot state; authenticated requests reach a persistent deployment. Keys and holdouts stay out of bundles. Verify telemetry, backups and scoped rollback. |
| 7. Proof and launch film | Record actual task authoring, distinct checkpoint inference, a cross-task native experiment and approved containment. Build the 2:50 HyperFrames timeline and editable scene assets. Publish walk-through and rubric evidence map. | Judge can open each proof at a stable URL, reproduce a sample through Compose, and see the native flag and actual route change. The film is under three minutes and identifies synthetic traffic. |

Use the following targeted checks as implementation contracts. Treat the paths and commands as planned test targets.

| Scenario | Planned check | Expected evidence |
| --- | --- | --- |
| Add a new task | `python -m pytest -q tests/test_eval_contracts.py` | Install the intent starter out of the package directory, seal its cases, compare two adapters, query a case and open its direct URL. Also replay an old maze URL and compare old aggregate counts. |
| Execute the same evidence twice | `python -m pytest -q tests/test_eval_ledger.py` | Cancel and restart a worker midcase. Prove one logical terminal outcome for the same key, explicit retry state, sealed model and verifier IDs, and a consistent result after a second read. |
| Run a native control drill | `docker compose -p relay-control-proof up -d --build --wait`, then the planned integration test | Show a live case, a scoped Flag change, affected and unaffected SDK probes, a real guarded request, reconciliation and rollback. Re-run after restarting workers. |
| Fail safely | `python -m pytest -q tests/test_eval_rollout.py` | Test oversized payload, incompatible model/task, malformed output, invalid proof, timeout, delayed warehouse and native outage. Cases have typed receipt status. Policy routing and experimental attribution follow the declared degraded mode. |
| Approve and resume a CLI job | `python -m pytest -q tests/test_agent_lifecycle.py` | A clean task completes through the approve and cleanup paths. Stale and cross-environment proposals are rejected. A partial write is reconciled by native readback before retry. |
| Verify public and operator routes | `npx playwright test` in the proposed frontend workspace | Multi-task catalog, exact paired case, fixture upload preview, control diff, chart drilldown, shared layout and reduced motion, fresh/offline source labels. |

Run `python -m pytest -q` for the current and new regression suite. Add contract tests around model admission, typed outputs, null or valid zero outputs, concurrent claims, multi-worker scheduling, verifier availability, event reconciliation, per-cohort overrides, rollback and public redaction. Run fresh Compose integration in a separate project and attach a live evidence manifest. Use Playwright for the new desktop and mobile flows, race conditions in edition changes, reduced motion, keyboard operation, reconnect and URL replay navigation. The companion plans define the workload and visual acceptance checks.

## Agent workflow and cost

**Track 2** uses a working release agent. The entry point consumes a release brief, maps it to task/model contracts and an environment, and returns a short plan, evidence and risk preview. The agent drafts changes in disposable or authorized environments, runs health checks, and waits for recorded human approval before scoped native writes. After writing, it verifies with both the CLI and the actual runtime. A durable job can resume from the last completed stage. Cleanup begins with a dependency report and a scoped diff. It can propose a source cleanup PR before a separate native remove/archive action.

**Track 4** ships the whole lifecycle as a portable package. Design an end-to-end `SKILL.md` with what to do, when to fetch each reference, explicit state transitions, approval semantics, failure recipes and resume points. Keep field dictionaries, advanced cases, and CLI command examples in targeted references. Package replayable fixture jobs and small neutral shell/JSON adapters. Use host-native pretool/posttool hooks where supported. Keep the authorization check in the actual mutation wrapper for a host without hooks.

| Hook or capability | Trigger and evidence |
| --- | --- |
| Preflight and pre-write | Check CLI/server compatibility, target, scope, native state, budget and plan hash against approved facts. Emit one compact decision envelope. Reject stale approval and cross-environment or unlisted mutations. |
| Post-write and recovery | Read back native change, run a same-session SDK probe, append timestamped audit data and reconcile partial failures before any retry. |
| Safety and cleanup | Check queue/fallback signal, declared threshold, recent evaluations, protected segments and flag code references. Generate an impact preview. Track unresolved dependencies in handoff. |
| Discover extensions | Use Vercel `find-skills` only for a missing capability. Pin reviewed source revisions and permissions. Load `grill-me` for conflicting release scope and `ponytail` for a complexity review. Use Kaggle MCP for relevant external benchmark discovery and browser tooling for UI proof. Default to CLI v2 for native actions and leave unused plugins and MCP schemas unloaded. |
| Context and budget | Project CLI reads with `--json --jq`, keep raw data in artifacts, and summarize once. Measure model input/output tokens, tool schemas, commands, retries, elapsed time and successes separately. Verify projected fields equal raw evidence. Treat the existing 431 → 144 trace as one fixed reproducible fixture alongside new incident and cleanup fixtures. |

Challenge the agent with stale state, ambiguous targets, delayed warehouse data, a misconfigured strict segment, and a flag still used by a source reference. The demo should show a justified pause and a clean resume. [Flagsmith CLI](https://github.com/Flagsmith/flagsmith-cli) · [Agent Skills specification](https://agentskills.io/specification) · [Vercel find-skills](https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md)

## Deployment decisions and track evidence

Vercel serves the public frontend and redacted evidence with a validated deployment manifest. Keep native Flagsmith, warehouse, role-controlled operator services, the durable scheduler and inference workers on persistent infrastructure. Support a read-only live endpoint and, behind authentication, signed scoped requests to a separately hosted worker. Establish service-level budgets, access and cost before enabling public compute. Publish a static evidence snapshot and timestamp if that service is offline. Obtain any needed access for hosted compute before launching paid work. [Vercel limits](https://vercel.com/docs/limits)

| Track | What to demonstrate |
| --- | --- |
| 1. Test Something Real | Sealed hypothesis, A/A, native keyed assignment, observed conversion and rescue metrics, reconciled scorecard, qualified release or hold. |
| 2. AI Agents and Feature Flags | An agent turns a brief into a 0% draft, explains one actual identity's route, receives approval, and verifies control or rollback. |
| 3. Build on Open Source Flagsmith | One-command reference environment, distinct custom dashboard, reusable task starter, native comparison readbacks and a traffic incident solved through the integration. |
| 4. Flagsmith Agent Skills | Installable skill and live CLI lifecycle exercise, hook rejection and recovery, scoped cleanup, and a reproducible efficiency report. |

Record evidence for Flagsmith usage, impact, creativity and demo clarity. Show why a release team would use the same verifier to compare candidates and protect a production segment. The event scorecard values depth in one experiment. A second task proves scope, and the larger paper matrix supplies research evidence. [Toggle Wars scorecard](https://www.wemakedevs.org/hackathons/flagsmith#judging) · [Resources](https://www.wemakedevs.org/hackathons/flagsmith/resources)

## Handoff and execution

The next implementation session starts with Stage 0. Read the three plans and the prior handoff. Record expected model artifact sources, expected adapter and queue test results, and which currently running jobs exist before changing system state. Save a Markdown handoff at each stage boundary or before context runs low. Include branch/commit, dirty paths, active jobs by non-secret identifier, deployment origin, reusable approvals and their scope, evidence and checks completed, blockers and the next runnable action. Preserve the benchmark, study and demo artifact identifiers the user needs for continuity.
