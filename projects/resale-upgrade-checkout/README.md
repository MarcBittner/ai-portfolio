# Resale and seat upgrade checkout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resale-upgrade-checkout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A ticket marketplace sells seats that partners and fans resell. When a partner goes quiet or
a card fails, a fan can pay and get nothing, or one seat can be sold twice. This demo lets
you cause those failures and see how each order ends.

**Live demo: [resale-upgrade-checkout-demo.tanglement.dev](https://resale-upgrade-checkout-demo.tanglement.dev)**

All events, partners, seats and money are invented.

![The seat list with the money and inventory checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resale-upgrade-checkout/docs/main.webp)

## Try it

1. Press **Start over**. Under **What goes wrong** pick "Partner times out, but did book" and press **Buy** on seat 115-G-4. The order is pending and the money is authorized, not taken.
2. Under **Order timeline** press **Reconcile with partner**. The order turns confirmed and $119.00 is captured.
3. Open **Upgrade my seat**, pick "Everything works", tick **Fan double-clicks** and press **Upgrade** on 101-D-7. You pay $145.00, and seat 226-K-12 goes back on sale.
4. Untick **Fan double-clicks**, pick "Card is declined" and press **Upgrade** on seat FLR-C-11. The order is declined and you keep 101-D-7.
5. Open **On-sale rush** and press **Run on-sale**: 500 fans, 40 seats and no seat sold twice. Untick **Hold the seat before charging** and run it again to see seats sold many times.

## What it does

| Part of the page | What it does |
|---|---|
| Buy a seat | One list of seats, the records kept off sale, and the order steps |
| Upgrade my seat | Offers to move to a better area, using unsold box-office seats |
| On-sale rush | Sends many buyers at a few seats, with or without a hold |

## Why it is built this way

- **A purchase captures money after the seat is confirmed.** It holds the seat, authorizes the card, confirms and then captures. Limit: partners and the card processor are stand-ins inside the app.
- **A partner that stays silent leaves the order pending.** Reconciling then captures the money or voids it. Limit: the upgrade screen uses box-office seats and reacts only to the declined card.
- **One seat gets one listing.** A box-office record beats a resale record for the same seat, among resale records the lowest price wins, and records older than 60 seconds or unreadable are kept off sale. Limit: the feeds are fixed sample records.
- **A repeated idempotency key returns the same order.** Ticking **Fan double-clicks** sends one key twice. Limit: orders and keys are kept in memory, and **Start over** forgets them.
- **The hold is what prevents the oversell.** With it off, the rush runs a separate, wrong-on-purpose routine that checks, waits and then writes. Limit: both run inside one process.

![The on-sale rush with and without the seat hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resale-upgrade-checkout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[React page] -->|JSON| API[ASP.NET Core API]
  API --> Market[Holds, orders and money]
  API --> Rush[On-sale rush]
  Feeds[Box office, fan and partner records] --> Market
  Rush --> Market
```

## Stack

| Part | Used |
|---|---|
| API | C#, ASP.NET Core minimal API, `net8.0` |
| Page | React 18, TypeScript, Vite |
| Storage | `Dictionary`, `ConcurrentDictionary` and `List` objects |
| Tests | xUnit, Vitest |

## Run it

You need the .NET 8 SDK and Node. From this folder:

```sh
cd web && npm ci && npm run build && cd ..
mkdir -p src/ResaleDesk.Api/wwwroot
bash -c "cp -r web/dist/. src/ResaleDesk.Api/wwwroot/"
dotnet test tests/ResaleDesk.Tests
dotnet run --project src/ResaleDesk.Api --urls http://localhost:8080
```

Then open http://localhost:8080.

## Technical details

- **Upgrade price:** the seat's price, raised by a fixed factor for its area and lowered in the last day before the show, rounded to a dollar, less what you paid, and at least $5.
- **Time to show:** it is chosen on the page and sent by the browser, so the server does not check it.
- **Locking:** one lock covers the check and the hold for a show.
- **Data:** state resets when the app restarts, and the live demo may clear it sooner.
- **Tests:** they cover the feed merge, purchase and upgrade outcomes, the rush, the health and checkout calls over HTTP and the display helpers.
- **Not included:** sign-in, a database, real payments and more than one server.
