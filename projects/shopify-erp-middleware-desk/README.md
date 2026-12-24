# Shopify to ERP Middleware Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shopify-erp-middleware-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)

An online shop sends each order to the business system that ships it, the ERP. When that step
fails, orders get lost or entered twice, and stock numbers drift apart. This app shows which
order is stuck, why, and what to do, and lets you send it again without making a second one.

**Live demo: [shopify-erp-middleware-desk-demo.tanglement.dev](https://shopify-erp-middleware-desk-demo.tanglement.dev)**

The shop, the ERP, the orders and the stock are invented stand-ins inside the app.

![The order list with one order stuck after the ERP timed out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shopify-erp-middleware-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Order #1041 is posted as sales order SO-5001.
2. Press **ERP times out after saving**. Order #1042 is marked failed with "ERP did not reply within 10s". The heading still says "ERP holds 2 sales order(s)", because the ERP did save it. Press the button Replay #1042. The order is now posted as SO-5002, and the ERP still holds 2.
3. Press **Unknown SKU**. Order #1043 fails because the ERP has no item for LAMP-H. Press Map LAMP-H and then Replay #1043, and it posts.
4. Press **Redeliver last webhook** and then **Forged signature**. The first is ignored as already received. The second is rejected because the signature does not match.
5. Press **Push ERP stock to Shopify**. Four rows show "updated", one shows "match", and the gift card shows "rejected" with the shop's reason. The table under **4. GraphQL calls** lists each call with its cost and its waits.

## What it does

| Part of the page | What it does |
|---|---|
| Send a Shopify order webhook | Sends a normal, broken, repeated or forged order |
| Orders | Status, cause, next step and attempts for each order, with a replay button |
| Stock: ERP is the source of truth | Compares stock item by item, or pushes the ERP numbers to the shop |
| GraphQL calls | The last 30 calls with query, cost, points left and outcome |

## Why it is built this way

- **A replay does not make a second sales order.** The shop's order id is the key in the ERP, so a resend after a lost reply gets the first sales order back. This works only if the real ERP honours such a key. The one here is a small class in memory.
- **A repeated webhook is ignored.** The app checks the webhook id and the order id. The same order under a new webhook id is ignored too. Both lists are in memory, so a restart forgets them.
- **An unsigned order is dropped before it is read.** The app checks the HMAC signature on the raw bytes and answers 401. If you do not set `SHOPIFY_WEBHOOK_SECRET`, it uses a demo secret that is public in this repository.
- **The stock push waits when the shop is busy.** It reads the cost and the points left in each reply and waits for the difference to refill. It gives up after 6 attempts.
- **A refused stock change is not shown as done.** The shop answers HTTP 200 even when it refuses, so the app reads `userErrors`. The push overwrites the shop's number without comparing it first, so a sale in that moment could be lost.

![The stock table with one rejected row above the list of throttled calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shopify-erp-middleware-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] --> A[API in Program.cs]
  H[Order webhook] -->|signature| A
  A --> P[OrderPipeline] --> E[Stand-in ERP]
  A --> K[Desk: compare and push stock]
  K --> E
  K --> C[ShopifyClient] -->|GraphQL| S[Stand-in shop]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML file |
| Service | C# on .NET 8, ASP.NET Core minimal API, no third-party packages |
| Shop calls | GraphQL over HttpClient, answered by a stand-in handler |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. No database or shop account is needed. The first `dotnet` command prints the address to open and keeps running, so stop it or use a second terminal for the tests.

```bash
cd projects/shopify-erp-middleware-desk
dotnet run --project src/Middleware.Api
dotnet test tests/Middleware.Tests
```

## Technical details

- **Webhook:** `POST /webhooks/orders/create` reads the headers `X-Shopify-Hmac-Sha256` and `X-Shopify-Webhook-Id`. An order without lines gets status 400.
- **Data:** six stock items and up to 40 orders, held in memory. Visitors to the live demo share them. A restart clears them.
- **Limits:** the order goes to the ERP inside the webhook request, so a slow ERP would hold the shop's call open. The stand-in shop has a small limit of points on purpose, so that waits are easy to see.
- **Tests:** they cover a repeated webhook, a forged signature, replay after a lost reply, item mapping, a stock push with waits and refusals, and the webhook address.
- **Not included:** a connection to a real shop or ERP, a database, sign-in and an automatic retry queue. A person presses replay.
