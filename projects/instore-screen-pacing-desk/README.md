# In-Store Screen Pacing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://instore-screen-pacing-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)

A retailer sells ad time on the screens in its stores, but outside vendors own the screens.
Someone has to say what can still be sold, tell each vendor what to play, and show afterwards
what really ran. This app does that for six stores, two screen vendors and one trading day.

**Live demo: [instore-screen-pacing-desk.demo.tanglement.ai](https://instore-screen-pacing-desk.demo.tanglement.ai)**

All stores, vendors, campaigns and play counts are invented.

![Pacing table with three booked campaigns, next to a check of free ad time by store](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instore-screen-pacing-desk/docs/main.webp)

## Try it

1. Press **Reset demo day**, because visitors share one day. **Pacing and proof of play** lists three booked campaigns.
2. Under **Avails and booking**, press **Check avails**. It says 900 of 1890 wanted plays are available. The northern stores are refused for **exclusivity**, because another coffee brand holds those aisles. Press **Book what fits** and Ridge Roasters joins the table.
3. Leave **Screen** on "Harbor Road, entrance". Press **Take screen offline**, then **Play next daypart**. Sunfield Juice shows 192 plays under **Released** and 192 under **Make-good**. A note names the screens that took them.
4. Press **Play next daypart** twice more, until the top bar reads **Trading day over**. The screen stayed off, so Sunfield Juice ends with 192 plays under **Owed**.
5. Press **Show delivery intent** to read what the vendor is sent: a number of plays per screen.

## What it does

| Part | What it does |
|---|---|
| Pacing and proof of play | For each campaign: booked, scheduled, confirmed, released, make-good and owed plays |
| Vendor loop for this screen | How many seconds of the ad time in one loop are sold, and to whom |
| Avails and booking | Checks free time by store and part of the day, then books what fits |
| Vendor contract | Shows the message a vendor receives, with a link to the proof of play schema |

## Why it is built this way

- **Booking cannot oversell a screen.** Free time is counted in seconds from the vendor's loop, so 10, 15 and 30 second spots share one budget. The limit: it is counted per four-hour daypart. Fitting the spots into each single loop is left to the vendor.
- **A play without proof does not count as run.** When a daypart closes, plays without proof are released and placed again where there is room. The app trusts the count a vendor sends. It has no way to see the screen.
- **Missed plays move close by.** The app looks in the same store first, then at the same zone elsewhere in the region. It skips offline screens and respects category exclusivity. Plays that cannot be placed are owed.
- **A proof sent twice counts once.** The vendor and event id are remembered. A new event id is treated as a new proof.

![The end of the day: one screen stayed offline, with plays moved, owed and explained in notes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instore-screen-pacing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Fastify API]
  A --> E[Engine: avails, booking, pacing, make-goods]
  E --> S[(State in memory)]
  A -->|delivery intent| V[Screen vendors, outside callers]
  V -->|proof of play| A
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Fastify with JSON schemas |
| Screen | TypeScript and plain browser code, no framework |
| Data | In memory, one trading day |
| Tests | The Node test runner |

## Run it

Needs Node 22.

```bash
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Vendor API:** `GET /vendor/:vendorId/delivery-intent` and `POST /vendor/:vendorId/proof-of-play`. `GET /api/contract` returns the proof schema.
- **Rejected proofs:** unknown fields are refused. With a new event id, so are another vendor's screen, a daypart that has not started and more plays than are open. A new proof for a closed daypart is refused too.
- **Balance:** when the day is over, booked plays equal confirmed plus owed plays for each campaign. A test checks this with two screens offline.
- **Simulation:** real vendors would call the proof address themselves.
- **Privacy:** the app holds no shopper data.
- **Limits:** at most 20 campaigns a day. State is shared by visitors and resets on restart.
- **Tests:** they cover capacity, exclusivity, make-goods, the balance, resent proofs and rejected proofs. Most booking and pacing rules are in `src/engine.ts`.
- **Not included:** sign-in, keys for the vendor addresses, a database, real screens and traffic forecasts.
