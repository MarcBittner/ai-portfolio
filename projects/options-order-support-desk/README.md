# Options order support desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://options-order-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=sharp&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)

An options trading desk depends on software built in house. When its record of a position looks
wrong during the day, someone has to find the cause quickly. This screen follows each order from
price to booked position, shows where it went wrong, and replays the morning with a fix in place.

**Live demo: [options-order-support-desk-demo.tanglement.dev](https://options-order-support-desk-demo.tanglement.dev)**

All prices, orders and company symbols are invented.

![Live alerts, the desk book against clearing, and an order trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/options-order-support-desk/docs/main.webp)

## Try it

1. Read **Live alerts**. There are three. In the table beside it, the **Desk** column shows 80 contracts of ACME 105 Call and **Clearing** shows 40.
2. Press "Trace O-1001". The **Order trace** shows the same fill booked twice after a reconnect, marked **FAULT**.
3. Press **Apply fix and replay** on each alert in turn. The alerts clear, and **Desk P&L** equals **Clearing P&L**.
4. In **Manual order ticket**, keep **Quantity** 500 and **Price** 3.50 and press **Send order**. The risk check shows **STOPPED** and says why.
5. Press **Reset session** to get the three faults back.

## What it does

| Part | What it shows |
|---|---|
| Live alerts | A position break, a broken limit and an order priced on an old price, each with a trace and a fix button |
| Desk book against exchange clearing | Both positions, the limit, profit and loss, delta and vega |
| Order trace | Each stage one order went through, with its result |
| Order blotter | The session's orders, filled or stopped |
| Manual order ticket | Your own order, run through market data, pricer and risk check, then the gateway if it passes |

## Why it is built this way

- **Each fix is a second class behind a C# interface.** Market data, the risk check and the fill book are each swapped this way. The limit: the pricer is a fixed function and the gateway has no class of its own, so neither can be swapped like that.
- **The morning is a fixed list, so a fix is checked on the case that failed.** Prices, orders and fill reports are written in the code, and the same fixes give the same result on each replay. The limit: it covers this one invented morning and no live feed.
- **A fix button changes the pipeline, not the alert list.** The session is run again, and alerts are raised from what that run sends and books: a repeated fill report, a clearing position over its limit, or an order sent on a price older than 500 ms. The limit: these three checks are all there is.
- **The server holds no list of your fixes.** The page sends the applied fixes with each request, so one visitor's fixes do not change another's screen. The limit: reloading the page forgets them.

![The session after all three fixes, with a ticket stopped by the risk check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/options-order-support-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] -->|fixes, order ticket| A[ASP.NET Core minimal API]
  A --> M[Market data] --> B[Black-Scholes pricer] --> R[Risk check] --> G[Gateway]
  G --> F[Fill book] --> Q[Positions and alerts]
  Q --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | C# on .NET 8 |
| Server | ASP.NET Core minimal API |
| Page | One HTML file with an inline script |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK. From this folder:

```sh
dotnet test tests/OrderSupport.Tests
dotnet run --project src/OrderSupport.Api --urls http://localhost:8080
```

Then open http://localhost:8080.

## Technical details

- **Addresses.** `GET /api/session?fixes=duplicates,stale,working` returns the replay, `POST /api/orders` takes a ticket, and `GET /health` answers.
- **Risk check.** A price more than 20% from the model value is stopped, with a floor of $0.10. It also adds the order to the desk book's position, a sell counting as minus, and stops it if the result is past the limit long or short.
- **Ticket limits.** The API refuses a quantity outside 1 to 10,000, a price that is not above zero and below 10,000, and a series it does not know.
- **Data.** There is no database. Nothing you type is saved.
- **Tests.** They cover the three faults, that each fix clears its own alert and leaves the other two, put-call parity, and tickets stopped or refused.
- **Not included.** A real exchange connection, cancels, partial fills or a volatility surface. Each series has one fixed volatility.
