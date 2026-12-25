# Home Tour Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://home-tour-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

People looking for a home want to know what each one costs per month, then see it. Two buyers
can want the same hour, and the calendar that agents use can stop answering. This app searches
homes by monthly cost, books tours, and shows the team what is going wrong.

**Live demo: [home-tour-desk-demo.tanglement.dev](https://home-tour-desk-demo.tanglement.dev)**

All homes, agents and prices are invented. The agent calendar is a stand-in inside the app.

![Homes listed by monthly cost, with the booking panel for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-tour-desk/docs/main.webp)

## Try it

1. On **Find a home**, press **Search in plain English**. The filters fill in from the sentence, a line says whether a language model or built-in rules read it, and the list shows rentals.
2. Press **Tour** on a home, press a time, then **Book tour**. A tour number appears. Press **Book tour** again: it says "Already booked, nothing new was created".
3. Press another time, then **Let another buyer take this time first**, then **Book tour**. The booking is refused and three open times are offered.
4. Press **Operations**, then **Take it down**. Go back to **Find a home** and book a tour. Your time is held. **Operations** shows an alert and the log line for your booking.
5. Press **Healthy**. The waiting alert clears, and **Booked tours** shows the tour as confirmed.

## What it does

| Part | What it does |
|---|---|
| Find a home | Filters or a plain sentence, monthly cost of each home, open times and booking |
| Booked tours | Each tour, its status and how many times the calendar was tried |
| Operations | Outage drill, alerts, request counts, p50 and p95 times, recent log lines |

## How the AI is kept honest

A model can read the plain sentence, and the rest of the app is ordinary code.

- **The time is claimed before the calendar is called.** The server marks the agent's hour as taken before its first wait, so a new booking for that hour is refused. Limit: bookings are kept per tab id, so this does not hold between visitors.
- **A repeated press does not make a second tour.** Pressing Book tour again with nothing changed sends the same key, and the server returns the earlier tour. Limit: the page remembers one key, and a restart or a reset loses the server's list.
- **A calendar outage keeps the booking.** The call gives up after 800 ms. The tour is kept as waiting and retried on a 2 second timer. Limit: a retry pass stops at the first tour that fails, and waiting tours live in memory.
- **The model's reply is trimmed before use.** Unknown fields are dropped, and so are limits such as a price or bedroom count that the built-in rules did not find in the sentence. If the model fails or takes more than 9 seconds, the rules answer. Limit: the model still chooses between rent and buy, and its value for a limit the rules found is used when it passes the range checks.
- **Problems show up as alerts.** Tours waiting on the calendar, a booking p95 above 500 ms and a server error rate, rounded to one decimal, above 2 percent each raise one, with a next step. Limit: only some routes are counted, and a slow alert can stay after recovery.

![Operations screen with a slow calendar: two alerts, request times and the log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-tour-desk/docs/after.webp)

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

| Layer | Choice |
|---|---|
| Front end | React 19, built with Vite |
| Server | Node, Express, TypeScript |
| State | In memory |
| Tests | Vitest |

## Run it

Needs Node and npm; the container uses Node 22.

```bash
npm ci
npm run build
npm start          # http://localhost:8080
npm test
```

Set `LLM_GATEWAY_URL` to a service with an OpenAI-style chat endpoint that needs no model name or key, to have a model read the
plain sentence. Without it the built-in rules do.

## Technical details

**Monthly cost.** Rent is the listed rent. For a sale it is a 30-year fixed loan payment on the
price less the down payment, plus property tax at 1.1% and insurance at 0.4% of the price per
year, plus any HOA dues. A down payment over 10,000,000 is ignored. These rates are assumptions.

**Visitors.** The page sends a tab id that picks a set of bookings and a calendar. A tab opened from
another can carry the same id. The server keeps up to 200 sets and drops the first made.

**Data and privacy.** Name and email are kept in memory, and the Operations log does not show them.
A restart clears them. Use made-up values.

**Tests.** They include racing buyers, a repeated request, an outage and recovery, and the sentence rules.

**Not included.** Sign-in, a database, a real calendar, maps and photos.

Design notes: [docs/design-note.md](docs/design-note.md).
