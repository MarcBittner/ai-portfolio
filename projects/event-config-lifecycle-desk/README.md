# Event configuration desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-config-lifecycle-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A sponsor puts an event on sale and then has to change it while tickets are selling. A wrong change can strand buyers.
This desk checks changes against named rules, asks for a second name on risky ones, and keeps a history.

**Live demo: [event-config-lifecycle-desk.demo.tanglement.ai](https://event-config-lifecycle-desk.demo.tanglement.ai)**

All sponsors, venues and prices are invented. There is no sign-in, and visitors share one set of data.

![The events list, the guided buttons and the last response](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-config-lifecycle-desk/docs/main.webp)

## Try it

Press **Reset demo data** first, then run the buttons in order.

1. Press **Publish Metro Hoops night**. **Last response** shows 422 with the rule `refund-required`.
2. Press **Add refund policy and publish**, then **Both save from the same version**. The event goes on sale, and the second save is refused with 409 as stale.
3. Press **Cut Harbor General to 300**. It is refused: 312 tickets are already sold.
4. Press **Raise price 40% (self-approve)**, which is refused, then **Raise price 40% (ops-lead approves)**, which saves a new version.
5. Press **Double-book Harbor on 2027-07-17**, then **Sell 5 VIP, same key twice**. The clash is listed on a new draft, and the second sale comes back marked as a replay.

## What it does

| Part | What it does |
|---|---|
| Try it | Buttons that send real requests to the API |
| Last response | Shows the result of the last button, including rule names |
| Change history | Lists versions, who saved them, approvers and field changes |
| Operations | Two alerts, counters, recent audit entries and recent logs |

## Why it is built this way

- **When a configuration rule refuses a change, the answer names it.** Rules cover the name, venue, dates, tiers, capacity, fees, clashes and refund policy. A new draft is saved even when it breaks them, and a live event skips the past on-sale date rule. A request of the wrong shape can return a plain 500.
- **On a live event, a move of the event date needs an `approvedBy` value unlike the actor name.** The names come from the request, so this is not sign-in, and a newly added tier has no price-jump check. Each save is compared with the one before, so several smaller raises add up unchecked.
- **A repeated sale key does not sell again for the same event.** The event remembers its keys until a restart or reset. While the event is on sale, the same key with another tier or quantity is also answered as a replay.
- **Audit entries are chained by hash.** Each hash covers the previous hash, sequence number, actor, action, event and detail. The time is left out, the app does not verify the chain, and sales and refused changes are not audited.

![A live change refused with its rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-config-lifecycle-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Single HTML page] -->|JSON over HTTP| S[node:http server]
  S --> E[Engine: rules, lifecycle, approvals]
  E --> M[(Events, audit and logs in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, `node:http` |
| Page | One HTML file with a small script |
| Data | In memory |
| Tests | The Node test runner |

## Run it

Needs Node 24, or 22.18 or later on the 22 line. No keys and no database. From this folder:

```bash
npm install
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Lifecycle:** `draft`, `configured`, `on_sale`, `closed` and `cancelled`. Editing a configured event sends it back to draft.
- **Venue clashes:** a draft copy of a live event blocks edits that keep its venue and date. Dates are compared as text.
- **Live changes:** the venue is locked.
- **Clock:** the server's date is fixed at 14 December 2026, so history times do not move.
- **Alerts:** rule refusals over 30% of successful writes plus refusals, and stale saves over 20% of successful writes plus stale saves.
- **Privacy:** no accounts or cookies. Actor names come from an `x-user` header, or default to `sponsor-user`. Request bodies the server reads are capped at 16 KB.
- **Health:** `GET /health`.
- **Tests:** 7 tests cover publishing rules, clashes, stale saves, live changes, sales and alerts.
- **Not included:** payments, seat maps, storage that survives a restart, and a ticket shop.
