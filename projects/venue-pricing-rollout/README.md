# Putting demand pricing into a studio's own booking system

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://venue-pricing-rollout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev)

A yoga studio or an event hall wants prices that follow demand, but its booking system has its
own columns, units, offers and private bookings. This app connects a pricing rule to a booking
export, checks that the result makes sense, and only then writes the new prices back.

**Live demo: [venue-pricing-rollout-demo.tanglement.dev](https://venue-pricing-rollout-demo.tanglement.dev)**

Both businesses and all bookings are invented.

![Go-live checks and new prices for a yoga studio](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/venue-pricing-rollout/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Dry run**. The yoga studio passes one of five checks.
2. Set **Price is stored in** to cents, **Cancelled bookings** to "free the place", **Private holds** to "leave alone" and **Marketing offers** to "keep the offer price". Press **Dry run**: all five pass and new prices appear.
3. Press **Go live**, then **Go live** again. The first writes 10 prices and the second writes none.
4. Press **Save as playbook**, choose "Foundry Event Hall", press **Apply playbook**, then **Dry run**. One check fails, because the hall's price column is the deposit.
5. Set **Price column** to ListRate and **Price is stored in** to dollars. Press **Dry run**, then **Go live**, then **Roll back** to restore the old prices.

## What it does

| Part | What it does |
|---|---|
| Connect | Shows the business's export and the choices about its columns, units and rules |
| Go-live checks | Tests the price read, cancellations, private holds, the advertised offer and the price limits |
| New prices | Lists each priced slot with the old price, the new price and the reason |
| Playbook | Copies the business choices from one live customer to another |

## Why it is built this way

- **Go live waits for a passing dry run.** All five checks must pass, and changing a choice throws the earlier result away. Limit: the checks look only for the five problems listed above.
- **Each system keeps its own columns and units.** The playbook carries only cancellations, holds and offers. Limit: each new customer needs its export mapped in the code first.
- **The pricing rule is plain.** It compares how full the same weekday and time ran before, and scales a price by at most 20% up or down per run. Limit: rounding to whole dollars and the owner's floor and ceiling come after, so a price can move further.
- **A retry is safe.** Pressing **Go live** on a live customer writes nothing. Limit: state is in memory, so a restart forgets what was written.

![The event hall failing one check after the playbook is applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/venue-pricing-rollout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Booking export] --> C[Connector] --> R[Pricing rule]
  R --> K[Five checks]
  K -->|all pass| W[Write prices back]
  B[React page] --> S[Node server] --> C
  W --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node's built-in web server |
| Page | React 18, built with Vite |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/venue-pricing-rollout
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Data:** two made-up exports built in `src/customers.ts`, with the demo's date fixed at 2027-01-04.
- **Price check:** a price on a slot that is not held is called wrong below three quarters of the floor or above one and a quarter times the ceiling, or when the chosen column is not the one set as public for that business.
- **Which slots are priced:** future slots with space left and earlier weeks to compare with, except holds and offers you chose to leave alone.
- **State:** one copy in memory, shared by all visitors. **Reset sample data** resets it for everyone.
- **Privacy:** there is no sign-in and the server stores nothing on disk.
- **Code:** `connector.ts` reads an export, `engine.ts` prices it, `rollout.ts` holds the checks, go-live, roll back and playbook.
- **Tests:** they cover the failing first draft, the price limits, the single write and roll back, the playbook and server errors.
- **Not included:** a real booking system or pricing service, and bookings that arrive during a rollout.
