# Renewal charge desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://renewal-charge-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A paid online community charges its members every month. If a reply from the card processor
gets lost, or two servers pick up the same job, a member can be charged twice. This app makes
those faults happen when you ask, shows the damage done by simple code, and runs the same
batch with protection.

**Live demo: [renewal-charge-desk-demo.tanglement.dev](https://renewal-charge-desk-demo.tanglement.dev)**

The communities, members and money are invented, and the card processor is simulated.

![A renewal run with its totals and one member's story](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renewal-charge-desk/docs/main.webp)

## Try it

1. Leave **Naive charging** and the three boxes ticked, then press **Run renewals**. After a few seconds, members charged more than once reads 200 and the ledger does not match the processor.
2. Read the list under the numbers. It follows one member through two lost replies, two accepted charges and repeated webhooks.
3. Choose **Safe charging** and press **Run renewals** again. The same faults now give 200 charges, no double charges and a matching ledger.
4. Untick **Two workers run the batch** and **Webhooks arrive twice**, choose **Naive charging** and run. Lost replies alone still charge 25 members twice.
5. Press **Compare query plans**. It shows the PostgreSQL plan, pages read and time for finding who is due, without the index and with it.

## What it does

One page with two parts.

| Part | What it shows |
|---|---|
| Renewal run | A batch of 200 due members, the faults you pick, six totals and one member's story |
| Why was the renewal run slow? | The query plan with and without one partial index |

A webhook is the processor's notice that a charge went through. The ledger is the app's own
record of money received.

## Why it is built this way

- **A retry reuses the same key.** In safe charging, the key sent to the processor comes from the run and the member, so a second try returns the first charge. Limit: a new run makes new keys and charges the batch again, because the due date is not moved.
- **A database row decides who charges.** A Redis lease lets the second worker skip a member early, and a unique row in PostgreSQL holds the line when Redis is down. Limit: if a worker stops after writing the row and before charging, nothing in that run retries that member.
- **A repeated webhook is applied once.** The event id and the ledger entry are written in one transaction. Limit: the webhooks here are calls inside the program, not network requests.
- **A partial index finds who is due.** It covers active subscriptions in due-date order. Limit: the data is generated, so the measured times say little about another system.

![The query plans with and without the index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renewal-charge-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> W[one or two workers]
  W --> R[(Redis lease)]
  W --> P[simulated processor]
  P --> D[(PostgreSQL)]
  W --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go with `net/http`, pgx and go-redis |
| Data | PostgreSQL 15 and Redis |
| Screen | One HTML page with its own script, no framework |
| Tests | Go tests against a real PostgreSQL and Redis |

## Run it

Needs Go 1.22 or newer and Docker for the two servers. Run from this folder.

```bash
docker run -d --name renewal-pg -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:5432:5432 postgres:15
docker run -d --name renewal-redis -p 127.0.0.1:6379:6379 redis:7
export DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres
export REDIS_URL=redis://127.0.0.1:6379/0
# wait about 15 seconds for PostgreSQL to accept connections
go test ./...
go run .   # http://localhost:8080
```

## Technical details

- **Data:** 200,000 subscriptions are generated on an empty database, and each run keeps its own charges and ledger. Old runs are deleted after 20.
- **Workers:** the two are goroutines in one process that wait for each other before each member, so they overlap on purpose.
- **Lost replies:** every eighth member loses the first reply.
- **Container:** the Dockerfile builds one image that starts PostgreSQL and Redis itself when `DATABASE_URL` and `REDIS_URL` are not set.
- **Tests:** without the two addresses the tests are skipped.
- **Privacy:** there is no sign-in, and visitors share the data.
- **Not included:** a real payment provider, more than one billing period, retries of failed cards and schema migrations.
- **No AI model** is used.
