# Pay each bill once, even when a provider goes silent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bill-pay-orchestrator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

A small business owner wants to press Pay and trust the result. The supplier is paid once, a
suspicious bill waits for a person, and the books agree with the bank. This app does that across
three payment providers, and lets you break them to see what happens.

**Live demo: [bill-pay-orchestrator-demo.tanglement.dev](https://bill-pay-orchestrator-demo.tanglement.dev)**

The business, suppliers, bills and providers are invented. No money moves.

![Bills due, the steps of one payment, and the providers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bill-pay-orchestrator/docs/main.webp)

## Try it

1. Press **Reset**, then **Pay** on bill B-101. It shows **Paid**, and each step is listed beside it. Press **Pay again**. The message says that nothing was sent again.
2. Under **Providers**, press **Loses replies** for the first provider, then **Pay** on B-102. It shows **Unconfirmed**. Press **Check status**, and it becomes **Paid**. Press **Up** for the provider.
3. Press **Pay** on B-103. The supplier's bank account changed and the amount is unusual, so it shows **Held**. Press **Approve**, and it is paid.
4. Under **Launch a payment product**, press **Launch product**. Then press **Pay** on B-105, a copy of B-101. It shows **Held** as a possible duplicate.
5. Press **Run load test**. The table shows 6000 requests for 5000 payments during outages, with 0 under **Paid twice**.

## What it does

| Part | What it does |
|---|---|
| Bills due | Five sample bills, the product and the way to pay |
| What happened to the payment | Each step, the risk score and the reasons for it |
| Providers | Fee and state of each provider, with switches to break it |
| Accounting record | Balances per account and currency, and a payment count compared with the providers |
| Launch a payment product | Name, markets and risk limits for a new product |
| Under load | A burst of payments with repeats and outages |

## Why it is built this way

- **Pressing Pay twice sends the money once.** The bill number is the key, so a repeat gets the first payment back. The same invoice under another bill number is a new bill. Only the risk score can stop it, and a product with loose limits lets the copy through.
- **A lost reply is not sent to another provider.** The first one may already hold the money, so the payment waits as "Unconfirmed". It stays that way until someone presses **Check status**. No timer does it for you.
- **A refused request moves on.** The cheapest provider for the market goes first, then the next. After three failures in a row a provider is skipped, and each tenth payment tries it again. If no provider takes the payment, it fails and can be retried.
- **A new product is settings, not code.** Markets and risk limits differ, while checks, routing and accounting are shared. The risk rules and their points are the same for each product, and the page allows six products.
- **The books are compared with the providers.** An entry is written when a provider confirms, and its debits must equal its credits. The comparison counts payments on both sides. It does not compare amounts.

![An unconfirmed payment and the books that still match](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bill-pay-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[Minimal API] --> E[Engine]
  E --> V[Validate]
  V --> R[Risk score]
  R -->|high| H[Held for a person]
  R -->|low| S[Submit: cheapest first]
  H -->|approved| S
  S -->|accepted| L[Ledger]
  S -->|refused| S
  S -->|no reply| U[Unconfirmed]
  U -->|status check| L
```

`Engine.cs` holds the steps, `Risk.cs` the rules, `Providers.cs` the simulated providers and `Ledger.cs` the accounts.

## Stack

| Layer | Choice |
|---|---|
| Server | C#, .NET 8, ASP.NET Core minimal API |
| Screen | JavaScript and one page |
| State | In memory, behind one lock |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Run from this folder, then open http://localhost:8080. Set `PORT` to change the port.

```sh
dotnet test tests/BillPay.Tests
dotnet run --project src/BillPay
```

Or with Docker:

```sh
docker build -t bill-pay-orchestrator .
docker run -p 8080:8080 bill-pay-orchestrator
```

## Technical details

- **Privacy:** no accounts and no real bank details. The app makes no outside calls.
- **Limits:** visitors share the state, and a restart clears it. There is no sign-in, so any visitor can approve a held bill. A blocked payment cannot be approved.
- **Load test:** it runs inside the app on its own copy of the engine. Its speed says nothing about real providers over a network.
- **Risk points:** 45 for a changed bank account, 40 for a possible duplicate, 30 for an unusual amount, 25 for a new supplier.
- **Tests:** 10 tests cover repeats, failover, lost replies, risk limits, products, the load run and the API.
- **Not included:** a database, real providers, currency conversion, refunds.
