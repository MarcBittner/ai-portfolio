# Live Model Change Rollout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-model-change-rollout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![ClickHouse](https://img.shields.io/badge/ClickHouse-FFCC01?logo=clickhouse&logoColor=black)](https://clickhouse.com/)

A developer edits two lines of a TypeScript data model. Behind it is a table full of rows that
billing depends on, and new events keep arriving. This app says what the edit would do to those
rows. Then it carries the edit out and accounts for each event, even if the database is killed halfway.

**Live demo: [live-model-change-rollout-demo.tanglement.dev](https://live-model-change-rollout-demo.tanglement.dev)**

The table, the accounts and the events are invented. The ClickHouse server is real, and so are the kills.

![A model change that needs a rebuild and a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-model-change-rollout/docs/screenshot.png)

## Try it

1. The page opens on **Sort by account, units as a number**. It shows that the plain diff would delete the whole table, about 240,000 rows, and that 97 rows hold values that are not numbers, such as `n/a` and `1,024`. Choose **Set the rows aside**.
2. Under **Break it on purpose**, pick **kill ClickHouse during the copy** and press **Roll out**. The rollout stops halfway.
3. Press **Resume from the journal**. Finished partitions are kept, the broken one is marked *copied again*.
4. Read the result: events stored equal rows in the table plus rows set aside, with 0 missing and 0 doubled. **Show rows set aside** lists the newest ones with the reason.
5. Press **Rename event to kind**. The app refuses, because a rollup reads that column and new inserts would fail.

Edit the model, or paste your own and press **Make this the live table**.

## What it does

| Part | What it does |
|---|---|
| Rows and events | In the table, sent, waiting in the buffer, set aside, missing and doubled |
| Proposed model | An editor for the TypeScript model, with changed lines marked and errors by line |
| Plan | In place, rebuild or refused, with the reason, the open questions and the SQL |
| Rollout | Each step and partition as it happens, **Abandon**, and the journal |

## Why it is built this way

- **The plan reads the live table, as it is at that moment.** It counts the values that would not fit. It also catches what ClickHouse changes without an error, such as `300` stored as `44` in a smaller type, or 30 February turned into 2 March.
- **It asks where a diff cannot know, and it can only ask about lookalikes.** A renamed column looks like one dropped and one added. If the new one has the same type or the same place, the app asks.
- **Old and new rows are split at one moment, and writes wait for it.** They stay in a buffer while two views and a hard-linked snapshot are made. After that, an insert reaches both tables.
- **A half copy stays in staging, unless a kill cuts the move itself.** Each partition is copied, counted, merged and then moved. After a crash, row counts show which moves went through. If they do not add up, the copy starts again.
- **A swap needs matching rows, and the fingerprint is a hash.** Row counts and a sum of row hashes must agree for each partition. Rows that arrive after that check are only counted. Pick **lose one row of the copy** to see the swap stopped.

![A killed database and what the journal kept](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-model-change-rollout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Axum API]
  A --> P[Model parser and plan rules]
  P -->|questions about the rows| C[(ClickHouse)]
  A --> W[Rollout worker]
  W -->|staging, check, swap| C
  W <-->|journal table| C
  F[Event feed with write gate] --> C
  W -->|holds writes| F
  S[Supervisor] -->|starts, kills, restarts| C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Rust, Tokio, Axum, Reqwest |
| Model parser | oxc, which reads real TypeScript |
| Database | ClickHouse, `clickhouse-server:24.8.14.39`, in the same container |
| Page | TypeScript, React 19, Vite |
| Tests | cargo test against a real ClickHouse, Vitest |

## Run it

Needs Docker.

```bash
docker build -t live-model-change-rollout .
docker run -p 8080:8080 live-model-change-rollout
```

The tests need Rust, Node 22 and a ClickHouse binary:

```bash
CLICKHOUSE_BIN=/path/to/clickhouse cargo test --release
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** no sign-in. Each browser gets its own database, up to five at a time. An idle one makes room for a new visitor, and a restart clears them. A kill pauses the shared server for other visitors too.
- **Missing and doubled:** the feed numbers its events, and the page counts the distinct ids. During a rollout, or in a model without `id: UInt64`, it can only compare row counts.
- **Tests:** 18 run against a real ClickHouse, most of them rollouts with events arriving. Some kill the server at the split, during moves and at the swap, then count the events. A power cut was not tested.
- **Retries:** after a crash, two events alike in each column count as one.
- **Limits:** one table, the MergeTree engine, one node, and the column types the editor lists in its error message. The rollup is fixed. The copy is held to 60,000 rows a second.
- **Not included:** replicated clusters, other engines, time-to-live rules, and a one-press way back. The old table stays as a copy until the next rollout.
