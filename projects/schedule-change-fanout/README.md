# Schedule change fan-out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://schedule-change-fanout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A coach moves or cancels a youth sports game shortly before kickoff. Both teams need to hear
about it once, and a broken notification provider must not hold up the other channels. This app
is the back end for that.

**Live demo: [schedule-change-fanout-demo.tanglement.dev](https://schedule-change-fanout-demo.tanglement.dev)**

The teams, families and messages are invented. Nothing is sent to anyone.

![One delivery row per service, with push waiting to retry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/schedule-change-fanout/docs/main.webp)

## Try it

1. In the kickoff list, the third one, choose `Sat 13:00`, press **Move game**, then **Run workers**. Five services handle the change and 30 messages go to the two teams.
2. Press **Take push provider down**, **Cancel game**, then **Run workers**. Email and text go out. Press **Run workers** three more times and push is marked dead after four attempts.
3. Press **Restore push provider**, **Replay dead letters**, then **Run workers**. The missing push messages are sent.
4. Press **Deliver every event again**, then **Run workers**. The message count stays and duplicates blocked rises.
5. Press **Rain out every field**, then **Run workers**. The remaining games are cancelled together and both teams of each are told.

## What it does

| Part | What it does |
|---|---|
| Change the schedule | Move a game to another field or time, cancel it, or rain out the games left |
| Services | Calendar feed, double booking check, and notices by push, email and text |
| Deliveries | A row per event and service with status, attempts and result, the latest 30 shown |
| Games | The schedule of record beside the calendar feed |
| Latest messages | Who got what, on which channel |

## Why it is built this way

- **The change and its event are saved together.** The game row, the event and the outbox row share one database transaction. The limit: the database is in memory, so a restart loses both.
- **A broken provider delays its own channel.** Each service has its own delivery row, and one that keeps failing is set aside for replay. The limit: the services run one after another in one process.
- **A repeated delivery sends no second message.** A unique key on event and person refuses the duplicate. The limit: a real provider call would need the same protection on its side.
- **An overtaken change is not sent.** A notice checks the game's version first, so a late retry of an older time is dropped. The limit: families then hear the newest change, not the steps between.

![Games beside the calendar feed and the latest messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/schedule-change-fanout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> T[(Games, events and outbox)]
  T --> R[Relay]
  R --> D[(Delivery rows)]
  D --> C[Calendar feed]
  D --> F[Field check]
  D --> N[Push, email and text]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript, run by Node without a build step |
| Server | Node 22 built-in HTTP server |
| Database | SQLite through `node:sqlite` |
| Page | One static HTML file |
| Tests | Node test runner |

## Run it

Needs Node 22.18 or a later Node 22.

```sh
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Data:** 16 teams of 15 members and 8 games. Each browser session gets its own database, and the least recently used is dropped past 100.
- **Retries:** the clock jumps to the next retry that is due, so nothing waits in real time.
- **Limits:** a session stops taking changes once it holds 200 events. Every action except reset refuses a body over 2000 characters.
- **API:** `GET /api/state` and `POST` to `move`, `cancel`, `rainout`, `work`, `provider`, `redeliver`, `replay` and `reset` under `/api`, plus `GET /health`.
- **Tests:** the outbox, repeated delivery, a dead provider and replay, overtaken changes, field conflicts, rejected input, session separation and a full rainout.
- **Not included:** real message providers, a queue between separately deployed services and sign-in.
