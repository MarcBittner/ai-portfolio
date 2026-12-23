# options-order-support-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://options-order-support-desk-demo.tanglement.dev

![live support screen with three alerts and an order trace](docs/screenshot.png)

An options trading desk depends on software built in house. When a position looks wrong during the trading day, someone has to find the cause and fix it quickly. This screen follows each order from price to booked position, shows where it went wrong, and replays the morning with the fix in place. All prices, orders and company symbols are invented.

## Try it

1. Read **Live alerts**. There are three, and the **Desk** column shows 80 contracts of ACME 105 Call where **Clearing** shows 40.
2. Press **Trace O-1001**. The **Order trace** shows the same fill booked twice after a reconnect, marked **FAULT**.
3. Press **Apply fix and replay** on each alert in turn. The alerts clear, and **Desk P&L** equals **Clearing P&L**.
4. In **Manual order ticket**, keep **Quantity** 500 and **Price** 3.50 and press **Send order**. The risk check stops it and says why.
5. Press **Reset session** to get the three faults back.

## Why it is built this way

- Each stage of the pipeline is a C# interface. A fix is a second class behind the same interface, so it can be tested and swapped without touching the engine.
- The session is a fixed list of prices, orders and fill reports. Replaying it gives the same result every time, so a fix can be checked against the exact case that failed.
- Alerts come from comparing what was booked and sent with clearing, limits and price age. They are not switched off by the fix buttons.
- The server keeps no visitor state. The browser sends the list of applied fixes, so two visitors cannot disturb each other.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API, plain HTML and JavaScript front end.
- Flow: market data, pricer (Black-Scholes), risk check (price collar and position limit), gateway, fill book, position. `GET /api/session` and `POST /api/orders`.
- The three faults: a fill report resent by the exchange, a price used long after it was received, and a limit that ignores working orders.
- Tests (xUnit, run in CI): each fault appears, each fix clears only its own alert, put-call parity, and the order ticket's refusals.
- Not included: a real exchange connection, a database, cancels and partial fills, or a volatility surface. Each series has one fixed volatility.
- Run it: `docker build -t support-desk . && docker run --rm -p 8080:8080 support-desk`, then open http://localhost:8080
