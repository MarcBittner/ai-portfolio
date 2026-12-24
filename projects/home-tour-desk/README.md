# Home Tour Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://home-tour-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express 5](https://img.shields.io/badge/Express-5-000000?logo=express&logoColor=white)](https://expressjs.com/)

People looking for a home want to know what each one costs per month, then see it. Two buyers
can want the same hour, and the calendar that agents use can stop answering. This app searches
homes by monthly cost, books tours, and shows the team what is going wrong.

**Live demo: [home-tour-desk-demo.tanglement.dev](https://home-tour-desk-demo.tanglement.dev)**

All homes, agents and prices are invented. The agent calendar is a stand-in inside the app.

![Homes listed by monthly cost, with the booking panel for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-tour-desk/docs/homes.webp)

## Try it

1. On **Find a home**, press **Search in plain English**. The filters fill in from the sentence, a line says whether a language model or built-in rules read it, and the list shows rentals.
2. Press **Tour** on a home, press a time, then **Book tour**. A tour number appears. Press **Book tour** again: it says "Already booked, nothing new was created".
3. Press another time, then **Let another buyer take this time first**, then **Book tour**. The booking is refused and three open times are offered.
4. Press **Operations**, then **Take it down**. Go back to **Find a home** and book a tour. Your time is held. **Operations** shows an alert and the log line for your booking.
5. Press **Healthy**. Within a few seconds the waiting alert clears, and **Booked tours** shows the tour as confirmed.

## Screens

| Screen | What it does |
|---|---|
| Find a home | Filters or a plain sentence, monthly cost of each home, open times and booking |
| Booked tours | Each tour, its status and how many times the calendar was tried |
| Operations | Outage drill, alerts, request counts, p50 and p95 times, recent log lines |

## Why it is built this way

- **The time is claimed before the calendar is called.** The server marks the agent's hour as taken before its first wait, so a second request for that hour gets a refusal with other times. This holds inside one server process; several copies would need the rule in a database.
- **A repeated press does not make a second tour.** The browser sends one key for the same home, time and email, and the server returns the earlier tour for a key it has seen. The keys are lost on restart.
- **A calendar outage does not lose the booking.** The call gives up after 800 ms. The tour is kept as waiting and retried every 2 seconds. After three failures in a row, calls pause for 4 seconds.
- **The model's reply is checked before use.** Only known fields with sensible values are kept, and limits that the built-in rules did not find in the sentence are dropped. If the model fails or takes more than 9 seconds, the rules answer.
- **Problems show up as alerts.** Tours waiting on the calendar, a booking p95 above 500 ms and server errors above 2 percent raise one, each with a next step. Times are measured over the last 5 minutes, so the slow alert stays for a while after recovery.

![Operations screen with a slow calendar: two alerts, request times and the log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-tour-desk/docs/operations.webp)

## Architecture

```mermaid
flowchart LR
  B[React app] -->|JSON| S[Express API]
  S --> H[Home list and monthly cost]
  S --> T[Tour book]
  T --> C[Agent calendar stand-in]
  S --> O[Request times, alerts, log]
  S -. optional .-> M[Language model service]
  R[Retry timer] --> T
```

## Stack

| Part | Choice |
|---|---|
| Front end | React 19, built with Vite |
| Server | Node, Express 5, TypeScript |
| State | In memory |
| Tests | Vitest |
| Packaging | Docker, one container |

## Run it

Needs Node 20 or newer.

```bash
npm ci
npm run build
npm start          # http://localhost:8080
npm test
```

Set `LLM_GATEWAY_URL` to a service with an OpenAI-style chat endpoint to have a model read the
plain sentence. Without it the built-in rules do.

## Technical details

**Monthly cost.** Rent is the listed rent. For a sale it is a 30-year fixed loan payment on the
price less the down payment, plus property tax at 1.1% and insurance at 0.4% of the price per
year, plus any HOA dues. These rates are sample assumptions, not quotes.

**Visitors.** Each browser tab gets its own desk, so one visitor's outage drill does not reach
another. The server keeps up to 200 desks and drops the oldest. A desk holds up to 100 tours.

**Data and privacy.** Name and email stay in memory and are left out of the log. A restart
clears them. Use made-up values.

**Production basics.** Each measured request gets an id that appears in the reply and the log.
Logs are printed as one JSON object per line. Request bodies are limited to 4 KB, and replies
carry content security headers. `GET /health` answers for uptime checks.

**Tests.** Two buyers racing for one hour, a request sent twice, an outage and recovery, the
pause after repeated failures, bad input, the cost sum, the sentence rules, the model checks and
the alerts.

**Not included.** Sign-in, a database, a real calendar or listing feed, maps and photos.

Design choices and what was passed over: [docs/design-note.md](docs/design-note.md).
