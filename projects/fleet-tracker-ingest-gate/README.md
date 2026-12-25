# Fleet tracker ingest gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fleet-tracker-ingest-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![RabbitMQ](https://img.shields.io/badge/RabbitMQ-FF6600?logo=rabbitmq&logoColor=white)](https://www.rabbitmq.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Machines on building sites carry trackers, and many run old firmware that is slow to
update. A change to the message they should send can silently stop their readings. This
app replays recorded messages against a proposed change, and drills the live pipeline
with bad data, resends, late readings and a failing database.

**Live demo: [fleet-tracker-ingest-gate-demo.tanglement.dev](https://fleet-tracker-ingest-gate-demo.tanglement.dev)**

The fleet and all data are invented.

![A design review blocked because old firmware never sends the new required field](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-tracker-ingest-gate/docs/main.webp)

## Try it

1. Under **Proposal** choose **Make battery_pct required** and press **Run review**. It shows "Blocked: 4 of 10 trackers in the field would be rejected", and the table names firmware 3.8.
2. Choose **Add fuel_pct as an optional field** and run again. It shows "Approved".
3. Press **Reset demo**, then **Send field traffic**. The tiles show 10 readings stored, 2 resends ignored and 1 late reading kept in history only. The **Dead-letter queue** lists one bad message from GR-055.
4. Press **Cut database writes for 6 seconds**. It also sends a new batch. Retries climb, then 13 events join the queue marked "Can replay", and the error budget used goes far past 100%.
5. Wait for "Database healthy." and press **Replay dead letters**. The 13 are processed and the bad messages stay.

## What it does

| Part | What it does |
|---|---|
| Design review | Replays recorded messages against a proposed contract, which you can edit as JSON |
| Send field traffic | One reading per machine, plus two resends, one late reading and one bad message |
| Cut database writes | Makes the handler fail for a short time |
| Replay dead letters | Sends the failed readings through again; messages the contract check rejected stay |
| Dead-letter queue | Lists up to 25 stored failures, newest first, with attempts, kind and reason |
| Equipment | Last known position, engine hours and firmware of the ten machines |
| Reset demo | Purges the queues, empties the tables and reloads one reading per machine; a retry due meanwhile can survive |

## Why it is built this way

- **The review replays messages, so it can name who breaks.** It checks 30 recorded messages against the proposed contract and reports the firmware and tracker count rejected. It also fails a change that drops, retypes or loosens one of seven stored fields. The limit: the recordings come from the ten machines in the code, and `firmware` is not one of the seven, so removing it is approved.
- **A failing reading is retried, then set aside.** The tracker event consumer makes five attempts, 500 ms apart. A message that is not valid JSON or fails the contract skips the retries. The limit: retries cover short faults, and readings from a longer outage wait for a replay.
- **A resend or a late reading does not move a machine back.** The event id is the database key, and the last position changes only for a newer timestamp. The limit: the same reading under a new id is stored again as history.
- **A contract failure is kept out of the reliability figure.** Readings lost to an outage count against the figure until replayed. The limits: a replayed reading's lag is timed from the replay, and a value that passes the contract but that the database refuses is counted as lost.

![The dead-letter queue after a database outage, with failed readings marked for replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fleet-tracker-ingest-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON API| N[Node server]
  N --> R[Design review]
  N -->|publish| Q[(RabbitMQ queue)]
  Q --> C[Consumer]
  C -->|save| P[(PostgreSQL)]
  C -->|failed| T[Retry queue] --> Q
  C -->|gave up| D[Dead-letter queue] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, using the built-in `node:http` |
| Queue | RabbitMQ through `amqplib`, with publisher confirms |
| Data | PostgreSQL through `pg` |
| Screen | One plain HTML page with inline script |
| Tests | `node --import tsx --test` |

## Run it

Use Node 22, a RabbitMQ and an empty PostgreSQL database. Do not point it at data you want to keep.

```bash
export DATABASE_URL=...  AMQP_URL=...
cd projects/fleet-tracker-ingest-gate
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in, and visitors share one pipeline: anyone can send traffic or reset it.
- **Outage:** it is simulated. The handler refuses to write for the set time or until a reset; the database itself stays up.
- **Health:** `GET /health` checks the database and the broker. `GET /metrics` gives Prometheus text: events by outcome, queue depth, ingest lag and error budget used.
- **Data:** messages are generated from the ten machines listed in `src/fleet.ts`. Old firmware 3.8 sends no `battery_pct`, and 4.4 alone sends `fuel_pct`.
- **Tests:** the contract and review rules, plus duplicates, late readings, bad data, outage and replay against a real RabbitMQ and PostgreSQL. Without `DATABASE_URL` and `AMQP_URL` the pipeline tests are skipped.
- **Not included:** a schema registry or real devices.
