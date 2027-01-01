# Vacuum horizon finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vacuum-horizon-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A Postgres table keeps growing. VACUUM runs and removes nothing, because something old
still needs the dead rows. This tool tells the engineer on call who that is, in which order to
release them, what each release costs, and who only looks guilty.

**Live demo: [vacuum-horizon-finder-demo.tanglement.dev](https://vacuum-horizon-finder-demo.tanglement.dev)**

The shop and its data are invented. The Postgres primary and its replica are real and run inside the demo.

![A table with 27,000 dead rows, three holders and three cleared suspects](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vacuum-horizon-finder/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. VACUUM cannot remove 27,000 dead rows from `orders`, and the page names three holders.
2. Under "Looks guilty, is not", press **End it anyway** beside `admin-console`. The cutoff does not move.
3. Press **Cancel query** beside `weekly-report`, which runs on the replica. Then press **Run VACUUM**. It removes 12,000 rows, as predicted.
4. Press **Roll it back** beside `payout-7731`. The tool refuses, because the coordinator recorded a commit. Press **Commit it**.
5. Press **End session** beside `checkout-worker`, then **Run VACUUM**. The last 15,000 rows go.

## What it does

| Part | What it does |
|---|---|
| Transaction IDs, oldest to newest | The cutoff and the suspects, to scale |
| Release these, from the top | Why each holder counts, the cost, the SQL, and the rows it frees in order and on its own |
| Looks guilty, is not | Suspects from the usual checks, and why they do not count |
| Prove it with a real VACUUM | Runs it and sets the prediction beside what Postgres printed |
| Why does the transaction ID age not fall? | Asks the other question. Now a forgotten slot and a session in another database count |
| Check your own database | The same verdict from the output of one read-only query |

## Why it is built this way

- **Who is guilty depends on the question.** For a user table, a reader in another database and the catalog position of a logical slot do not count. For the age of transaction IDs they do. A writer in another database counts for both once a replica sends `hot_standby_feedback`. The limit: temporary tables, which have a cutoff of their own, are left out.
- **The prediction is checked against Postgres.** The lab reads tuple headers with `pageinspect`, counts dead rows by the transaction that deleted them, then compares with the output of `VACUUM (VERBOSE)`. The limit: only a small table can be read whole. A pasted snapshot gets no row counts.
- **A replica is asked, not blamed.** When its slot holds the cutoff, the tool looks for the query on the replica. If there is none, the slot repeats the primary's own open transaction. The limit: it reads one replica's snapshot, and says so when another replica holds the cutoff.
- **A prepared transaction follows its coordinator.** The lab looks up the recorded decision and refuses the other one. The limit: for your own database it can only tell you to look.

![The refusal to roll back a payout that the coordinator has committed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vacuum-horizon-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Go server]
  S --> L[lab: actions and VACUUM]
  S --> H[horizon: the rules]
  L --> H
  L --> P[(Postgres primary)]
  L --> R[(Postgres replica)]
  P -- streaming, slot replica_1 --> R
  R -- hot_standby_feedback --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go with its standard library, one binary |
| Database | PostgreSQL 15 twice: a primary and a streaming replica, through `pgx` |
| Page | HTML, CSS and JavaScript without a framework, embedded in the binary |
| Tests | Go tests: the rules by hand-worked cases, the repair against both servers |
| Container | Docker |

## Run it

Needs Go 1.25 and PostgreSQL server programs, version 15 or newer. Postgres refuses to start as root, so use an ordinary user. Set `PG_BIN` if `initdb` is in an unusual place.

```bash
cd projects/vacuum-horizon-finder
go test ./...
go run .
```

Then open http://localhost:8080. To check a snapshot in a terminal or a scheduled job:

```bash
psql -XAt -d yourdb -f internal/horizon/snapshot.sql | go run . check
```

It exits 1 when something has to be released. Transactions younger than 60 s are listed and left alone. Add `--freeze` for the other question.

## Technical details

- **Privacy:** a pasted snapshot holds names of roles, applications, tables and slots, and no query text. The server does not store it. For a real fleet prefer the command line.
- **Limits:** visitors share one lab. Ages are small because the lab is minutes old. Autovacuum is off in it. Cancelling waits up to a second for the replica's next report.
- **Data:** 40,000 orders, rebuilt at each start.
- **Tests:** `docker build --target check .` runs the repair inside the image's own base.
- **Assumption:** PostgreSQL 14 or newer, and a role with `pg_monitor`. Without the role the tool warns and gives no all clear.
- **Left out:** multixact IDs, tuning of autovacuum, and a Kubernetes operator.
- **Main choice:** two real servers instead of a simulation, so that Postgres can prove the rules wrong. Cost: about 110 MB of memory.
- **At ten times the size:** sample pages instead of reading them all.
