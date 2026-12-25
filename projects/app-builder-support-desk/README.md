# App builder support desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://app-builder-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

People build apps by describing them, and an AI agent writes the code. When the app breaks,
they cannot read it. This desk walks a support engineer through finding the fault, fixing it,
answering the user and adding a rule for the agent.

**Live demo: [app-builder-support-desk-demo.tanglement.dev](https://app-builder-support-desk-demo.tanglement.dev)**

The users, apps, data and agent transcripts are invented.

![A data leak ticket with two failed checks and other people's bookings in the table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/app-builder-support-desk/docs/main.webp)

## Try it

1. Open the page. "A client can see everyone's bookings" is selected. Press **Run checks**. Two checks fail, and the table shows other people's appointments.
2. Press **Use suggested fix**, then **Run checks** again. All the checks pass and the table shows only the signed-in client's bookings.
3. Under **Answer the user and teach the agent**, press **Send reply and resolve**. The ticket reads "Resolved", and a new rule appears under **Builder agent system prompt**. No message is sent anywhere.
4. Open "Task list is blank after a rename" and press **Run checks**. You see the SQL error "no such column: done".
5. When the checks have finished, press **Reset desk** to start over.

## What it does

| Part | What it does |
|---|---|
| What the agent did | The request, the agent's steps and its claim that it was done |
| Reproduce and fix | Edit the faulty file, run checks and see the result or the error |
| Answer the user and teach the agent | The root cause, an editable reply and a new rule, once the checks pass |
| Builder agent system prompt | The base instructions plus the rules added when a reply was sent |

## Why it is built this way

- **The data checks run real SQL.** The bookings fix is run as two signed-in users, the revenue fix on two sets of invoices. Limit: a query written to fit can still pass, such as one that types out the expected task titles or picks a name from the user id.
- **A runaway query is stopped.** Visitor SQL runs in a separate process that is killed after three seconds. Limit: only three check requests run at once, and the next one gets "Busy".
- **The styling ticket is read, not run.** It looks for each status followed by its class names written out, as in `paid: "bg-green-100 text-green-800"`. Limit: it reads text, so lines in a comment can pass it.

![The same ticket after the fix, with passing checks and a drafted reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/app-builder-support-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node HTTP server]
  S --> D[(SQLite in memory: each visitor's work)]
  S -->|SQL tickets| P[Child process with a throwaway SQLite database]
  S -->|styling ticket| R[Reads the source text]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Tailwind CSS, built with Vite |
| Server | Node.js `node:http`, no runtime package dependencies |
| Data | SQLite through `node:sqlite` |
| Tests | `node:test` |

## Run it

Use Node.js 22, version 22.13 or newer.

```bash
cd projects/app-builder-support-desk
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the browser keeps a random session id, and ticket work is stored under it in server memory. It is lost on restart. Anyone who has the id can read that work.
- **Query guard:** a query has to begin with SELECT or WITH, after any `--` comment lines. A WITH query that ends in a delete still runs, but only on the throwaway database.
- **Limits:** a submitted file is at most 2,000 characters, and a result shows at most 50 rows.
- **Data:** four tickets, their faulty files, suggested fixes, draft replies and rules are written by hand in `src/server/tickets.ts`.
- **Tests:** each ticket fails before its fix and passes after it. A typed-in user id, a delete, a runaway query and resolving before a passing run are also covered.
- **Not included:** sign-in, a language model, real publishing or email. An added rule changes the prompt on screen and no agent reads it.
