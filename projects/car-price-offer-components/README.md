# Car price check: dealer offers against what local buyers paid

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://car-price-offer-components-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Redux Toolkit](https://img.shields.io/badge/Redux_Toolkit-764ABC?logo=redux&logoColor=white)](https://redux-toolkit.js.org/)
[![Apollo GraphQL](https://img.shields.io/badge/Apollo_GraphQL-311C87?logo=apollographql&logoColor=white)](https://www.apollographql.com/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A car shopper sees a dealer's price and cannot tell if it is a good one. This app sets each
offer beside the sticker price (MSRP) and what buyers in the area paid. A dealer can change
an offer and see it as the shopper will.

**Live demo: [car-price-offer-components-demo.tanglement.dev](https://car-price-offer-components-demo.tanglement.dev)**

All vehicles, dealers, buying programs and prices are invented.

![Shopper screen with a price chart and three dealer offers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/car-price-offer-components/docs/shopper.webp)

## Try it

1. On **Shopper**, set **Buying program** to `Harbor Credit Union`. A banner says members save $500, and each card shows the member price with the public price struck through.
2. Press **Save offer** on a card. The button reads **Saved** and the count under the cards goes to 1.
3. Open **Dealer desk**, type `100` in **New offer price (USD)** and press **Publish offer**. The app refuses and names the allowed range.
4. Type `43000` and press **Publish offer**. Open **Shopper**: the Junction Cars card says "updated by you".
5. Open **Defect replay** and press **Run the two requests**. The left panel ends up with the wrong area's price. The right panel stays correct.

## Screens

| Screen | What it does |
|---|---|
| Shopper | Pick a vehicle, area and buying program. Shows a chart of local prices paid, three offers and a price rating for each |
| Dealer desk | Preview one dealer's offer with the shopper's own card and chart, then publish a new price |
| Defect replay | Runs two requests out of order against a reducer without a check and one with it |
| Components | Each shared component with fixed props, including the empty and error states |

## Why it is built this way

- **The server sends the page with prices already in it.** It runs the GraphQL queries itself, renders the React tree and passes both caches to the browser. The limit: the server reads choices from the address, but picking from a list later does not change the address.
- **One card and one chart serve shopper and dealer.** `OfferCard` and `PriceCurve` take props and hold no data of their own, so the dealer preview is the shopper's view. The limit: a program's member price shows on the shopper screen, not on the dealer desk.
- **Redux holds choices, Apollo holds server data.** The picked vehicle, area, program and saved offers sit in Redux Toolkit. Prices sit in the Apollo cache. The limit: saved offers are lost when you reload.
- **A late reply is dropped in the fixed reducer.** It compares the reply's area with the last one asked for. The limit: it matches on area alone, so two requests for the same area are treated as one.

![Defect replay showing the wrong price beside the correct one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/car-price-offer-components/docs/defect.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React, Redux, Apollo Client] -->|page request| S[Express: server render]
  B -->|GraphQL| G[Apollo Server]
  S --> X[GraphQL schema and resolvers]
  G --> X
  X --> M[Price rules and invented sales]
```

## Stack

| Part | Choice |
|---|---|
| UI | React 18, React Router, TypeScript |
| State and data | Redux Toolkit, Apollo Client 3 |
| API | Apollo Server 5 on Express 4 |
| Build | esbuild, one browser bundle and one server bundle |
| Tests | Jest, React Testing Library, Supertest |

## Run it

You need Node.js 20 or later.

```bash
npm ci
npm run typecheck && npm test
npm run build && npm start   # http://localhost:8080
```

## Technical details

- **Price rating.** Great means at most 35% of local sales were below the price after any program saving. Fair means at most 65%. Above market is the rest.
- **Sales data.** Each vehicle and area gets 180 invented sales from a seeded generator, so the numbers repeat after a restart.
- **Privacy and limits.** A cookie holding a random id keeps your published offers apart from other visitors'. They live in memory, for up to 500 visitors, and go when the server restarts. A dealer offer must be between 90% and 115% of MSRP, rounded to $50.
- **Delay switch.** The `delayMs` argument exists so the defect replay can reorder replies. It is capped at 1.5 seconds.
- **Tests.** They cover the price rules, the server render, publishing through GraphQL, the two reducers and three components.
- **Not included.** No sign-in, no real listings, no database and no browser-driven test suite.
