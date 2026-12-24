# Flink Tenant Stream Platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flink-tenant-platform-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 17](https://img.shields.io/badge/Java-17-orange)
![Apache Flink](https://img.shields.io/badge/Apache_Flink-E6526F?logo=apacheflink&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)

Several teams want live numbers from one stream of bids and orders, and none wants to run its
own streaming system. This demo runs a team's job, breaks it on purpose and compares the answer
with a run that did not fail. It also checks a new team's request before it writes any setup code.

**Live demo: [flink-tenant-platform-demo.tanglement.dev](https://flink-tenant-platform-demo.tanglement.dev)**

The teams, shows, bids and orders are invented.

![The failure drill form and the team onboarding form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flink-tenant-stream-platform/docs/main.webp)

## Try it

1. Press **Run failure drill**. The app runs the default drill when it starts, with one clean Flink job and one that fails. With the settings unchanged, the press usually shows that saved result. The page says "Same result as a run with no failure." and shows where the task failed, where it was restored and how many events were read again.
2. Set **Watermark bound (s)** to 1 and run the drill again. More events count as late, and completeness changes to **PAGE**. Set it to 40: no event is late, but freshness changes to **PAGE**.
3. Under **2. Onboard a team**, press **Review request**. The verdict is "blocked", with three reasons: too many slots, slow checkpoints and state that does not expire.
4. Set **Parallelism** to 4, **Checkpoint (s)** to 60 and **State TTL (h)** to 24, then press **Review request**. The verdict is "approved" and the Terraform appears.
5. Untick **keeps state across events**, set **Freshness target (s)** to 3600 and press the button again. The verdict is "not Flink", with advice to use a scheduled query.

A new drill setting can take a minute or two on the small demo server. A repeated setting usually returns the saved result.

## What it does

| Part of the page | What it does |
|---|---|
| Kill a job and check the answer | Runs the drill for one of three teams and shows the service levels |
| Onboard a team | Reviews a request, gives the reasons, and shows Terraform when it passes |
| Prometheus metrics | Drill count, checkpoints, replayed events, recovery time and late events |

## Why it is built this way

- **The failure and the restore are real Flink.** The job throws an error after a checkpoint, and Flink restarts it from that checkpoint. This is one failed task inside one process. A crash of the process itself would lose the checkpoints and results. The default log is rebuilt from a fixed seed.
- **The drill checks the answer, not only the restart.** It compares each window's count, total and top bid, and the set of late events, with the clean run. The log has 3000 events, so this proves the mechanism and says nothing about load.
- **Replayed windows overwrite their row.** The key is the show plus the end of the window. The number of writes changes from one default drill to the next, into the same 48 rows. The rows live in memory here. A store without this kind of write could count twice.
- **Waiting longer has a visible price.** A wider watermark bound loses fewer late events and makes results older. With a bound of 1 second, completeness was 92.47%. The page shows both sides. Late events are counted but not added back to their windows.
- **A request is checked before it gets Terraform.** The checks are fixed rules for slots, checkpoints and state expiry. They do not measure whether the job will fit, and the app does not apply the Terraform.

![A blocked onboarding request with its three reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flink-tenant-stream-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] -->|JSON| A[App: JDK HTTP server]
  A -->|one drill at a time| J[TenantJob on a Flink MiniCluster]
  L[Seeded log source] --> J
  J --> U[Windows, written by key]
  J --> X[Late events]
  U --> V[Slo and comparison with the clean run]
  X --> V
  A --> O[Onboarding rules] --> T[Terraform text]
```

## Stack

| Layer | Choice |
|---|---|
| Stream jobs | Apache Flink 1.20.1 on an in-process MiniCluster |
| Service | Java 17 with its built-in HttpServer, Jackson |
| Page | One static HTML file |
| Setup code | Terraform module for a managed Flink application, its role, logs and alarms |
| Tests | JUnit |

## Run it

Needs JDK 17 and Maven. No other service is needed. The `mvn` line also runs the tests.

```bash
cd projects/flink-tenant-stream-platform
mvn package dependency:copy-dependencies -DincludeScope=runtime
java -cp 'target/app.jar:target/dependency/*' platform.App
```

Then open port 8080 on your machine. Set `PORT` to use another one.

## Technical details

- **Data:** each team's events come from a fixed seed. About 2% are delayed by 8 to 30 seconds. `ReplayableLogSource` stands in for a Kafka partition.
- **Limits:** drills run one at a time and share one cluster, so teams are separate jobs but not separate machines. With five drills waiting or running, a new setting gets status 429. The watermark bound can be 0 to 40 seconds.
- **Restart budget:** each job is set to restart once.
- **Tests:** they run a crashed job against a clean one, compare two watermark bounds, and check the service levels and the onboarding rules.
- **Not included:** Kafka, durable checkpoint storage, a warehouse and sign-in. No cloud account is used.
