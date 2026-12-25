# Returns event pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://returns-event-pipeline-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When a shopper sends something back, several systems each see one piece of it: a portal, a
drop-off kiosk, a carrier, a warehouse and a refund job. They repeat themselves, arrive late
and sometimes send nonsense. This app collects their messages, works out where each return is,
and lists the returns that have stopped moving.

**Live demo: [returns-event-pipeline-demo.tanglement.ai](https://returns-event-pipeline-demo.tanglement.ai)**

All returns, places and times are invented.

![Where each event went after the sample feed was loaded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/returns-event-pipeline/docs/main.webp)

## Try it

1. Press **Load the feed**. 400 returns arrive as 2002 events, and each event is counted as applied, duplicate, conflict or rejected.
2. Press **Send the same feed again**. The message says nothing new was applied.
3. Read **Returns that stopped moving**. The table shows the oldest 15 and says how many are stuck in total.
4. Press **Rebuild from the log in reverse order**. The two fingerprints of the state match.
5. At the bottom, press **Send** with the sample text: the kiosk's parcel scan is applied and its refund is rejected.

## What it does

One page with these parts.

| Part | What it shows |
|---|---|
| Run the feed | Load, resend and reset, with totals for the returns |
| Where each event went | Counts for each outcome and the latest rejected or conflicting events with a reason |
| Returns that stopped moving | Four rules and the returns past their limit, each with a next action |
| Roll-ups | Drop-offs and pickup times for each location, and time from drop-off to refund |
| Is the state trustworthy? | The reverse rebuild and an ingest speed test |
| Design review | Scale, reliability, security and testing questions with answers |
| Send your own events | A box for events and a lookup of one return |

A return counts as stuck when too much time has passed and neither the next step nor a later
one has arrived: 48 hours from drop-off to collection, 7 days from collection to receipt, 72
hours from receipt to refund, or 14 days from creation to drop-off.

## Why it is built this way

- **An accepted event is applied once.** The source and the event id form its key: the same content again is a duplicate, and changed content that passes the field checks is kept aside as a conflict. Limit: times are compared to the second, values holding a bar character can hide a change, and the keys are forgotten on restart.
- **Accepted events can arrive in either order.** A return's status is its furthest stage, and each stage keeps its earliest time. Limit: of two events with one key and different content, the first to arrive wins.
- **Each source may send its own kind of event.** A refund sent as a kiosk is rejected. Limit: the source is just a field in the event, and nothing checks who sent it.
- **The limits are data.** Each stuck rule is one entry with a stage, a time limit and a next action. Limit: waiting time is measured against a fixed sample clock, not the real one.

![The returns that stopped moving](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/returns-event-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser or sender] -->|JSON| S[Go HTTP server]
  S --> V[check source and fields]
  V -->|rejected| D[set aside with reason]
  V --> K[key: source and id]
  K -->|conflict| D
  K --> R[(returns and log in memory)]
  R --> Q[stuck rules and roll-ups]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library only, one binary with the page inside |
| Screen | One HTML page with its own script |
| Database | None runs. `sql/schema.sql` and `sql/queries.sql` give a PostgreSQL form |
| Tests | Go tests and an evaluation of a planted feed |

## Run it

Needs Go 1.22 or newer. Run from this folder.

```bash
go test ./...
go run ./cmd/retpipe eval
go run ./cmd/retpipe   # http://localhost:8080
```

## Technical details

- **Sample clock:** it is fixed at 2026-12-14 12:00 UTC. An event dated more than five minutes later is rejected, so a current date from a real clock is refused.
- **Limits:** an unknown field inside an event is refused. The last 500 rejected or conflicting events are kept, and the page shows the latest 40.
- **Storage:** everything is in memory, shared by visitors and lost on restart. The SQL files are not run by the app or its tests.
- **API:** `POST /api/feed`, `POST /api/events`, `GET /api/state`, `GET /api/stuck`, `GET /api/rollups`, `GET /api/dead`, `GET /api/returns/{id}`, `GET /api/replay`, `POST /api/bench`, `GET /api/design`, `POST /api/reset`, `GET /metrics` and `GET /health`.
- **Privacy:** there is no sign-in. Returns are plain ids.
- **Not included:** a queue consumer. Events arrive over HTTP.
- **No AI model** is used.
