# Guest List Store Cutover

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guest-list-store-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js 22](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A back-end team is moving wedding guest lists from Firebase to Postgres. If one wedding moves
too early, the caterer gets the wrong headcount. This board tells the team's lead which weddings
can move this week, which repair comes first, who does it, and what to stop.

**Live demo: [guest-list-store-cutover-demo.tanglement.dev](https://guest-list-store-cutover-demo.tanglement.dev)**

All couples, guests and engineers are invented.

![The board with 24 weddings, the day each one can move, and the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-list-store-cutover/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The board says 7 weddings can move today, 11 more by next Monday, and 6 wait. It also says to stop **Event ledger**, which somebody is working on.
2. Open **Marchetti & Cole** and tick **Compare update times**. The guest list is repaired, but the headcount is now 77 instead of 79. Tick **Count headcount from rows** and both match. Close the panel.
3. Press **Move 7 weddings**. Then select **Compare update times** under the fixes and press **Ship selected fixes**. It is refused: it would break Lindqvist & Osei, which matches today. The missing fix is now selected too, so press the button again.
4. Press **Reconnect old phones**, then **Settle Guerrin & Achterberg**. A phone and the website gave different answers for one party. Choose one and press **Send back to Firebase**.
5. Press **Reset sample data** and set Dario's **Free days** to 3. Now 15 more weddings can move by next Monday, not 11.

## What it does

| Part | What it does |
|---|---|
| Answer | How many weddings move now and later, who starts on what, and what to stop |
| Weddings by date | The day each wedding moves, its freeze, its headcount in both stores, and the reason |
| Fixes in the sync worker | Owner, live date and value of each fix, with the SQL it adds |
| Team this week | Free days, knowledge and current work, all editable |
| Rules | Freeze days, old phone window, and pairing where one person holds the knowledge |
| Wedding panel | The changes in the order they arrived, what went wrong, and a trial of any set of fixes |
| Use my own export | The same check on your own JSON |

## Why it is built this way

- **Fixes are replayed, not estimated.** Postgres runs the change queue through the worker's SQL once for each of the 32 combinations of fixes. That is how the board knows that one fix breaks the headcount without another.
- **The plan is searched.** It tries every order of the open fixes and every owner who knows the area. It counts the weddings that can move before their freeze starts. A fix that helps nobody is marked **Stop** or **Skip**.
- **The server checks again.** A move locks the board and tests every wedding once more. When two people press the button together, one moves the weddings and the other is told so.
- **Going back loses nothing.** The list at the time of the move is kept. If one side changed a party, that change is carried over. If both did, the app refuses until a person chooses.

![One wedding with the late change marked and a fix being tried](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-list-store-cutover/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React board and planner] --> A[Fastify API]
  E[JSON export] --> V[Zod checks] --> A
  A --> R[Queue replay in temporary tables]
  A --> D[(Postgres: documents, queue, moved lists)]
  D --> R
  R -->|result for 32 sets of fixes| B
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 19, Vite |
| API | Node.js 22, Fastify, Zod |
| Data | PostgreSQL 17, with the replay in PL/pgSQL (`sql/replay.sql`) |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Docker.

```sh
docker build -t guest-list-store-cutover .
docker run -p 8080:8080 guest-list-store-cutover
```

For the tests, set `DATABASE_URL` to an empty PostgreSQL, then run `npm ci` and `npm test`.

## Technical details

- **Privacy:** an uploaded export lives in temporary tables that are emptied when the check ends. There is no sign-in.
- **Shared sample:** all visitors see the same board. It starts fresh after a restart.
- **Own export:** up to 60 weddings, 3,000 parties and 3,000 events. The Postgres side is worked out by replaying your events through this worker, not read from your database. Moving and shipping work on the sample only.
- **Firebase:** the sample holds Firebase documents as rows in Postgres. There is no connection to a Firebase project.
- **Planning:** free days are taken as the first days of the week. A fix goes live the morning after it is finished.
- **Tests:** each fault, the move, the refusals and the way back are checked against cases worked out by hand.
- **Not included:** deploying the fixes, a live queue, and history of past moves.
