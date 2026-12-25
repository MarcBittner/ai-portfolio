# Event Ingestion and Incident Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://databuddy-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Bun](https://img.shields.io/badge/Bun-000000?logo=bun&logoColor=white)](https://bun.sh/)
[![Elysia](https://img.shields.io/badge/Elysia-7E22CE)](https://elysiajs.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Drizzle](https://img.shields.io/badge/Drizzle-C5F74F?logo=drizzle&logoColor=black)](https://orm.drizzle.team/)

Websites send small events: a page was viewed, a person signed up, an error appeared.
This app collects them without cookies, notices when something is off, and suggests what to do.
It follows an invented app through a bad release.

**Live demo: [databuddy-demo.demo.tanglement.ai](https://databuddy-demo.demo.tanglement.ai)**

The starting events, visitors and releases are invented and generated in code.

![The open incident, with a chart of errors far outside their normal range](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/databuddy-demo/docs/main.webp)

## Try it

1. Press **Reset demo**, because visitors share one data set, then reload the page. **Investigation** shows an open incident. Press **Signups, iOS Safari only**: signups fall to almost zero right after a release.
2. Under **What to do**, press the button that starts with "Apply". It turns the new checkout off for that browser only. Press **Advance demo clock +3 h**. The incident changes to **Resolved**.
3. Open **Ingestion and privacy**. Press **A normal pageview**, then **Send the same event again**. The page shows the answer to each.
4. Press **Run burst**. With room in the test store, the page sends 30,000 events, repeats some on purpose, and shows how many were stored.
5. Open **Query speed** and press **Run the three queries**. The answers match, and the times do not.

## Screens

| Screen | What it does |
|---|---|
| Investigation | Shows the incident, its likely cause and the alert text |
| Ingestion and privacy | Sends good, bad and repeated events, and shows how visitor ids are made |
| Query speed | Runs one question in three ways and shows each query plan |
| Reliability | Shows response times and an error budget |
| How it is built | Draws the parts and explains the trade-offs |

## Why it is built this way

No language model is used. The alert is a text template filled with counted numbers.

- **Groups are compared with their past.** In the incident, the signup rate of all visitors fell from 8.1% to 7.0%, too little to alert, but one browser's rate fell from 8.0% to 0.4%. The past is the same hour on the seven days before, so a quiet weekend can look like a problem. In our run a normal Saturday evening was flagged. An incident opens only if errors or the signup rate across all traffic raise an alert.
- **A repeated event is stored once.** The app remembers event ids for ten minutes. After that, or after a reset, the same id with a new time is stored again.
- **Charts read small hourly tables.** On **Query speed**, such a table gives the same answer as the raw events, from far fewer rows. This works for the questions the tables were built for, and saving events costs extra writes.

![The incident after the fix: resolved, with errors back in their normal range](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/databuddy-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] -->|events| A[Elysia API on Bun]
  A --> C[Request checks]
  C --> Q[Write queue]
  Q --> D[(SQLite: events and hourly tables)]
  D --> I[Investigation: compare, find the group, explain]
  I --> W
  W -->|fix or clock step| F[Flag and demo clock]
  F --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Bun, Elysia |
| Screen | React 19, charts drawn as SVG without a chart library |
| Data | SQLite in memory, partly through Drizzle ORM |
| Tests | `bun test` |

## Run it

Needs Bun.

```bash
bun install
bun run build
bun test
bun run start   # http://localhost:8080
```

## Technical details

- **Data:** 14 days of events are made at each start, about 347,000 rows. The clock stands still until you move it, by at most 48 hours.
- **Cause:** the app names the group with the most missing signups, a release and the most frequent error message on one page. That is a hint, not proof.
- **Rejected events:** events with an unknown type, a bad path or a time older than 24 hours get a reason each. Browser names that match a short bot pattern, and visitors who ask not to be tracked, are dropped.
- **Limits per site:** a burst of 12,000 events, refilled at 4,000 a second or by a reset. A request holds at most 1,000. On the demo site, over that rate the API answers 429 with a time to retry.
- **Privacy:** paths, referrers and error texts are not checked for personal data, so a site must keep personal data out of them. Visitors of the demo can read stored events by id.
- **Reset:** it removes stored events dated from the starting point on, though one still waiting to be written survives. A pageview sent with **A normal pageview** before moving the clock stays until a restart.
- **Simulated:** the alert is not sent anywhere.
- **Not included:** sign-in, a tracking script, a shared cache and storage on disk.
