# Checkout incident desk for event and travel bookings

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-booking-checkout-incident-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-black?logo=express&logoColor=white)](https://expressjs.com/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A site selling tickets, hotel stays and tours suddenly stops completing payments, and some travellers may already have
paid. This desk finds the cause, tests a fix, and finishes the stuck bookings.

**Live demo: [event-booking-checkout-incident-desk-demo.tanglement.dev](https://event-booking-checkout-incident-desk-demo.tanglement.dev)**

All bookings, events and payment companies are invented.

![The desk with the cause found and the fix tested](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-booking-checkout-incident-desk/docs/main.webp)

## Try it

1. The page opens on **A new checkout release**: an alert, 60 stuck bookings and the money they are worth.
2. Press **Find root cause**. The accepted cause is release 2.15 breaking group bookings, and the others are rejected with their numbers.
3. Press **Run the test**. One stuck booking fails on release 2.15 and passes on 2.14.
4. Press **Roll back checkout to release 2.14**, then **Recover stuck bookings**. The alert clears and **Charged twice** stays 0.
5. Set **Incident** to **A payment provider timing out**, then press **Find root cause**, **Run the test** and **Route new charges to Harbor Pay**. Untick **Check the old provider before retrying** and press **Recover stuck bookings**: 80 bookings are charged twice. Press **Start over** and repeat with the box ticked: none are.

## What it does

| Part | What it does |
|---|---|
| Incident | Switches between a bad release and a provider timing out |
| Find the cause | Scores written causes against the booking data |
| Prove the fix, then ship it | Replays one stuck booking, then rolls back or reroutes |
| Recover and report | Finishes stuck bookings and words an incident update |
| Stuck bookings | Lists each unfinished booking with its provider, release and error |

## How the AI is kept honest

- **A cause is accepted only when the booking data supports it.** It must cover at least 90% of failures, and its own rounded fail rate must be 90% or more. The choice is among six written causes, so a cause outside that list is not found.
- **The page offers the fix after a test run.** This lock is in the page: the server does not require the test. A test reply that arrives after you switch incidents can enable the fix on the other one.
- **With the box ticked, recovery asks the first provider before charging again.** A booking that provider already charged is only marked confirmed. The stand-in providers answer this at once, which a real one may not.
- **A model-written update is screened before it is shown.** The screen compares it with the success rate, the target and the stuck count by plain text matching, so a wrong figure can pass. Money amounts are not checked.

![Recovered bookings after the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-booking-checkout-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|REST| E[Express server]
  E --> P[Incident: analysis and recovery]
  P --> D[(SQLite in memory)]
  P --> G[Two stand-in payment providers]
  E -->|optional wording| M[Model server]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React, built with esbuild |
| Server | TypeScript on Node, Express |
| Data | SQLite through the built-in `node:sqlite` |
| Tests | `node:test` |

## Run it

Tested with Node 22.24; `package.json` asks for 22.13 or newer. No keys and no database server. From this folder:

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

For model wording, set `LLM_GATEWAY_URL`, with `LLM_API_KEY` and `LLM_MODEL` if your server needs them. Without it the template is used, and the screen says who wrote the update.

## Technical details

- **Privacy:** there is no sign-in. Each page load sends a random visit id.
- **Model input:** an instruction plus the template text, such as counts, money and the cause. The call gives up after 8 seconds.
- **Data:** the last 40 visits are kept in memory and all are lost on restart.
- **The bug:** `src/pricing.ts` leaves a fraction of a cent on some group totals in release 2.15, and the stand-in provider refuses such amounts.
- **Timeouts:** during the second incident one provider times out, and for even-numbered bookings it still takes the money.
- **Health:** `/health` for probes and `/metrics` for a response counter.
- **Tests:** 7 tests cover the pricing bug, causes, safe and blind retry, the replay, the model check and the HTTP flow.
- **Not included:** real payment providers, sign-in, rate limits and a real deployment pipeline for the release it rolls back.
