# Research Lab

Maze Relay compares deployed inference policies and runs reproducible model faceoffs. The completed Toggle Wars A/A and A/B remain archived. New studies use their own multivariate flag, audience trait, immutable schedule and native scorecard. A study follows the same SDK exposure and outbox path as the original release.

| Study | Population | Control | Candidate | Question |
|---|---|---|---|---|
| Iteration budget | 144 seeded 30 × 30 mazes, half short routes and half long routes | Original LoopedWSP | Same checkpoint, at most 128 loops | How much verified completion does a lower compute budget trade for latency? |
| Wall shift | 144 unused Maze-Hard test rows with eight seeded interior openings | Sapient HRM | Original LoopedWSP | Does the advantage persist on a new, deliberately changed input distribution? |

Each study starts with zero enrollment. Operators bind a manifest digest to the review, use 50/50 native bucketing, and collect one real scoring request per synthetic identity. Reports include native counts, calibrated latency and rescue guards, and per-stratum descriptive data. The fixture sets, cutoff and thresholds are recorded before data collection. Short and long route comparisons are descriptive. Individual report publication never changes a serving policy. [Flagsmith experiment setup](https://docs.flagsmith.com/experimentation/create-an-experiment) · [LoopedWSP reference](https://mbzuai-oryx.github.io/LoopedWSP/)

The Arena uses the same board and common wall-clock deadline for two registered adapters. Flagsmith's remote arena rule governs eligibility, allowed model IDs and the public match budget. Its leaderboard ranks coverage on a sealed benchmark edition; model latency is shown independently of the verified solve count. Run Monitor follows production-style dispatch and shadow receipts. A catalog ties studies and benchmark editions to stable evidence links. [Kaggle benchmark documentation](https://www.kaggle.com/docs/benchmarks)

Vercel hosts the judge-facing console, complete archive and interactive receipt replays. An optional separately hosted relay can supply live inference through the same application API. The Torch workers, Flagsmith task processor, database and SQLite ledger require a persistent service. The Docker deployment preserves separate management and runtime credentials. [Vercel limits](https://vercel.com/docs/limits)
