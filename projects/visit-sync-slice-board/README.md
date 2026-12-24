# Visit Sync Slice Board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://visit-sync-slice-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Coordinators at research sites type each visit twice: once in the site calendar, once in the
study record. This board ships the sync between the two in small slices. Each slice gets a target
before release, and its result is measured from the site's own messages.

**Live demo: [visit-sync-slice-board-demo.tanglement.dev](https://visit-sync-slice-board-demo.tanglement.dev)**

All sites, visits and participants are invented.

![The slice board with its totals, the open slice and the visits that do not match](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/visit-sync-slice-board/docs/main.webp)

## Try it

1. Press **Reset sample data**. The second slice, **2. Moves and cancellations follow**, is open. Today 35% of listed visits show the wrong day, and the target is 2% or less.
2. Press **Release to pilot site**. It is refused, because a done check is still open. Tick **The pilot site coordinator has seen it on their own visits** and press it again. The pilot now shows 10%, so **Roll out to all sites** is refused too.
3. Press **Change: order by site version number**. The pilot drops to 0%. Press **Roll out to all sites**, and the total of visits on the wrong day or cancelled goes from 46 to 0.
4. Open **4. Write bookings back into the site calendar**, type a reason in **Why, in one line** and press **Stop**. Then open **Update for leadership** to read the summary.

## What it does

| Part | What it does |
|---|---|
| Totals | Visits missing, wrong or without a warning, and how many site messages arrived |
| Slice cards | The four slices with their stage and, once discovery is done, the promised date |
| Done means | The checks that must be ticked before release |
| Site calendar vs study record | Each visit that differs or falls outside its window |
| Decision log | What was released, changed, kept or stopped |
| Update for leadership | A text summary built from the current results |

## Why it is built this way

- **The target locks at release.** A later request to change it is refused, so the bar cannot move once results are in. The limit: before release you can set a target from 0 to 100, even one that is easy to meet.
- **Results come from the messages, not from a status field.** The server replays the site messages on each read and compares both calendars. The limit: the messages are generated, and the result of the fourth slice is a fixed 1 of 4.
- **The newer version wins, not the later arrival.** After the change, a delayed old message no longer undoes a newer one. The limit: this trusts the version number the site sends.
- **The pilot comes first.** A slice needs its done checks, then the pilot site, then a met target before it reaches the other sites. The limit: people tick the done checks by hand, and the app does not test them.
- **An idea can stop before it is built.** The fourth slice is still a question, and stopping it needs a written reason. The limit: a slice that is already released cannot be stopped in this demo.

![The fourth slice in discovery: one of four sites would allow it, and the target was three](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/visit-sync-slice-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> D[(PostgreSQL: site messages, slices, decisions)]
  D --> R[Replay the messages]
  R --> M[Measure each slice]
  M --> S
  S -->|release, change, keep or stop| G[Release rules]
  G --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18 and TypeScript, bundled with esbuild |
| Server | TypeScript run directly by Node 22, using `node:http` |
| Data | PostgreSQL through `pg` |
| Tests | `node:test`, 6 tests: 4 against the HTTP API, 2 on the rules |

## Run it

Needs Node 22.18 or newer and a PostgreSQL database. The tests reset the data in that database.

```bash
export DATABASE_URL=postgres://user:password@localhost:5432/dbname
npm ci
npm run build:web
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Repeats:** a message that arrives twice is counted once, by its event id. The sample has 255 messages, 15 of them repeats.
- **Why arrival order fails:** some sample visits move twice, and the older move can arrive last.
- **Slice order:** moves need bookings to be released first, and window warnings need moves.
- **Concurrent clicks:** each change runs in a transaction behind one PostgreSQL lock, so two visitors cannot overwrite each other halfway.
- **Data:** 160 visits at four sites, generated from a fixed seed. Visitors share one board, and **Reset sample data** restores it.
- **Replay cost:** replaying the messages on each read is simple and suits this size. A real system would store the result.
- **Tests:** repeated messages, both orderings, the pilot path, the window warning, stopping with a reason, and bad input.
- **Not included:** a connection to a real site calendar, a message queue and sign-in.
