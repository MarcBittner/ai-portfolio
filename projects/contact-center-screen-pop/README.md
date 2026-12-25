# Screen pop for a call center, without the wrong customer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contact-center-screen-pop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)
![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1)

When a call rings, the agent's screen should open the caller's account. Phone platforms
resend messages and deliver them out of order, so a screen that believes the last message
can show the wrong customer. This demo shows that fault and fixes it in the database.

**Live demo: [contact-center-screen-pop.demo.tanglement.ai](https://contact-center-screen-pop.demo.tanglement.ai)**

All agents, callers and calls are invented.

![Agent desktops with the wrong calls marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contact-center-screen-pop/docs/main.webp)

## Try it

1. Press **Replay shift: last message wins**. Some desktops turn red. Press a red agent row to open **Screen pop**, with a **Wrong screen** warning.
2. Press **Replay shift: ordered by event time**. The same kind of traffic now leaves 0 of 8 desktops wrong, and a line counts the resends and late messages ignored.
3. Under **Platform messages**, press a row marked duplicate or late to read the raw XML or JSON.
4. Press **Run report** to see the database time and the query plan.
5. Press **Add index**. The plan changes to an index scan and the time drops. **Drop index** puts it back.

## What it does

| Part | What it does |
|---|---|
| Replay shift | Plays one set of messages for eight agents, either way |
| Screen pop | Shows the call and customer details for one agent |
| Platform messages | Lists recent messages with applied, duplicate or late |
| Supervisor report | Reports on the billing queue's recent call history, with and without an index |

## Why it is built this way

- **The database decides what applies.** A message the app can read, for a known extension, goes to one PL/pgSQL function. Rows changed by hand are not covered.
- **Within one call, older news loses.** In ordered mode an older message does not change a newer state, and an ended call stays ended. Among open calls the screen shows the one changed last, so a late message for an older call that never ended can still take the screen.
- **A resend is applied once.** In ordered mode a lock and a lookup on platform and message id mark the second copy as a duplicate, until a replay or restart clears the stored ids. The same news under a new id is treated as a new message.
- **Each platform has its own small adapter.** One reads JSON and one reads XML, and both produce the same event record. A third platform also needs its own route, and the agents table lists the platforms it allows.
- **The report's index carries its columns.** It holds queue and start time, plus outcome and talk time, so PostgreSQL can answer from the index.

![The report answered from the index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contact-center-screen-pop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Genesys-style JSON] --> A[Adapters]
  C[Cisco-style XML] --> A
  A --> F[apply_call_event function]
  F --> D[(PostgreSQL tables)]
  F -->|ended call| H[(Call history)]
  D --> S[Spring Boot API] --> B[Browser page]
  H --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, Spring Boot 3.3, JDBC |
| Data | PostgreSQL 16 with PL/pgSQL |
| Page | One static HTML file |
| Tests | JUnit |

## Run it

Needs JDK 21, Gradle and PostgreSQL 16. Give it an empty database: at each start the app drops and creates its tables. The page is then at http://localhost:8080.

```bash
cd projects/contact-center-screen-pop
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
gradle test bootJar
java -jar build/libs/app.jar
```

`app` is the database name. The Docker image carries its own PostgreSQL.

## Technical details

- **Intake:** `POST /api/events/genesys` and `POST /api/events/cisco` take one message and answer `applied`, `duplicate` or `late`. Many unreadable messages and unknown extensions get 400, but some bad input ends in a server error.
- **Health and metrics:** `GET /health`, and `GET /metrics` in Prometheus text format.
- **Data:** the messages come from a fixed seed and are shaped like Genesys Cloud notifications and Cisco Finesse dialog updates, in a shortened form. The start seeds 250,000 history rows, and replays add more.
- **Privacy:** there is no sign-in. Visitors share one database, and anyone who can reach the page can replay the shift or post messages.
- **Tests:** both adapters, late and repeated messages, shuffled delivery on four threads, and that the index changes the plan.
- **Not included:** real platform connections, audio, live push to the browser and more than one set of agents.
