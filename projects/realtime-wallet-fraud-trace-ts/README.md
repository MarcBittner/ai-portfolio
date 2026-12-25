# Real-Time Wallet Fraud Trace

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://realtime-wallet-fraud-trace-ts-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A game wallet moves money on every play, and someone has to be able to say why an
alert fired. This app records each movement in a ledger, checks it for signs of fraud as
it arrives, and lets you follow one player's money entry by entry.

**Live demo: [realtime-wallet-fraud-trace-ts-demo.tanglement.ai](https://realtime-wallet-fraud-trace-ts-demo.tanglement.ai)**

All players, devices and money are invented.

![Fraud alerts with their evidence beside the ledger counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-wallet-fraud-trace-ts/docs/main.webp)

## Try it

1. Press **1,000 plays**. The page reports the entries written, the rate and the slow end of the time per play.
2. Press **Cash-out with no play**. A high-severity alert appears with the deposit and the payout as evidence.
3. Press **Double-submitted payout**. The repeat returns the first entry and the money moves once.
4. Press a player id in an alert to see that player's entries and postings.
5. Press **Edit entry 0**. The chain check reads "broken at #0". **Start over** clears your ledger.

## What it does

| Part | What it does |
|---|---|
| Send traffic | Writes 1,000 or 20,000 random plays with the deposits they need |
| Run an attack | Bot burst, cash-out with no play, four accounts on one device, chargeback after payout, double-submitted payout |
| Fraud alerts | Shows the rule, the player, a sentence on why, and ids of entries behind it |
| Trace a player | Shows the balance, postings and request keys of one player |
| Tamper with history | Edits an old entry so the chain check can find it |

## Why it is built this way

- **A play or payout cannot overdraw a wallet.** One larger than the balance is refused. A chargeback can take a wallet below zero.
- **A repeated request key is not paid twice.** Once a request is posted, a repeat of its key returns that entry and writes nothing, even if the rest differs. A new key is a new request.
- **Edits to old entries show.** Each entry holds a hash of itself and of the one before. The check cannot catch removal of the newest entries or a rewrite that recomputes the later hashes, because no copy of the latest hash is kept elsewhere.
- **The rules are plain thresholds.** They are written in `src/rules.ts`. Each fires once per player, so later repeats raise nothing new.

![One player's trace with the postings of each entry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-wallet-fraud-trace-ts/docs/after.webp)

The five rules are: more than 20 plays in one second; payouts adding up to at least 90% of deposits, within 10 minutes of the first deposit, with less staked than deposited; three or more accounts paid out from one device; a chargeback after a payout; and at least 30 plays that returned over 140% of the stakes.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> X[Session sandbox]
  X --> L[(Hash-chained ledger in memory)]
  X --> R[Fraud rules]
  S -->|server-sent events| B
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript, run by Node.js without a build step |
| Server | `node:http` with server-sent events |
| Integrity | `sha256` hashes from `node:crypto` |
| Storage | In memory |
| Tests | Node's built-in test runner |

## Run it

Needs Node.js 22.18 or newer.

```bash
cd projects/realtime-wallet-fraud-trace-ts
npm install
npm test
npm run typecheck
npm start
```

Then open port 3000 on your machine, or the port you set in `PORT`.

## Technical details

- **Sessions:** each browser gets its own ledger. The server's list holds 30.
- **Privacy:** there is no sign-in. A session id kept in the browser picks the ledger, and anyone who knows it can read that ledger.
- **Limits:** one traffic request writes at most 20,000 plays, and a request body is limited to 2048 bytes.
- **Data:** a restart clears all ledgers. Random traffic comes from a fixed seed.
- **Not included:** a database, a real payment provider and real player data.
