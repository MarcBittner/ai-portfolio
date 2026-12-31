# Did every reading arrive after a radio break?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://did-every-reading-arrive-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A self-driving yard truck drives out of radio range. Whoever looks after its data needs to know
whether every reading arrived, and arrived only once. This page cuts one truck's link, brings it
back, and counts what the database holds.

**Live demo: [did-every-reading-arrive-demo.tanglement.dev](https://did-every-reading-arrive-demo.tanglement.dev)**

The yard, the eight trucks and all readings are made up.

![Truck counts after a break: complete, or which numbers are missing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/did-every-reading-arrive/docs/screenshot.png)

## Try it

1. Leave **20 min** chosen and press **Cut Truck 7's link**. Truck 7's row ends with 120 missing, and its newest stored reading is 20 minutes old.
2. Press **Bring the link back**. It reads "Complete: every reading is stored, each once." All 1,640 readings of the run are there, and 423 second copies were refused.
3. Under **Now try to break it**, untick **Store each reading once**. Press **Cut the link again**, then **Bring the link back**. Nothing is missing, but 423 extra copies are stored.
4. Tick it again and choose **10 minutes of readings (60)**. Cut and bring back as before. Numbers 61 to 122, taken 06:10:00 to 06:20:10, are lost for good.

## What it does

| Part | What it does |
|---|---|
| Out of range for | A break of 5, 20 or 60 minutes of yard time |
| Table | For each truck: readings made, stored, missing, stored twice, and the age of the newest one |
| Answer box | Complete, or the missing numbers and the times they were taken |
| Store each reading once | Switches the database's unique key on or off |
| Truck memory | Room for 720 or 60 readings not yet confirmed |
| Take the 4-step tour | Says what to press next |
| Reset sample data | Deletes your run and shows the first screen |

## Who runs it this way

- AWS IoT Core documents that a message sent with confirmation is sent "at least one time, and then repeatedly" until confirmed, and that a message might be delivered more than once: https://docs.aws.amazon.com/iot/latest/developerguide/mqtt.html
- A receiver that records what it has already taken is a known pattern: https://microservices.io/patterns/communication-style/idempotent-consumer.html

This demo uses the same rule with its own small protocol. It is not MQTT and not connected to AWS.

## Why it is built this way

- **A truck forgets only what was confirmed.** A reading stays in memory until the database's confirmation arrives. To act like a bad link, every 4th confirmation of each truck is thrown away.
- **The database refuses the copy.** One message is one transaction. The key `(run, truck, seq)` with `ON CONFLICT DO NOTHING` keeps a resent reading out. The confirmation goes out only after the commit.
- **Newest readings go first.** Each message carries the 10 newest unconfirmed readings. The current state is visible after the first message, and old readings fill in behind.
- **The limit is memory, and the page shows it.** A full memory pushes out the oldest reading. That includes a few just after the link returns, until a confirmation frees room.
- **The database is counted, not assumed.** Stored, missing and extra copies are SQL queries over the rows of your run. Only the number made comes from the truck.

![The missing numbers when the truck's memory was too small](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/did-every-reading-arrive/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A -->|commands on stdin| T[Truck program: memory and resend]
  T -->|JSON lines over a socket| S[Store: one transaction per message]
  S --> D[(PostgreSQL)]
  A -->|SQL counts| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Truck | A separate Python process |
| Data | PostgreSQL 15 in the container, through psycopg |
| Tests | pytest against a real PostgreSQL, ruff |
| Container | Docker |

## Run it

Needs Docker. Then open http://localhost:8080.

```bash
cd projects/did-every-reading-arrive
docker build -t did-every-reading-arrive .
docker run --rm -p 8080:8080 did-every-reading-arrive
```

## Technical details

- **Privacy:** no sign-in, no typed text, no personal data. Each run has a random id.
- **Limits:** the server keeps the last 20 runs. An older one answers that it was cleared. Runs are lost on restart.
- **Data:** each truck takes a reading every 10 seconds from 06:00. A reading is only a number and a time.
- **Tests:** 1,000 random breaks check that nothing is lost while memory suffices and nothing is stored twice. They use one truck and call the store directly. Other tests use the socket and the truck process. `pytest` needs `DATABASE_URL` for a database it may wipe.
- **Assumptions:** the truck's memory survives the break, and its numbering never restarts.
- **Left out:** a truck that loses power, a map, and alerts. None changes the counting rule.
- **Main choice:** a unique key in the database, not a list of seen numbers in the app. The key still holds after the app restarts.
- **At ten times the size:** several receivers behind a queue, tables split by time, and old keys dropped with old data.
- **People's data:** none is held. Real truck data that can be tied to a worker would need a legal check first.
