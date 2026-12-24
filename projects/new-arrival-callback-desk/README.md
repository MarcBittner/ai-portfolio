# New Arrival Callback Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://new-arrival-callback-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A store gets one coat in size M, and two clients asked for it. This desk tells the sales
associate whom to text, drafts the message, and holds the piece. When a promised piece is sold
anyway, it shows the broken promise and helps to repair it.

**Live demo: [new-arrival-callback-desk-demo.tanglement.dev](https://new-arrival-callback-desk-demo.tanglement.dev)**

The stores, clients, pieces and messages are invented. No real text is sent.

![The list of clients by turn, and a text whose wrong offer and wrong day are marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-arrival-callback-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Ava Lindgren is open under **Text now**. Priya Nair asked for the same coat two days later and stands under **Waiting for a piece**.
2. In the text to Ava, add "20% off" and press **Send and hold the piece**. It is not sent, and the desk names the statement it cannot back up.
3. Press **Write with AI**, then **Send and hold the piece**. The coat is on hold until Friday.
4. Press **The till sells it by mistake**. The headline says the promise is broken. Press **Move one from** Mill Road, then **Send the new day**.
5. Press **Reset sample data** again. Under **Whose turn comes first**, choose **Who buys most**. Now Priya comes before Ava.

## What it does

| Part | What it does |
|---|---|
| Text now | Clients whose turn it is, with the reason |
| Waiting for a piece | Who stands in line, and behind whom |
| Do not text | Replied STOP, bought it already, has an open return, or was texted this week without asking |
| Promise broken | A held piece was sold: move one from the other store, or apologise |
| Stock in the store | Pieces here, promised and at the other store, with buttons for a sale or a delivery |
| Add a client who asked for a piece | Puts your own client in line |
| What happened | How many offers went out, how many led to a sale, and the last 20 steps |

## How the AI is kept honest

- **The model only writes the words.** Whose turn it is comes from rules in `turns.ts`, and the page shows the reason. The model gets the client's first name, the piece, the price, the store, the days and whether they asked. It does not get spending or returns.
- **A text is compared with the store's facts before it goes out.** The check covers price, size, offers, stock counts, days, other pieces and the name in the greeting. It works with patterns, so it can miss a claim put in unusual words, and it does not judge tone.
- **A person's text gets the same check.** Editing the draft does not get around it. The server decides when **Send and hold the piece** is pressed.
- **A failed draft is replaced, and the page says why.** If the model is missing, silent or wrong, the reader gets the house wording with the reason next to it.

![A promised coat was sold: move one from the other store, or send an apology](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-arrival-callback-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| G[Node server]
  G --> D[Desk: one change at a time]
  D --> T[Turns: who, and why]
  D --> W[Wording: draft and check]
  W -->|LLM_GATEWAY_URL| M[Language model]
  D --> P[(PostgreSQL)]
  E[Till and delivery reports] -->|reportStock| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite |
| Server | Node 22, GraphQL with `graphql-yoga` |
| Data | PostgreSQL through `pg`, with plain SQL |
| Tests | Jest, against a real PostgreSQL |

## Run it

Needs Node 22 and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
cd projects/new-arrival-callback-desk
npm ci
npm test
npm run build
npm start   # then open http://localhost:8080
```

## Technical details

- **Stock:** tills and trucks report changes, not totals. Each report has its own id, so a repeat is counted once, in whatever order they arrive.
- **Two associates at once:** sending locks the desk, reads the state again and then decides. A unique index also allows one open promise for each client. A test sends the same text twice at once, ten times.
- **A piece on the way** counts from its arrival, so it is not offered too early.
- **Open debts:** a broken promise, or a new day the client was not told, stays on the list overnight. After an apology the client keeps the place in line.
- **Quiet days:** seven days between texts protect clients who did not ask. Clients who asked get an answer anyway.
- **Data:** each browser gets a desk of its own, in a schema named `callback_desk_` and a number. There are 24 desks. A new visitor takes over the longest unused one, and a restart clears them. A desk holds at most 40 clients. The clock stands still until you press **Jump to closing time tomorrow**.
- **AI settings:** `LLM_GATEWAY_URL` is the address of an OpenAI-compatible service. `LLM_MODEL` and `LLM_API_KEY` are optional. All desks together ask at most 60 times an hour.
- **Not included:** sign-in, real text messages, a till connection and payment. Who likes which piece is a note in the sample data.
