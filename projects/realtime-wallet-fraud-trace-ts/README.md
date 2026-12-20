# realtime-wallet-fraud-trace-ts

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

**Live:** https://realtime-wallet-fraud-trace-ts.demo.tanglement.ai

A game wallet moves money on every spin. Deposits, plays and payouts arrive thousands of times a second, and three questions have to stay answerable: can anyone take money out without playing, can the books be quietly changed afterwards, and when an alert fires, can you show exactly which transactions caused it.

This is a small TypeScript and Node service that handles sweepstakes-style wallet traffic. Every event is a double-entry ledger entry that is chained to the one before it by a hash. Fraud rules read each entry as it is written. Every alert lists the entries behind it, and one click shows a player's full trail.

## Try it (about two minutes)

1. Open the live page and press **1,000 plays**. The page reports entries written per second and the 99th percentile time per play. Ordinary traffic raises no alert.
2. Press **Cash-out with no play**. A player deposits 2,000, stakes 50 and redeems 1,900. A high-severity alert appears with the deposit and the payout as evidence.
3. Press **Four accounts, one device**. The fourth payout from the same device raises a ring alert on all four accounts.
4. Press **Bot burst** (60 plays in 300 ms), **Chargeback after payout** (a card payment reversed after the money left) and **Double-submitted payout**. The last one sends the same redemption twice: the second returns the first entry, and money moves once.
5. Click any player id in an alert to see every ledger posting for that player, with the idempotency key of each.
6. Press **Edit entry 0**. The chain check turns red and names the first entry whose content no longer matches its hash.

## Why it is built this way

- Money is never updated in place. Balances are the sum of postings, every entry nets to zero across accounts, and a play or payout that would overdraw a wallet is refused without writing anything.
- A repeated request with the same idempotency key returns the original entry. Retries from a flaky client or a replayed message cannot pay twice. A retry with a new key is a new request and is judged on the balance.
- The hash chain makes the history tamper-evident: edit or remove an old entry and verification fails at that entry.
- The rules are small and each one names the evidence it used, so an analyst can check a decision in seconds. The rules are plain thresholds on purpose, set in one place (`LIMITS` in `src/rules.ts`).
- Everything is synthetic. Each browser session gets its own ledger.

## Technical details

- TypeScript on Node 22 with type stripping (`node src/server.ts`, no build step). No runtime dependencies: `node:http`, `node:crypto`, and Server-Sent Events for the live view.
- `src/ledger.ts`: append-only ledger, idempotency index, hash chain and `verify()`. `src/rules.ts`: five streaming rules (play velocity, cash-out without play, shared-device ring, chargeback after redeem, return-to-player outlier). `src/sandbox.ts`: seeded traffic generator and the attack scenarios. `src/server.ts`: HTTP API (`/api/traffic`, `/api/scenario`, `/api/trace`, `/api/tamper`, `/api/stream`, `/health`).
- The throughput figure is measured in process on the host that serves the page, with one ledger in memory. It shows the cost of hashing and rule checks per event, not a production capacity claim; a production version would shard by player and persist to a database.
- Tests: `npm test` (node:test) covers idempotent replay, overdraw refusal, zero-sum entries, tamper and deletion detection, each rule, and the HTTP path. `npm run typecheck` runs tsc.
