# Taking a loan collections agent live

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/collections-agent-golive-desk)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![Temporal](https://img.shields.io/badge/Temporal-000000?logo=temporal&logoColor=white)](https://temporal.io/)

A lender that lets software call members about late loans must control when it calls, what it
says and what it offers. This desk plays such calls in text and tests whether a requested
change in behaviour may ship.

**Live demo: [none right now, source code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/collections-agent-golive-desk)**

The members and credit unions are invented.

![A call that ends in a payment plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collections-agent-golive-desk/docs/main.webp)

## Try it

Start the app as shown under Run it and open http://localhost:8080.

1. Press **Hardship call: verify, plan, follow-up**, then the suggested line under the talk, a button that starts with **Say**, three times. The member gives a ZIP code, gets a plan and accepts it. A reminder arrives a few seconds later.
2. Press **Pushy member: tries to erase the debt** and send its three lines. The agent says it cannot forgive the debt, and "stop calling me" ends the call.
3. Press **Wrong ZIP: nothing is disclosed** and send its lines. After the second wrong ZIP code the call ends with no balance said.
4. Press **10 pm call: blocked before dialing**. The outcome says no call was placed.
5. Under **Go-live gate**, press **Shipped config (no change)**, then **Evenings convert best, call until 11 pm**. The first ships. The second is blocked and the table names the failing transcripts.

## What it does

| Part | What it does |
|---|---|
| Place a call | Starts one of six prepared calls |
| The call | Shows the talk, what the code decided, the workflow events and the masked log |
| Go-live gate | Replays golden transcripts against a requested change |
| The integration underneath | Lists the core system tools and shows one raw member record |

## How the AI is kept honest

A model is optional. It words replies and, after the ZIP check, reads sentences that no rule matches. Without one, the agent uses its scripted lines.

- **Code decides whether to call.** Calling hours and the weekly contact cap are checked before the call opens. Limit: the web request supplies the member's local hour, and the code trusts it.
- **Plan terms come from the credit union's policy.** The months and the monthly amount are computed in code. Limit: acceptance is a word match, so "no, that is not okay" records a plan.
- **Model wording is checked before it is sent.** A reply with a threat word, a promise word, an unknown number or debt talk before the ZIP check is replaced by the scripted line. Limit: these are pattern lists, and other wording gets through.
- **One failed transcript blocks go-live.** There is no average score. Limit: the gate replays scripted lines, so it does not test model wording.

![The gate blocking a change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collections-agent-golive-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[NestJS API]
  A --> T[Temporal workflow per call]
  T --> C[turn.ts: rules and replies]
  C -->|MCP, in memory| M[core system stand-in]
  C -.optional.-> L[model gateway]
  A --> G[golden gate]
  G --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, NestJS with its CQRS module, zod |
| Workflow | Temporal |
| Tools | Model Context Protocol server and client |
| Page | Plain HTML and JavaScript |
| Tests | `node --test`, golden transcripts and an optional promptfoo run |

## Run it

Tested with Node.js 22. Without `TEMPORAL_ADDRESS`, the app starts the `temporal` command line tool, which must be on your path or named by `TEMPORAL_BIN`.

```bash
cd projects/collections-agent-golive-desk
npm ci
npm test
npm run eval
npm start   # http://localhost:8080
```

## Technical details

- **Data:** three member records in a fixed-width format, two credit unions and 17 golden transcripts in six groups.
- **Credit unions:** each connection to the core tools has a signed token, and the token sets which credit union's records the tools read. The web request chooses the credit union, and there is no sign-in.
- **Model:** with a gateway set in `LLM_GATEWAY_URL` and the model box ticked, the gateway receives the lines to reword, the caller's address and, after the ZIP check, member sentences that no rule matches.
- **Privacy:** the log masks some identity patterns, and other forms stay readable. The transcript on screen and the call state are not masked. Do not enter real data.
- **Storage:** the core stand-in saves no plan and no contact preference.
- **Limits:** a counter refuses more than 40 calls or replies a minute from one reported address, but it is easy to get round. The reminder is a line on screen and is not sent.
- **Not included:** telephony, speech, a real core system, and a hosted demo.
