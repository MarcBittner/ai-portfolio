# Field Product Backlog Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-product-backlog-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

Someone who builds software for maintenance crews hears from users, mission owners, buyers and
security officials, and they all want different things. This app turns those visit notes into
an ordered work list, warns when a promised date will slip, and asks for proof before each step.

**Live demo: [field-product-backlog-desk-demo.tanglement.dev](https://field-product-backlog-desk-demo.tanglement.dev)**

All people, units, quotes and figures are invented.

![Visit notes per step of a shift, above the ordered backlog with its two promised dates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-product-backlog-desk/docs/main.webp)

## Try it

1. Under **Workflow visit: where the end user's shift goes**, press **Use a sample quote**, then **Who said this?**. The app reads it as an end user and shows the words that gave it away. Press **Record it**. The quote joins a step of the shift, and "Tech order page lookup by job card" moves from fifth to third place.
2. Set **Capacity, points a week** to 4. Both promised dates turn to "at risk".
3. Under **Stage gate: concept to iteration**, press the "Move to demo" button. The item is held, because an evaluation run with the network off is missing.
4. Type a result into the **Evidence** box and press the button again. The item moves to demo.
5. Press **Show BACKLOG.md** to see the same list as Markdown text, ready to copy.

## What it does

| Part | What it does |
|---|---|
| Workflow visit | Lists the steps of a shift with their minutes and what was said at each |
| Who said this? | Guesses which of four roles a quote comes from, and lets you correct it |
| Backlog | Orders the items, gives each its weeks and the reason for its place, and checks two promised dates |
| Stage gate | Moves an item one stage at a time, from concept to iteration, and names what is missing |
| Shared view | Shows the backlog as Markdown text on the page |

## Why it is built this way

- **The people who use it are kept apart from the people who pay.** Value comes from the end user's minutes, plus a fixed weight when the mission owner cares. An item only the buyer asked for scores zero and is flagged. The limit: the role is what you confirm, so a wrong role gives a wrong score.
- **Promised work goes first, and a slip is visible.** Items with a date, and whatever they depend on, come before items with a higher score. The limit: the plan assumes the same number of points each week and one item after another.
- **A stage needs its own proof.** A demo needs a run with the network off, and production needs the authorizing official's decision. The limit: the gate checks that something was written, not whether it is true. One letter is enough.
- **The order has a stated reason.** Each row shows the date it serves or its value per point. The same visit gives the same order. The limit: the points and minutes are estimates that someone typed in.

![An item held at the stage gate, with the missing proof named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-product-backlog-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page, holds the board] -->|board| H[Node HTTP server, keeps no state]
  H --> S[Ordering and dates]
  H --> G[Stage gate]
  H --> B[Backlog as Markdown text]
  P -->|quote| H
  H --> R[Role guess by rules]
  R -.->|only if set| L[Local model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, built with Vite |
| Server | Node's own HTTP server, with no web framework |
| Role guess | The rules in `src/roles.ts`, or a local model set with `LOCAL_MODEL_URL` |
| Tests | Node's test runner |

There is no database.

## Run it

Needs Node 22.

```bash
npm ci
npm run build
node --test dist/tests/*
npm run eval    # scores the role guess on 16 quotes
npm start       # http://localhost:8080
```

The tests are started directly because `npm test` hands Node a folder, which current Node 22 refuses.

## Technical details

- **Role guess:** the rules weigh words such as "contract" or "readiness". When two roles are close, the page says it is unsure. The eval fails if one role misses more than one of its four quotes.
- **Local model:** with `LOCAL_MODEL_URL` set, the server asks a model at `/api/generate` and waits up to four seconds. An answer that is not one of the four roles is dropped and the rules decide. As delivered, no model is set.
- **Privacy:** the board lives in the browser tab, and a reload brings the sample back. The server works on what it is sent and does not store it.
- **Limits:** a quote can have 600 characters, a board 60 items, and a request 100,000 bytes.
- **Shared file:** `npm run backlog` writes `BACKLOG.md` from the sample board, and a test compares the two.
- **Tests:** 12 tests cover the order, the dates, the gates, the role guess, the fallback and bad input.
- **Not included:** sign-in, saved data, more than one board, and a link to an issue tracker.
