# Release proof and portability

**Goal.** Finish the repeatable release workflows and publish evidence that an independent reviewer can verify.

Keep the existing benchmark contracts, native approval digests and durable workers. Add narrowly scoped public and operator surfaces that exercise those contracts. Report supplemental work separately from the submitted film.

| Pass | Work | Exit evidence |
|---|---|---|
| 1 | Check live native state, start the private Kaggle portability run and add Flagsmith-gated Task Studio submissions | Independent native readback, cloud notebook run receipt, private edition isolation, queue backpressure and worker completion |
| 2 | Package a portable CLI workflow and prove operation in a separate local environment | Scoped target, fresh review, stale review rejection, applied readback and a documented cleanup path |
| 3 | Extend measured model comparisons, test the deployment paths and reconcile completed traffic | Case-level results, observed versus missing prerequisites, public links and independent per-track scores |

Reassess each pass against the four published criteria. Treat each 40-point score as an internal review score. Use native experiment data and observed notebook outputs as evidence. Keep operator and participant credentials out of public artifacts.

## Verified status

- Banking77 native IDs 6 and 7 each reconciled 200 unique simulated requests and were closed at control. The A/A passed and the A/B held the baseline. The reconciled result measured −2.96 percentage points for character centroid. [Banking77 decision](../../evidence/banking77-native-release.json)
- Both private Kaggle cloud modes completed. Each returned 48 verified receipts on 24 shared cases. [Cloud verification](../../evidence/kaggle-cloud-verification.json)
- A fresh Compose project `relay-judgeproof` served the Studio probe on loopback port 8977. Native Flagsmith turned admission on and off, the PostgreSQL worker verified both jobs, and ownership checks rejected another participant. [Studio proof](../../evidence/studio-self-hosted-proof.json)
- The standalone CLI skill used a disposable Git consumer and the fresh Flagsmith project for a four-step draft, activate, rollback, archive lifecycle. It denied stale review digests and checked the consumer source before archive. [Portable proof](../../evidence/portable-lifecycle-proof.json)
- Two real read-only Codex CLI turns using the supplied skill text recovered the same ten Banking77 decision facts, with 789 fewer input tokens in the compact condition. The write-enabled lifecycle is covered separately by the portable run. [Agent review proof](../../evidence/agent-release-review.json)
- Five additional compact model configurations were qualified jointly with the original checkpoint on six pinned Maze-Hard cases. Each passed all six. The full multi-model test split, training sweeps and later paper tasks are still tracked in the research matrix. [Compact pilot](../../evidence/maze-weight-efficiency.json)
- The seeded size probe verified 6/6 at 30 and 6/6 at 60 with a 25-second budget. All six 100×100 cases hit that budget. [Scale evidence](../../evidence/maze-scale-expanded.json)
- The first CLRS-Text pilot replayed 24 receipts over 12 LCS cases. The original loop schedule matched 12 and the three-loop cap matched two. The scope is the final LCS matrix for lengths 12 and 15. [CLRS receipts](../../web/data/eval/clrs-text-lcs.json)
- Full reconciliation of experiment 5 covered 24 simulated identities and all 24 registered windows. The study closed at control after Flagsmith reported arm counts without posterior estimates. [Paced closeout](../../evidence/paper-traffic-summary.json)
- The HTTPS gateway configuration validated in Caddy. A hosted inference endpoint depends on a persistent Docker host and DNS. The Vercel workspace continues to serve the released public evidence.

## Independent rubric review

The judging agent used the organizer's four categories and assigned up to ten points to each. These are independent review scores for the evolving repository. The submitted video remained fixed throughout the implementation. The organizer's treatment of post-submission material is unverified. [Organizer scorecard](https://www.wemakedevs.org/hackathons/flagsmith#judging) · [Official rules](https://www.wemakedevs.org/hackathons/flagsmith/rules)

| Track | Baseline | Pass 1 | Pass 2 | Pass 3 | Pass 3 breakdown |
|---|---:|---:|---:|---:|---|
| 1. Test Something Real | 37 | 37.5 | 38 | **38.5** | Flagsmith 10 · Impact 9.5 · Creativity 10 · Demo 9 |
| 2. AI Agents and Feature Flags | 32.5 | 32.5 | 34 | **34.5** | Flagsmith 10 · Impact 8.5 · Creativity 9 · Demo 7 |
| 3. Build on Open Source Flagsmith | 33.5 | 35.5 | 36 | **36** | Flagsmith 10 · Impact 9.5 · Creativity 9.5 · Demo 7 |
| 4. Flagsmith Agent Skills | 34 | 34 | 36 | **36.5** | Flagsmith 10 · Impact 9.5 · Creativity 9.5 · Demo 7.5 |

The judge cited representative same-hardware traffic for Track 1, a live prompted agent run with a matched manual time baseline for Track 2, independent replay of the deployment on a remote host for Track 3, and repeated full-turn measurement through discovered skill execution for Track 4. The film scores remained unchanged.
