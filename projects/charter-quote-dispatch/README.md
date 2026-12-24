# Charter quote and dispatch desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://charter-quote-dispatch-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A charter operator has to answer "what would this trip cost?" while knowing where each
aircraft will be, and then keep the day together when a flight runs late. This app prices a
trip on every aircraft in a fleet and flags the departure that a delay is about to break.

**Live demo: [charter-quote-dispatch-demo.tanglement.dev](https://charter-quote-dispatch-demo.tanglement.dev)**

The operator, aircraft, rates and schedule are invented. Airport positions are approximate.

![A coast to coast trip priced on every aircraft, with the route map and price lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/charter-quote-dispatch/docs/quote.webp)

## Try it

1. On **Quote a trip**, press **Price this trip**. Each aircraft gets a price or a reason it cannot go. The light jets stop for fuel, the turboprop would need two stops, and the map shows the empty flying in dashes.
2. Press **Try an empty leg: Las Vegas to Van Nuys**. A flight that was going to return with nobody aboard is filled, and the price lines show **Empty leg match**.
3. Press **Book N303XD**. Press it again, and the quote is refused as already booked.
4. Open **Dispatch board** and press **Receive next 15 minutes of flight data**. A late arrival makes **N101XD will miss its turn** appear. Press the button again to see a repeated message and an old one set aside.
5. Press **Find a tail to cover it**, then **Move to** the aircraft offered. The warning clears. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Quote a trip | Routing, fuel stops, positioning, price lines and booking for each aircraft |
| Dispatch board | Desk clock, map of aircraft in the air, incoming flight data, schedule and recovery |

## Why it is built this way

- **A price explains itself.** Each line carries its amount and its reason, and the quote stores the lines it was issued with. The rates are fixed examples, not a market model.
- **Two bookings for one aircraft collide in the database.** A PostgreSQL exclusion constraint covers passenger legs plus a 45 minute turn. It does not cover empty or positioning legs, which the app plans itself.
- **Booking checks the schedule again.** A quote can go stale, so booking re-runs the same engine under a lock before writing legs.
- **Old flight data does not move a flight.** A message older than the last one applied is logged and ignored. The feed here is simulated by a button, not a live provider.

![A delayed arrival flagged against the next departure, with the received flight data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/charter-quote-dispatch/docs/dispatch.webp)

## Architecture

```mermaid
flowchart LR
  B[React screens] -->|JSON| C[Rails controller]
  C --> Q[QuoteEngine]
  Q --> R[RoutePlanner]
  Q --> P[Pricing]
  C --> K[Booking]
  C --> F[FlightFeed]
  K --> D[(PostgreSQL)]
  F --> D
  Q --> D
```

## Stack

| Layer | Choice |
|---|---|
| API | Ruby 3.3, Rails 8.1 in API mode |
| Screens | React 19 and TypeScript, bundled with esbuild; the map is plain SVG |
| Data | PostgreSQL with an exclusion constraint |
| Tests | Minitest for routing, pricing, booking and the feed; Node's test runner for formatting |

## Run it

Needs Ruby 3.3, Node 22 and a local PostgreSQL where you can create databases.

```bash
export PGHOST=localhost PGUSER=$USER
bundle install
bin/rails db:create db:schema:load
(cd web && npm ci && npm run build)
bin/rails server
```

## Technical details

- **Routing:** Dijkstra over the airport list, using flight time plus 45 minutes a stop. Each hop stays within 90% of the aircraft's range and needs enough runway. At most one fuel stop is offered.
- **Schedule check:** an aircraft must be able to fly in empty, turn, fly the trip and still reach its next departure.
- **Price:** flying, positioning, landing fees and crew overnight make the cost. Margin, fleet demand, short notice and empty leg lines follow. A floor line lifts the price to cost plus 8% if needed.
- **Privacy:** each visitor gets a private copy of the fleet, keyed by a signed cookie. At most 150 are kept, and the database is rebuilt on restart.
- **Data:** times are UTC. Aircraft performance is illustrative.
- **Not included:** weather, winds, crew duty limits, taxes, accounts and a real flight data provider.
