# Stuck database move: retry, roll back or finish

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stuck-database-move-recovery-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Sinatra](https://img.shields.io/badge/Sinatra-000000)](https://sinatrarb.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A hosting platform moves a customer's database to a bigger volume, and the worker dies halfway. The
engineer on call must retry, roll back or finish. The wrong choice deletes data the customer was told is
safe. This app reads what really happened, advises, runs the choice on real PostgreSQL servers and counts
the writes that are left.

**Live demo: [stuck-database-move-recovery-demo.tanglement.dev](https://stuck-database-move-recovery-demo.tanglement.dev)**

The customer and its data are invented.

![The stopped move, the facts and the three ways out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-database-move-recovery/docs/screenshot.png)

## Try it

1. Press **Run the rollback**. After a few seconds **Lost** shows how many confirmed writes are gone, and the database is still down.
2. Press **Run the advised way**. The same kill happens again, the move is finished, and **Lost** is 0.
3. Under **When the worker was killed**, choose "Step 4 done, not written down". The database is now down and the advice turns round: roll back. Press **Run the retry** to see it stop with an error.
4. Press **Tick the checks that are needed**. The count falls from 6 of 14 to 0. Press **Kill the worker at all 14 moments** to measure it.
5. Under **Your own half-finished move**, pick "Someone started the old server again". The advice is to stop.

## What it does

| Part | What it does |
|---|---|
| What is known | The journal's word beside what the servers show, and what waiting costs of a month's uptime |
| Three ways out | A forecast and a button for rollback, retry and the advised way |
| Your runs | Confirmed writes, lost writes and the longest outage of each run |
| The lasting fix | One check per step, and how a retry ends after each kill |
| For the follow-up | A runbook entry and a regression test for the chosen moment |
| Your own half-finished move | Edit or paste facts as JSON and read the advice |

## Why it is built this way

- **The journal is not trusted.** A step is written down as started before it runs, so "started" looks the same whether it happened or not. The advice reads volumes, servers, the address and log positions instead. The limit: it knows this one move of seven steps.
- **Customer writes on the new server close the way back.** Before that, the rules take the way with fewer actions until the customer can write and refuse a copy that is behind. The limit: if both servers may hold writes, or the last copy left was never
  promoted, the app stops and leaves it to a person.
- **The damage is real.** The worker is a process ended with SIGKILL, and starts, stops, copies and promotions are PostgreSQL's own commands. The limit: a volume is a folder and the address is a symbolic link. No cloud is called.
- **Forecasts are checked against real runs.** The same recovery code runs on a machine in memory and on the real one. The tests compare both in 56 real trials. The limit: one kill per trial, at a step's edge.

![A rollback that deleted confirmed writes, with the commands it ran](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-database-move-recovery/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[Sinatra: app.rb]
  A --> V[advice.rb: rules]
  A --> P[predict.rb: machine in memory]
  A --> Q[runner.rb: one trial at a time]
  Q --> W[worker.rb: process that gets killed]
  W --> J[(SQLite journal)]
  W --> O[Old PostgreSQL server]
  W --> N[New PostgreSQL server]
  C[customer.rb: keeps writing] --> O
  C --> N
```

## Stack

| Layer | Choice |
|---|---|
| Service | Ruby 3.3, Sinatra, Puma |
| Databases under test | PostgreSQL 15, streaming replication |
| Journal | SQLite |
| Page | HTML, CSS and JavaScript without a framework |
| Tests | Minitest, with real servers and real kills |
| Container | Docker |

## Run it

Needs Docker.

```bash
cd projects/stuck-database-move-recovery
docker build --target test -t stuck-move-test .
docker run --rm --init stuck-move-test
docker build -t stuck-move .
docker run --rm -p 8080:8080 --memory 256m stuck-move
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in and no cookie. Pasted facts are read in memory and not kept. Finished runs stay in memory until 400 are held or the server restarts.
- **Visitors:** one trial at a time. A full queue says so.
- **Input:** a visitor chooses from fixed lists or sends facts that are checked field by field. Nothing sent is run.
- **Outage figure:** the longest gap between two confirmed writes in the trial. Add the minutes until someone acts. The page shows that cost for a 30-day month.
- **First facts:** recorded from real kills in `data/recorded.json`.
- **Assumption:** the rollback button undoes only steps the journal calls done.
- **Left out:** a worker that stalls and wakes up again, a host that loses power, and two people acting at once.
- **Main choice:** real servers over a simulation alone. Price: seconds per trial.
- **At ten times the size:** one worker host per trial, and the journal in a shared database.
- **Real customer data:** the rules need no customer rows, only PostgreSQL's counters and log positions. Volumes, including leftover ones, hold the data and fall under its deletion duties.
