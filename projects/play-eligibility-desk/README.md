# Play Eligibility Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://play-eligibility-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A betting site has to decide on every single bet whether this customer may play right now:
identity, age, login, location, self-exclusion and loss limit. This desk makes that decision,
gives every reason for it, and stays safe when an outside vendor does not answer.

**Live demo: [play-eligibility-desk-demo.tanglement.dev](https://play-eligibility-desk-demo.tanglement.dev)**

All customers are invented, and no money moves.

![A bet on an account close to its limit, allowed, with all eight checks listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/play-eligibility-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Check bet**. The $25 bet on `A-1001` is **ALLOWED**. Eight rules read **PASS**, and its open stakes rise to $25.00.
2. Press **Send same request again**. The note says this repeats an earlier request, and open stakes stay at $25.00.
3. Press the row `A-1002`, set **Stake in dollars** to 40 and press **Check bet**. It is **BLOCKED**: only $30.00 of the weekly loss limit is left.
4. Press the row `A-1001`, set the stake back to 25, choose **Location vendor is down** under **Vendor condition** and press **Check bet**. The bet is **HELD** after 3 tries.
5. Choose **All vendors healthy**, press **Self-exclude customer**, then **Check bet**. The next bet is **BLOCKED**.

## What it does

| Part | What it does |
|---|---|
| Customer accounts | Six accounts, each with its limit, losses, open stakes and room left |
| Place a bet | Location, stake and a vendor fault to switch on |
| Decision | Allowed, blocked or held, with the result and detail of every rule |
| Decision log | The latest 15 answers |
| Events waiting for other services | What other systems would be told: bets decided and customers self-excluded |

## Why it is built this way

- **No answer is not a yes.** Each vendor call gets 250 ms and 3 tries. If it still has no answer, that rule is unknown and the bet is held. A known failure still blocks.
- **Every rule runs.** The check does not stop at the first failure, so a support agent sees all the reasons at once.
- **A recent repeat does not reserve twice.** Each request carries an `Idempotency-Key`. While its decision is among the newest 200, the same key gives back the stored answer, and the same key with a different bet is refused. After that, a repeat is checked as a new bet and can reserve again.
- **Parallel bets cannot pass the limit together.** The account row is locked while the bet is decided and the stake reserved. A test sends 8 bets of $10 at once to an account with $30 left, and exactly 3 are allowed.
- **A slow vendor does not hold the lock.** Vendors are called before the row is locked, so other bets on the account are not stalled.

![A bet held because the location vendor did not answer after 3 tries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/play-eligibility-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] -->|bet with a key| A[Spring Boot API]
  A --> V[Location and watchlist stand-ins]
  V -->|answer or unknown| R[Rules]
  A -->|locks the account row| R
  R -->|one transaction| D[(PostgreSQL)]
  D --- T[Accounts, decisions, outbox]
```

## Stack

| Layer | Choice |
|---|---|
| API | Java 21, Spring Boot 3.3, virtual threads for vendor calls |
| Data | PostgreSQL through Spring's `JdbcClient` |
| Page | one HTML file with no build step |
| Build | Gradle |
| Tests | JUnit against a real PostgreSQL |

## Run it

Needs JDK 21, Gradle 8.10 and a PostgreSQL database. The address must name a user. The app empties and refills its three tables each time it starts.

```bash
export DATABASE_URL=postgres://app@127.0.0.1:5432/postgres
gradle test
gradle bootRun   # opens on port 8080
```

## Technical details

- **Loss limit:** open stakes count against the weekly limit, because each of them can still be lost.
- **Events:** each decision and its event are saved in the same transaction, in an outbox table. The app has no publisher that reads it.
- **Rules:** `Rules.java` has no database or network code, and is tested on its own. The page offers seven states, and the sample operator is licensed in six of them.
- **Limits:** a stake is $1 to $10,000. The newest 200 decisions and 200 events are kept.
- **Privacy:** there is no sign-in, and everyone shares the same six sample accounts. **Reset sample data** restores them.
- **Tests:** they cover repeats, a slow vendor, a dead vendor, parallel bets, self-exclusion and the loss limit.
- **Not included:** sign-in, real identity, location or watchlist vendors, and payments. The state list is a sample, not legal advice.
