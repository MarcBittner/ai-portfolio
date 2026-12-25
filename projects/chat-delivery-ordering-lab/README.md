# Chat delivery lab: ordering, unread counts and safe retries

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://chat-delivery-ordering-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PGlite](https://img.shields.io/badge/PGlite-336791)](https://pglite.dev/)

A message sent once shows up twice. A reply lands above the question. This app shows such chat
faults on a backend without protection, and the same run with the faults stopped.

**Live demo: [chat-delivery-ordering-lab.demo.tanglement.ai](https://chat-delivery-ordering-lab.demo.tanglement.ai)**

The two members and their messages are invented.

![The same conversation through a naive backend and a guarded one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chat-delivery-ordering-lab/docs/main.webp)

## Try it

1. The page opens on **Everything at once** and runs it. Compare **Naive backend: Theo's phone** with **Guarded backend: Theo's phone**. The left one fails five checks and the right one passes them.
2. Open **What happened, step by step** under each phone to compare.
3. Pick **A phone has the wrong time** from the list. The naive side now fails the order check and the push check.
4. Under **Triage a member complaint**, keep the first complaint (a message sent twice) and press **Triage**. A suspect is named, and the card says whether this run shows that fault.
5. Press **Run EXPLAIN ANALYZE** to see the plans for one page of history out of 60,000 messages, without and with an index. The first result is reused.

## What it does

| Part | What it does |
|---|---|
| Scenario list | Picks which network faults to play |
| Two phones | Send the same eight messages through both backends and mark five checks PASS or FAIL |
| Triage | Names a likely cause for a complaint, then checks it against the naive run |
| EXPLAIN ANALYZE | Shows the Postgres plan and timing without and with a composite index |
| Start-up check | Runs 40 random fault mixes through both backends and shows how many runs broke |

The guarded backend does this:

- A retried send returns the first message, matched on conversation, sender and client message id.
- The server numbers messages per conversation and the screen sorts by that number, not by phone clocks.
- After each send, the simulated phone asks for the messages it is missing after its last unbroken number.
- The read position keeps the higher of the old and new values.

## How the AI is kept honest

- **The model only picks a suspect.** Its reply is searched for one of five words, and the first one found is used. A reply the gateway marks as offline is skipped. Limit: a reply such as "not once, order" counts as "once".
- **The evidence comes from the run.** Code looks up the check that matches the suspect in a naive run of the chosen scenario, and says whether it failed. Limit: it shows the fault happens in this simulation, not that it caused a real member's complaint.
- **Keyword rules stand in when there is no usable model reply.** With no model address, the model box unticked, an HTTP error, no answer, a reply marked offline or one without those words, the rules answer, and the card says so. Limit: the rules answer "complete" for wording they do not know.
- **A disagreement is flagged.** When the model and the keyword rules name different causes, the card asks for a person to check. Limit: when both are wrong in the same way, there is no warning.

![A complaint triaged against the run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chat-delivery-ordering-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[server.ts on node:http]
  S -->|at start| V[evaluate.ts] --> M
  S --> M[sim.ts: faults and checks]
  M --> C[chat.ts] --> D[(PGlite)]
  S --> T[triage.ts] -.optional.-> G[model gateway]
  T --> K[keyword rules]
  S --> Q[queryplan.ts] --> E[(second PGlite)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node.js, `node:http`, one HTML page |
| Data | PGlite, held in memory |
| AI | model gateway (chat completions format), with keyword rules as the fallback |
| Tests | `node --test` and `tsc --noEmit` |

## Run it

Needs Node.js 22.18 or later.

```bash
cd projects/chat-delivery-ordering-lab
npm ci
npm run typecheck
npm test
npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`. The request carries no API key and no model name, so point it at a gateway that needs neither.

## Technical details

- **Privacy:** there is no sign-in. With `LLM_GATEWAY_URL` set and the model switched on, the complaint text is sent there.
- **Limits on input:** `/api/run` and `/api/triage` turn away bodies over 4096 bytes, and complaint text is cut to 300 characters.
- **Sharing:** visitors share one in-memory database, so runs are queued.
- **Data:** a fixed script of eight messages. A scenario on the page gives the same run each time.
- **Checks:** `npm run eval` runs 200 fault mixes and fails if a guarded run breaks a check, or if a check does not fail once without the guards.
- **Not included:** the network, phones and push service are simulated in one process. There is no WebSocket layer, no fan-out across servers and no group chat. PGlite runs one query at a time, so this does not show behaviour under real concurrent load.
