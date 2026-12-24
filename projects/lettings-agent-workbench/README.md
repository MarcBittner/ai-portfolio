# Lettings agent workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lettings-agent-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A lettings office gets repair reports, rental offers and renewal replies as free text all day.
This app reads each message, handles the plain ones, and holds the risky ones for a person. It
also scores a new version of the agent on test messages before it is used.

**Live demo: [lettings-agent-workbench-demo.tanglement.dev](https://lettings-agent-workbench-demo.tanglement.dev)**

The properties, tenants and messages are invented.

![A repair message, the steps the agent took and the tool call it made](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lettings-agent-workbench/docs/main.webp)

## Try it

1. Press **Run** on the first repair message, about a broken radiator. It is done automatically: a heating contractor, marked urgent.
2. Pick `I can smell gas near the cooker.` and press **Run**. The safety stop holds it for a person, and no model is asked.
3. Change the workflow to `Tenant find: offer check`, pick the £900 offer and press **Run**. It is below the asking rent, so it waits.
4. Press **Approve** next to it. The message to the landlord appears under **Tool calls sent**.
5. Pick `v2-no-safety-stop` and press **Run evaluation**. It is blocked. Pick `v1` and run again: it can ship.

## What it does

| Part | What it does |
|---|---|
| Run a message | Three workflows with sample messages, and a trace of each step: who did it, how long it took, what came out |
| Waiting for a person | Held messages, the reason, and buttons to approve or reject, with an optional correction |
| Tool calls sent | The contractor bookings and landlord messages the agent recorded |
| Evaluate before shipping | Four versions of the agent, each scored on the same labelled messages |

## How the AI is kept honest

- **The model reads, and code decides.** It fills in fixed fields such as trade, rent and income, and an answer in the wrong shape is thrown away. The figures still come from the model: a stand-in that misread a low offer as a full one got it through, so offers need a second look.
- **Danger words go to a person before a model is asked.** Phrases such as a gas smell, smoke, sparking and on fire are on the list for repairs. It is a list of phrases: "odd eggy odour" is not on it, and with a stand-in model that called it routine, it was handled without a person.
- **The model can raise urgency but not lower it.** Code sets a floor from the words in the message. Words outside the list set no floor.
- **Emergencies and unusual offers wait for approval.** The action is stored once per run, so a second click sends nothing more. Choosing a different outcome saves a correction, but approving still sends the original action.
- **A version ships only if it passes the labelled messages.** It needs no unsafe automatic action and at least 90% correct. The score uses the keyword reader, not the live model, so it says nothing about how well a model reads.

![An evaluation that blocks a version with the safety stop removed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lettings-agent-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Message] --> S[Safety stop]
  S -->|danger| H[Person]
  S --> M[Model or keyword reader]
  M -->|fixed fields| D[Rules decide]
  D -->|risky| H
  D -->|plain| T[Recorded tool call]
  H -->|approve| T
  D --> P[(PostgreSQL: runs, steps, outbox)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node 22, no framework |
| Data | PostgreSQL through `pg`, or embedded `pglite` when `DATABASE_URL` is not set |
| AI | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Tests | `node --test`, and a script that scores the labelled messages |

## Run it

Needs Node 22.18 or later. No database and no key. The page opens on port 8080.

```bash
npm ci
npm test
npm run eval
npm start
```

## Technical details

- **Privacy:** with **read with a live model** ticked, the message and short property notes go to the gateway. If `LLM_GATEWAY_URL` is not set, a default address in `src/reader.ts` is used, so untick the box or set your own.
- **Fallback:** after two failed tries the keyword reader takes over, and the page says so.
- **Shared state:** the queue and the tool calls are shared by visitors. Corrections count only for the browser session that made them. The last 200 runs are kept.
- **Context:** at most 160 characters of property history go to the model.
- **Tests:** 8 tests cover the safety stop, bad model answers, approval, the urgency floor and the evaluation.
- **Not included:** sign-in, real bookings and real email. Tool calls are only written to a table.
