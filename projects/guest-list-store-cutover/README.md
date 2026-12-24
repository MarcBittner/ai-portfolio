# Guest List Store Cutover

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guest-list-store-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Postgres 17](https://img.shields.io/badge/Postgres-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A back-end team is moving wedding guest lists from Firebase to Postgres. If one wedding moves
too early, the caterer gets the wrong headcount. This board tells the team's lead which weddings
can move this week, which repair comes first, who does it, and what to stop.

**Live demo: [guest-list-store-cutover-demo.tanglement.dev](https://guest-list-store-cutover-demo.tanglement.dev)**

All couples, guests and engineers are invented.

![The board with 24 weddings, the day each one can move, and the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-list-store-cutover/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The board says 7 weddings can move today, 11 more by next Monday, and 6 wait. It also says to stop **Event ledger**.
2. Open **Marchetti & Cole** and tick **Compare update times**. The guest list is repaired, but the headcount is now 77 instead of 79. Tick **Count headcount from rows** and both match. Press **Close**.
3. Press the green button "Move 7 weddings". Then tick **Compare update times** in the list **Fixes in the sync worker** and press **Ship selected fixes**. It is refused: it would break Lindqvist & Osei, which matches today. The missing fix is now ticked too, so press the button again.
4. Press **Reconnect old phones**, then "Settle Guerrin & Achterberg". A phone and the website gave different answers for one party. Choose the answer that counts and press **Send back to Firebase**.
5. Press **Reset sample data** and set Dario's **Free days** to 3. Now 15 more weddings can move, not 11.

## What it does

| Part | What it does |
|---|---|
| Which weddings can read their guest list from Postgres this week? | How many weddings move, who starts on what, and what to stop |
| Weddings by date | The day each wedding moves, its freeze, both headcounts, and the reason |
| Fixes in the sync worker | Owner, live date and value of each fix, with the SQL of those inside the worker |
| Team this week | Free days, knowledge and current work, open to edit |
| Rules | Freeze days, old phone window, and pairing where one person holds the knowledge |
| How the changes arrived | In each wedding's panel: the changes in order, what went wrong, and a trial of the fixes |
| Use my own export | The same check on your own JSON |

## Why it is built this way

- **Fixes are replayed, not estimated.** Postgres runs the change queue through the worker's SQL once for each of the 32 combinations of fixes. So the board knows that one fix breaks the headcount without another. The worker is this app's own. Yours may fail in other ways.
- **The plan is searched, for one week.** It tries every order of the open fixes and every owner who knows the area. A fix that moves no wedding sooner is marked **Stop** or **Skip**. It does not look past the sixth working day.
- **The server checks again before a move.** It locks the board and tests each wedding once more. If two people press the button together, one moves the weddings and the other is told so. The freeze and phone rules are the ones on that person's screen.
- **Going back keeps the changes of both sides.** The list at the time of the move is kept, so the app sees who changed what. If both sides changed the same party, it refuses until a person chooses. The other answer is dropped.

![One wedding with its late change, and a fix that repairs the list but not the headcount](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-list-store-cutover/docs/detail.png)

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
| API | Node 22, Fastify, Zod |
| Data | Postgres 17, with the replay in PL/pgSQL (`sql/replay.sql`) |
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
- **Shared sample:** visitors see the same board, and it starts fresh after a restart. Your changes to the team and rules stay in your tab until you reload.
- **Own export:** up to 60 weddings, 3,000 parties and 3,000 events. Its Postgres side comes from replaying your events, not from your database. Moving and shipping work on the sample only.
- **Firebase:** the sample keeps its Firebase documents as rows in Postgres. No Firebase project is used.
- **Planning:** free days are taken as the first working days from the date of the export. A fix goes live the morning after it is finished.
- **Tests:** the faults, the move, the refusals and the way back are checked against cases worked out by hand.
- **Not included:** deploying the fixes, a live queue, and history of past moves.
