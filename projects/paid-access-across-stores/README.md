# Paid Access Across Stores

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paid-access-across-stores-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A company sells one paid plan in several places: its website, two app stores, an online shop and
through employers. Customers pay in one place and find the product locked in another. This app
gives one answer to "has this person paid?", and tests a rule change on the customers before it
is released.

**Live demo: [paid-access-across-stores-demo.tanglement.dev](https://paid-access-across-stores-demo.tanglement.dev)**

The customers, purchases and dates are invented.

![One customer with the old answers beside the shared one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paid-access-across-stores/docs/main.webp)

## Try it

1. **Customer access** opens on a customer who bought on a phone. In the table, the old web check says free and is marked "wrong". The shared answer is the paid plan.
2. Set **Customer** to `C-103`. This person got a refund. The old web check still gives access, and the shared answer is free, with the refund date.
3. Press **Deliver twice**, then **Deliver in reverse**. The store messages repeat or change order, and the shared answer stays the same.
4. Open **Release check**, set **Days of access during a card retry** to 0 and press **Run release check**. The release is held: 7 of 65 customers would lose access they paid for.
5. Set the days back to 16 and run it again. No customer loses access, so the change is safe.

## Screens

| Screen | What it does |
|---|---|
| Customer access | One customer: the shared answer and its reason, the old answer of each screen, the store messages, and a phone profile that locks or opens features |
| Release check | Changes the rules and lists who would lose or gain access before the change goes out |

## Why it is built this way

- **One function decides access.** The customer view, the phone profile and the release check use the same result. It is only as shared as its callers: a screen that makes its own check, like the old ones kept here for comparison, can be wrong again.
- **Repeats and late messages do not change the answer.** Messages are matched by id and replayed in the order things happened. That trusts the time each store puts on its message. A wrong time gives a wrong order.
- **A refund ends the access that purchase gave, also for paid time that is left.** A customer with a second valid plan keeps access through that one. An older renewal of the refunded plan that arrives late does not bring it back. One gap remains: a failed card payment dated after the refund, on the same subscription, opens access again.
- **A rule change is tried on the customers first.** The check compares the plan before and after for each sample customer, and holds the release if one loses. It looks at one fixed day, so a plan that would only end sooner is not reported.

![A held release with the customers who would lose access](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paid-access-across-stores/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[Store messages] --> D[Match by id, sort by time]
  D --> R[Access rules: one function]
  R --> S[Node server]
  S --> C[Customer access: React]
  C --> P[Phone profile]
  N[Changed rules] --> K[Release check on the sample customers]
  R --> K --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite. The phone profile uses `react-native-web` |
| Server | Node 22 with its built-in HTTP server, bundled with esbuild |
| Data | Sample data in `src/shared/data.ts`, no database |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/paid-access-across-stores
npm install
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Rules:** a failed card keeps access for 16 days, a canceled plan runs to the end of the paid period, and months bundled with a device count. The release check can change each of them.
- **More than one plan:** the team plan wins over the personal one, then the later end date.
- **Privacy:** the server stores nothing. Rule changes travel in the address of the request.
- **Data:** 5 customers you can open and 60 generated ones that only the release check uses. The day is fixed in the data, so results do not drift.
- **Limits:** store messages are sample records, not real webhooks, and no signature is checked. Access has two paid levels and four features.
- **Tests:** cover a card retry, a refund, a team seat, repeated and reversed delivery, the release check and paths outside the web folder. Some rules have no test, for example that a canceled plan runs to the end of the paid period, or that a removed team seat ends access.
- **Not included:** sign-in, payments, or a connection to a store.
