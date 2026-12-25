# Moving a data service to a new system, step by step

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://transfers-serving-rollout-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-in_memory-1F4E79)](https://www.h2database.com/)

A team that serves records of cryptocurrency transfers is replacing its old data system. Traffic
should move only after the new answers prove right, and the quarter's work has to fit the
people available. This app shows both.

**Live demo: [transfers-serving-rollout-lab-demo.tanglement.dev](https://transfers-serving-rollout-lab-demo.tanglement.dev)**

The transfers, prices and plans are invented.

![A replay with its gate results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfers-serving-rollout-lab/docs/main.webp)

## Try it

The rollout is shared by its visitors, so press **Reset demo** first.

1. Press **Clean replay**, and the result is PASS. Press **Stale price outage** or **Upstream schema drift**, and it is BLOCKED with the failed gates marked.
2. Press **Clean replay**, then **Advance to next stage** twice. The first moves to the 1% stage; the second is refused until the late and duplicate replay has passed.
3. Press **Late + duplicate deliveries**, then **Advance to next stage** again. Then press **Roll back one stage**.
4. Press **USD by network**. The old and new answers differ, and the page says why.
5. Set **Goal** to **Network promise** and press **Plan the quarter**. The promised week is marked as at risk, with the chain of work behind it.

## What it does

| Part | What it does |
|---|---|
| Portfolio | Shows services against targets; the ingest figures are computed and the others are fixed sample values |
| Replays | Replays generated traffic through the old and new paths and lists the gates |
| Staged rollout | Moves the share of live traffic forward or back one stage |
| Serving query API | Shows old and new answers to a query; the old store has no Arbitrum data |
| Roadmap | Plans a fixed backlog against engineers, weeks and a goal |

## Why it is built this way

- **The new totals are compared with a reference.** The reference is built from the unique transfers at live prices, and the parity gate fails on a mismatch. The limit: both paths run in one process on generated data.
- **A move forward needs passing replays.** The latest run has to pass, and the next stage's named replays must have passed. The limit: the price and schema replays are not on that list, and block while they are the latest run.
- **Going back takes one press and no gate.** From a later stage, a press returns traffic to the stage before and writes a log line. The limit: the stage is a record here, and no real traffic moves.
- **On-call time comes off capacity first.** About 15% is taken away before work is placed, and the result is rounded to one decimal. The limit: backlog items and their sizes are fixed sample values.

![The roadmap with deferred items and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfers-serving-rollout-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[Api]
  D[Data: generated transfers] --> V[Validator: replays and gates]
  A --> V
  V --> R[Rollout stages]
  A --> R
  A --> Q[Platform: queries]
  Q --> H[(H2 in memory)]
  A --> M[Roadmap planner]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Web | Spring Boot 3.3 |
| Database | H2 in memory, through JDBC |
| Page | One static HTML file with no build step |
| Build | Gradle |
| Packaging | Dockerfile |

## Run it

You need a Java 21 JDK and Gradle 8.10. From this folder:

```sh
gradle test
gradle bootRun
```

Then open http://localhost:8080.

## Technical details

- **Data.** `Data.java` generates 12,000 transfers over six networks with a fixed seed.
- **Code.** `Validator.java` runs the replays and gates, `Platform.java` the query store, `Rollout.java` the stages and `Roadmap.java` the planner.
- **State.** The rollout and its log are held in memory. A restart or **Reset demo** clears them.
- **Some gates are fixed values.** The consumer contract and serving cost gates are written as passing; they are not measured.
- **Privacy.** No personal data and no sign-in.
- **Tests.** JUnit tests cover the data, the replays, rollout refusal and rollback, queries and the planner.
- **Not included.** A real message stream, a key-value service and a production database: the replay runs inside the process.
