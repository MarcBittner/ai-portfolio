# Ledger with holds and settlement

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ledger-holds-settlement-core.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Elixir](https://img.shields.io/badge/Elixir-4B275F?logo=elixir&logoColor=white)](https://elixir-lang.org/)
[![Plug](https://img.shields.io/badge/Plug-HTTP-2f6f9f)](https://hexdocs.pm/plug/)

A bank's books must not lose, invent or double-count money. This app is a small version of
that core: money held before it settles, large transfers that wait for a second person,
interest, and a queue for payments that fail.

**Live demo: [ledger-holds-settlement-core.demo.tanglement.ai](https://ledger-holds-settlement-core.demo.tanglement.ai)**

The companies, accounts and amounts are invented.

![Accounts, holds and ledger entries after the guided steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ledger-holds-settlement-core/docs/main.webp)

## Try it

Visitors share one ledger, so press **Reset** first and run the steps in order.

1. Press **1 Fund both accounts**, then **2 Replay the same deposit**. The replay is marked as replayed and posts nothing.
2. Press **3 Place a $150 hold, then capture $100**, then **4 Overdraw past available**. The rest of the hold stays held, and the overdraw is refused.
3. Press **5 Transfer $250 (needs approval)**, then **6 Same person approves, then another approves**. The first approval is refused, the second posts the transfer.
4. Press **7 Processor webhooks: bad signature, fail, replay**, then **8 Retry the exception, accrue interest, deliver webhooks**. The log shows the bad signature, the failed settlement, the duplicate and the retry.
5. Press **9 Run 400 random operations**. The log reports the number of invariant failures.

## What it does

| Part | What it does |
|---|---|
| Guided path | Nine buttons that drive the API and log what came back |
| Accounts | Balance, held, available and sent-today money per account |
| Holds and approvals | Holds, and transfers that asked for a second person |
| Exceptions and outbound webhooks | Failed settlements and signed outgoing events |
| Ledger entries | The newest entries first |
| Invariants | Seven checks on the ledger |

## Why it is built this way

- **The log is only added to.** Money is whole cents, and each transaction has legs that net to zero. The log lives in memory, so a reset, a restart or a crash empties it.
- **One process writes.** Changes pass through a single `GenServer`, so two writes cannot interleave. This holds for one running node.
- **A repeated caller key posts nothing new.** After a deposit, transfer or hold succeeds, a valid request with the same key returns the first result, even if the amount or account differs.
- **A large transfer waits.** The name that asked for it cannot approve it. Names are typed text with no sign-in, and the hold routes can still capture or release its hold.
- **Random runs look for broken books.** Property tests and button 9 run random operations and check the invariants after each one.

![The exception queue and signed webhooks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ledger-holds-settlement-core/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] -->|JSON| R[Plug router]
  W[Processor event] -->|signature check| R
  R --> L[Ledger process]
  L --> K[Book: pure functions]
  L --> E[(ETS snapshot)]
  R --> E
```

## Stack

| Layer | Choice |
|---|---|
| Language | Elixir |
| Web | Plug with Bandit, Jason |
| Screen | One plain HTML page |
| Tests | ExUnit, with property tests |

## Run it

Needs Docker.

```bash
cd projects/ledger-holds-settlement-core
docker build -t ledger-core .
docker run -p 8080:8080 ledger-core
```

Then open http://localhost:8080 in a browser. Without Docker, with Elixir installed, run `mix deps.get` and `mix test`, then start it with mix run --no-halt.

## Technical details

- **Interest:** 4.50% a year on whole cents, with the part of a cent carried forward per account.
- **Limit:** each customer account may send $500 by transfer. The demo never starts a new day, so the total clears on reset or restart.
- **Webhooks:** events sent to `/webhooks/processor` are checked with HMAC-SHA256, and a repeated id of a well-formed event is ignored. The route behind the page buttons signs the event itself. The default secret is in the source, so set `WEBHOOK_SECRET` for anything real. Outgoing delivery is simulated: each event fails on its first delivery round and succeeds on its next, with nothing sent over the network.
- **Database:** `priv/schema.sql` writes some of these rules as PostgreSQL constraints. The demo does not run it.
- **Decisions:** short records are in `docs/decisions/`.
- **Privacy:** there is no sign-in, and visitors see each other's actions.
- **Not included:** real accounts, a payment processor, or durable storage.
