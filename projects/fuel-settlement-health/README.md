# Fuel card health check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fuel-settlement-health.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D)
![Rails](https://img.shields.io/badge/Rails-D30001)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)
![Sidekiq](https://img.shields.io/badge/Sidekiq-B1003E)

A company that lets truck drivers pay for fuel has to show carriers their purchases quickly
and charge each purchase once. This demo shows a slow list, a double charge and repeating
job failures, measures them, and lets you fix the first two.

**Live demo: [fuel-settlement-health.demo.tanglement.ai](https://fuel-settlement-health.demo.tanglement.ai)**

The carriers, truck stops and amounts are invented. Visitors share one set of data.

![Three health checks with the slow query plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fuel-settlement-health/docs/main.webp)

## Try it

1. Press **Reset demo data** and wait for the button to come back. Three checks read FAIL.
2. Under **1. Carrier statement is slow**, read the plan, which shows a sequential scan. Press **Add the index**. The plan changes to an index scan and the first check reads PASS.
3. Press **Settle 20 with the old job**. When the run finishes, the line reads that 5 purchases were charged twice, with the amount.
4. Press **Settle 20 with the idempotent job**. The same timeouts happen and the jobs are retried, but the line reads 0 charged twice and the second check passes.
5. Read **3. Failures that keep coming back**. Both jobs' timeouts are listed with how often they failed and a note.

## What it does

| Part | What it does |
|---|---|
| Checks | Three budgets: pages read by the statement query, double charges and repeating errors |
| Carrier statement | The query, its measured plan and the index that fixes it |
| Settlement | Settles 20 purchases with a job that can double charge or one that does not |
| Recurring failures | Failed attempts in groups, with a note for the sample errors |

## Why it is built this way

- **The plan is measured, not written down.** PostgreSQL runs `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` each time the page asks for its state. The check counts pages read and sequential scans, since time varies between machines.
- **The index is built with `CONCURRENTLY`.** PostgreSQL then lets other sessions keep writing while it builds.
- **The fixed job charges a retried purchase once.** It writes the ledger row under a unique key and lowers the balance in the same transaction only if the row was new. The limit: the card network is a stand-in, so nothing is sent with that key.
- **Repeating failures share a line.** Each run of digits in a message is replaced with N, then lines are grouped by job, error and message. The notes shown for the sample errors are written in advance.

![The settlement result after the old job](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fuel-settlement-health/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One Rails page] --> C[Health controller]
  C --> Q[Query plan]
  C -->|enqueue| S[Sidekiq jobs, in the web process]
  S --> N[Card network stand-in]
  S --> D[(PostgreSQL)]
  S --> R[(Redis)]
  Q --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails, Puma |
| Jobs | Sidekiq on Redis |
| Database | PostgreSQL, schema in `lib/schema.rb` |
| Tests | Minitest |

## Run it

The commands below use a local Ruby, 3.3 in the live build, and Docker for the two servers.

```sh
docker run -d -p 127.0.0.1:55432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_USER=app postgres:17
docker run -d -p 127.0.0.1:56379:6379 redis:7
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/fuel-settlement-health
export DATABASE_URL=postgres://app@127.0.0.1:55432/app
export REDIS_URL=redis://127.0.0.1:56379/0
bundle install
bundle exec rake test
bundle exec puma -C config/puma.rb config.ru
```

Then open http://localhost:8080. Tests and startup drop and rebuild the tables, so use a database you can lose.

## Technical details

**Data.** Forty carriers and a long history of settled purchases are generated at start, along with pending ones to settle.

**The failures.** The stand-in loses the reply for every fourth purchase on its first try, so 20 purchases give 5 retries. The payout and receipt errors are sample history, and those two jobs are not implemented. The third check therefore stays failed.

**Limits.** Let a settlement finish before you reset. A reset during one can mix the counts of the old and new runs.

**Privacy and safety.** There is no sign-in, so anyone can reset the data. Nothing asks for personal details.

**Tests.** Both jobs under a retry, the query before and after the index, the page and the refusal of an unknown job.

**Not included.** A real card network, Rails migrations and accounts for more than one company.
