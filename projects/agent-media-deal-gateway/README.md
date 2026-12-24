# Media deal gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-media-deal-gateway.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

People and buying agents both purchase advertising space. If each gets its own system, the
same space can be sold twice. This app sends a web API and two agent protocols through one
booking core with one stock count.

**Live demo: [agent-media-deal-gateway.demo.tanglement.ai](https://agent-media-deal-gateway.demo.tanglement.ai)**

The publishers, prices, stock and keys are invented.

![A repeated booking answered with the first deal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-media-deal-gateway/docs/main.webp)

## Try it

The demo's stock is shared by all visitors, so start by pressing **Reset demo data** near the bottom. It clears everyone's deals.

1. Press **GET /v2/placements** to list the ad space, then **Book 10,000 impressions**. The reply is a new deal with status 201.
2. Press **Send the identical request again**. You get the same deal back. Then press **Same key, different quantity** to see it refused.
3. Press **create_deal as agent**, then **create_deal with read-only key**. The second is refused for lack of permission.
4. Press **Bid 7% under**. The other side answers with a counter-offer at the floor price.
5. Press **Burst 5,000 requests**. It books until the placement runs out and refuses the rest, and the event stream fills.

## What it does

| Part | What it does |
|---|---|
| `/v2` routes | Lists placements, books deals, reads one deal and runs the burst |
| `/v1` routes | Placements and deals in an older shape, with retirement headers on successful replies |
| Agent tools (MCP) | Search stock, book a deal and fetch a deal |
| Agent to agent (A2A) | Publishes a card, answers a bid with accept, counter or reject, and books |
| Event stream | Sends deals made, bookings refused for a low bid or no stock, and low stock |
| Keys and limits | Three demo keys with read or booking rights, and a request limit for each |

## Why it is built this way

- **One core books each deal.** All three front doors book through the same function, with the same price floor and stock checks. Limit: stock is held by one process, so a second server would keep its own count.
- **A retried booking does not buy twice.** After a deal is booked, its idempotency key with the same placement, quantity and price returns that deal. Limit: keys are kept per caller and are lost on restart or reset, and the burst call ignores them.
- **Stock does not go below zero.** A booking larger than what is left is refused. Limit: this holds because one Node thread checks and subtracts in one step, not because of a database.
- **Booking needs booking rights.** A read-only key can search but not book. Limit: the demo keys are public, and the reset button needs no key.
- **A client can catch up.** Events carry numbers, and a client asks for those after the last one it saw. Limit: only the latest 500 are kept, and a reset starts the numbers again and leaves streams already open without new events.

![A burst of bookings with the live event stream](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-media-deal-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> R[Web API v1 and v2]
  A[Agents] --> M[MCP endpoint]
  A --> T[A2A endpoint]
  R --> C[Booking core]
  M --> C
  T --> C
  C --> S[In-memory stock, deals and events]
  S --> E[Event stream]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node's built-in HTTP module |
| Page | One HTML file with its own script |
| Storage | In memory |
| Tests | Node's built-in test runner |

## Run it

Needs Node 22.

```bash
npm install
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Money:** the core holds prices as whole millionths of a dollar for each thousand impressions.
- **Negotiation:** when there is enough stock, a bid at or above the floor is accepted. A bid within 10 percent below gets a counter at the floor. Lower bids are rejected. It is a fixed rule with no model.
- **Request limit:** each key has 100 booking or lookup calls in hand, refilled at 50 a second. The burst button is one call that books inside the server, so it is not slowed by this.
- **Low stock:** an event is sent when a booking leaves a placement under 100,000 impressions.
- **Privacy:** there is no sign-in. Other visitors using the same keys can see your deals.
- **Tests:** they cover replay, reuse of a key, overselling, price floors, rights, the request limit, both API versions, the agent paths and event resume.
- **Not included:** no database, no payment, no real ad marketplace and no full protocol implementation.
