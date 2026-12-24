# Purchase-to-Share Investing

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://purchase-to-share-investing-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React Native](https://img.shields.io/badge/React_Native-20232A?logo=react&logoColor=61DAFB)](https://reactnative.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

A shopper wants a small stake in the shops they already pay. This app turns card
purchases at listed brands into small stock buys, and lets you see what the server does when the bank sends
something twice or the broker does not answer.

**Live demo: [purchase-to-share-investing-demo.tanglement.dev](https://purchase-to-share-investing-demo.tanglement.dev)**

All shops, prices, shares and accounts are invented. No money moves.

![The phone screen with holdings, next to the bank and broker controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purchase-to-share-investing/docs/main.webp)

## Try it

1. Under **1. Pay with the card**, press **Bluebird Coffee**. The purchase shows as **Invested**, and the count goes from 4 broker orders and 4 ledger entries to 5 of each.
2. Press **Send last purchase again**. The purchase gains a **Duplicate** step and the counts stay the same. Then press **Send a forged purchase**. The app says **Bad signature. Nothing was saved**.
3. Press **Reply lost**, then pay **Streamly monthly**. The books differ for a few seconds. The retry finds the order the broker already took, and they match again.
4. Press **Broker down** and pay at **Northmart**. After 3 tries the purchase moves to **Needs a person**. Press **Broker up**, then **Replay**, and it goes through.
5. Press **Fuel station**. The app does not know the name on the statement and asks which shop it is. Press **It is** Motorline Fuel. Pay there again and it is matched without asking.

## What it does

| Part of the screen | What it does |
|---|---|
| Activity | The newest six purchases with their results and reasons |
| Auto-invest rules | How much to buy per shop, a pause button, and a monthly limit |
| Pay with the card | Plays the bank, including repeats and forgeries |
| Break the broker | Switches the broker to down, or to losing its reply |
| Needs a person | Purchases that failed or could not be matched to a shop |
| What the server did | The steps for the newest four purchases. Broker orders against the ledger sit in **2. Break the broker** |

## Why it is built this way

- **A purchase sent twice is bought once.** The database holds one row per account and bank transaction id, so a repeat only adds a line to the history. Limit: the same purchase sent with a new transaction id counts as a new one.
- **A lost broker reply does not cause a second buy.** The order id is made from the purchase id, so a retry asks for the same order. Limit: the broker must accept each order id once. The stand-in here does.
- **A forged card event is refused before it is saved.** The server checks an HMAC signature over the body. Limit: the signature carries no time, so a copied genuine event still passes and only the duplicate check stops it.
- **A gap between broker and ledger is shown.** Orders and entries are compared by id, amount and shares each time the state loads. Limit: a gap is reported, not repaired. Pay with **Reply lost**, pause that shop before the retry, and the order stays out of the ledger.

![A purchase waiting under Needs a person after three failed tries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purchase-to-share-investing/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React Native screen] --> A[Express API]
  B[Bank stand-in] -->|signed card event| A
  A --> Q[(Jobs in MongoDB)]
  Q --> W[Worker]
  W --> K[Broker stand-in]
  W --> L[(Ledger in MongoDB)]
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React Native in the browser through `react-native-web`, built with Vite |
| Server | Express on Node 22 |
| Data | MongoDB, with unique indexes for purchases, orders and ledger entries |
| Queue | A `jobs` collection read by one worker loop |
| Tests | Vitest and `supertest` against a real MongoDB |

## Run it

Needs Node 22 and MongoDB on port 27017. Set `MONGO_URL` to use another address.

```bash
cd projects/purchase-to-share-investing
npm ci
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** each visitor gets an anonymous account and a signed token. The signing keys are made at start, so a restart ends all sessions. Records are removed after 6 hours.
- **Limits:** 60 purchases per account and 2,000 accounts. The monthly limit counts orders from the current calendar month, in UTC.
- **Money:** amounts are whole cents. Shares are rounded down to a millionth.
- **Data:** share prices are fixed numbers in `server/catalog.ts`. They do not move.
- **Tests:** 11 tests cover duplicates, signatures, the retry limit, a lost reply, unknown shop names, and one visitor reading another's account.
- **Not included:** a real bank, broker or market feed, sign-in, selling shares, and a phone app build. The screen runs in a browser.
