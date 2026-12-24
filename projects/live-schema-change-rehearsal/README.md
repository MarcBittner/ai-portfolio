# Live Schema Change Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-schema-change-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-.NET_8-512BD4)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)
![Postgres 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)

A new version of an app often changes the database while people are still using the old version. One wrong step can freeze the app, break the old version or quietly lose data. This app runs the change on a real scratch database first, shows who would be hurt, and writes a safer plan.

**Live demo: [live-schema-change-rehearsal-demo.tanglement.dev](https://live-schema-change-rehearsal-demo.tanglement.dev)**

All tables, rows and versions are invented.

![The 4.7 migration, stopped for three reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-schema-change-rehearsal/docs/screenshot.png)

## Try it

1. Open the page. The 4.7 migration was just rehearsed. The answer is no, for 3 reasons. Users would wait about 88 seconds, and up to 90 more if a report is running. Click the first reason to see its locks and the queries that waited.
2. Press **Build safe plan**. The same change becomes 13 smaller steps and passes. The longest wait is 0.1 s, or up to 2 s more behind a running report. 4.6 can come back only before step 11.
3. At step 5, press **Cut here**. The connection is killed before the index is finished. The page shows the INVALID index left behind, that 4.6 kept working, and the recovery.
4. Press **As written**. Under **Release style and production numbers** (closed on a phone), choose **Maintenance window, app stopped**. The plain script is now fine, because nobody is working. Set **Window (min)** to 1 and it no longer fits.
5. Under **Release**, choose **4.7 second try: copy the column in batches**. No query fails and no wait is over the limit, yet the answer is no: what 4.6 writes, 4.7 does not see.

## What it does

| Part | What it does |
|---|---|
| Verdict | Says yes or no, with the longest wait, the running time and the last point where the old version can come back |
| Step table | One row per statement: its lock, its time and what users of each version see |
| Safe plan | Splits the change into steps before the rollout and clean-up after it |
| Cut here | Kills the connection at a step, then cleans up and finishes the script |
| Use my own SQL | Takes your tables, your migration and the queries of both versions |
| Downloads | The plan as two SQL files, before and after the rollout, or as C# migration classes for EF Core |

## Why it is built this way

- **Waiting is observed, not looked up.** While a step holds its locks, a second connection runs the old version's queries with a 20 ms lock timeout. The ones that time out are the ones your users would wait for. Only your queries are tried.
- **A lock counts until COMMIT.** The sample script is one transaction. An instant rename in step 1 therefore blocks people during the index build in step 3.
- **Silent loss is tested.** Each write query of each version runs once, then both versions read. Different answers stop the release. Only reads with the same name in both versions are compared, and the page lists the rest.
- **The way back is tested too.** Step 11 of the plan drops the trigger that keeps both columns equal. 4.6 still runs after it, but would miss what 4.7 writes, so the way back ends there.
- **The plan gets no trust.** It goes through the same rehearsal. A statement it has no pattern for stays as it is, and the rehearsal judges it.

![The safe plan after a cut connection](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-schema-change-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> A[ASP.NET Core API]
  A --> R[Rehearser: plays each step]
  A --> P[Planner: writes the safe plan]
  A --> E[EfMigration: writes C#]
  R --> D[(Scratch PostgreSQL database, dropped after each answer)]
  P --> D
  R --> J[Judge: rules without a database]
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, .NET 8, ASP.NET Core minimal API, Npgsql |
| Database | PostgreSQL 17 |
| Page | Angular, TypeScript |
| Tests | xUnit against a real PostgreSQL, Vitest |

## Run it

Needs Docker.

```bash
docker build -t live-schema-change-rehearsal .
docker run --rm -p 8080:8080 live-schema-change-rehearsal
# open http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in, and nothing you send is stored. Each request gets its own database and drops it afterwards. **Reset sample data** reloads the samples.
- **Isolation:** scripts run as a login without special rights. Reading server files and starting programs is refused. Statement types outside a fixed list are refused.
- **Limits:** one rehearsal at a time, 15 seconds each. Others wait up to 20 seconds and are then told to try again. A request can be 128 KB.
- **Estimates:** seconds are production rows divided by the read and write speeds you enter. They are not measured on your hardware. Row counts, locks, rewrites and batch sizes are read from PostgreSQL.
- **Planner:** it knows column and table renames, required columns, indexes, unique, check and foreign keys, computed defaults, large updates and drops.
- **Tests:** the expected waits were worked out by hand. One test cuts the connection at every step of the safe plan for the 4.7 rename. The C# tests need `DATABASE_URL` for a PostgreSQL superuser.
- **Not included:** replicas, partitioned tables, extensions and real production load.
