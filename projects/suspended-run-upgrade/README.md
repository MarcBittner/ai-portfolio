# Suspended Run Upgrade

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://suspended-run-upgrade-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

You want to ship a new version of an agent workflow. A dozen runs of the old one are suspended, waiting for a person's yes or for a date.
This console replays each suspended run against the new version before anything ships. It says which runs can move, which need a new yes, and which have to finish on the old version.
Then it moves them. If the worker dies halfway, a new one finishes the move.

**Live demo: [suspended-run-upgrade-demo.tanglement.dev](https://suspended-run-upgrade-demo.tanglement.dev)**

Orders, creators, brands and money are invented.

![Twelve suspended runs sorted into ask again, finish on the old version and move as they are](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/suspended-run-upgrade/docs/screenshot.png)

## Try it

1. Read the top. Version 3 pays creators the rate they claim in their message. Version 4 looks the rate up in the contract. Of 12 suspended runs, 6 can move, 4 must be asked again and 2 already paid the old amount.
2. Press **Ship it, and kill the worker halfway**. A real process is killed right after it held a payout and before it wrote that down.
3. Press **Start a new worker**. It finishes the rest. In the table **What went out**, that one hold was sent twice and done once.
4. Choose the run for order A-7148 and press **Press yes in the old message**. Finance had agreed to $944, version 4 would pay $472, so the old yes is refused. Then press **Say yes to** pay $472.
5. Edit the text of the next version and press **Check the suspended runs**. Or start your own run under **Send an event**.

## Screens

| Part | What it shows |
|---|---|
| Reset sample data | The start: one strip per run: what is kept, read again, new, asked again, or in conflict |
| Say yes to | The card the person said yes to beside the card of the new version, and the journal |
| Check the suspended runs | The next version as YAML, with line numbers for mistakes |
| Send event | A Slack, Linear or HTTP event that a declared trigger turns into a run |

## How the AI is kept honest

An agent may act outside only on a yes that still fits, and its model only reads.

- **A yes belongs to what was shown.** The stored yes holds the card and the outside actions it lets through, up to the next question. If the new version changes either, the yes no longer counts.
- **What is done stays done.** If a payment went out and the new version would pay another amount, the run finishes on the version that paid. The author can overrule this per step.
- **The move does what was checked.** The outcome of the check is stored and carried out as it is. A run answered before the worker reaches it stays on its version and is reported. A run whose outside action may be out already takes no answer until its move is finished.
- **A crash costs a repeated call, not a repeated payment.** Each run moves in one database transaction, and each outside call carries a key made of the run, the tool and its values.
- **The model only finds a number.** One step finds the rate a creator asks for in a message. A model's answer counts only with a quote that is in the message and holds the number. Otherwise plain rules read it, and the run says which of the two did.

![After the move: the old yes to $944 is refused, and the new question asks for $472](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/suspended-run-upgrade/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  E[Slack, Linear or HTTP event] --> T[Triggers]
  T --> R[Engine: one step, one transaction]
  R --> J[(Journal, questions, runs)]
  N[Next version in YAML] --> C[Check: replay the journal]
  J --> C
  C --> P[(Stored outcome per run)]
  P --> W[Worker process]
  W --> J
  R --> O[Outside services, by key]
  W --> O
```

## Stack

| Part | Choice |
|---|---|
| API | TypeScript, NestJS, Node.js |
| Data | PostgreSQL, plain SQL |
| Console | React, Vite |
| Worker | A separate Node.js process per move |
| Tests | Vitest against a real PostgreSQL |

## Run it

```bash
docker build -t suspended-run-upgrade .
docker run --rm -p 8080:8080 suspended-run-upgrade
```

Open http://localhost:8080. For the tests, point `DATABASE_URL` to an empty PostgreSQL database, then run `npm ci && npm run build && npm test`.

## Technical details

- `server/compare.ts` holds the rule. It has no database and no clock, and `test/compare.test.ts` tests it with cases worked out by hand.
- `LLM_GATEWAY_URL` connects a model that speaks the usual chat completions format. Tokens are counted per run. `LLM_API_KEY` and `LLM_MODEL` are optional.
- The container starts its own empty PostgreSQL. `DATABASE_URL` points to another server.
- Each browser has its own data and keeps a backup. If the server restarts empty, the next press puts the work back.
- The outside services are stand-ins inside the same database, with their own transactions. A real service has to accept such a key too. Without one, a crash at the wrong moment can act twice.
- Workflows are a list of steps with conditions. There are no loops, no parallel branches and no sign-in.
