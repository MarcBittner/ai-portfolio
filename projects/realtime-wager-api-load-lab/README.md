# Real-time wager API load lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://realtime-wager-api-load-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)](https://openjdk.org/)

A betting service takes money on prices that change while people are still clicking. A
phone on a bad network may send the same bet twice. This lab shows how a backend can
debit that bet once, turn down an old price, and measure itself under load.

**Live demo: [realtime-wager-api-load-lab-demo.tanglement.ai](https://realtime-wager-api-load-lab-demo.tanglement.ai)**

All markets, prices and accounts are invented.

![Live odds, a wager and the retry storm result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-wager-api-load-lab/docs/main.webp)

## Try it

1. Press **Get token**. The line beside it shows the start of a token and the account balance in cents.
2. Press any price in the odds table. The reply appears below. With the stake left at 1000, an accepted wager shows HTTP 201, a wager id and the new balance. If the price moved first, you see HTTP 409 and the current price, and nothing is debited.
3. Press **Send 200 identical wagers**. One is accepted, 199 are counted as replays, and the debit is 2500 cents.
4. Press **Fire 40, wait one second, fire 40 more**. The limiter lets 20 through, answers 429 to 20, then lets 10 through after the second.
5. Press **Run load** to send one generated request set through both lock designs. The release bar is explained below.

## What it does

| Part of the page | What it does |
|---|---|
| Live odds and a wager | Four invented markets; a background feed changes at most one price at a time |
| Retry storm | Sends one wager 200 times at once on a separate copy of the ledger |
| Rate limit | Replays the limiter on a simulated clock |
| Load run and release bar | Runs one request set through two lock designs and prints both |
| Decisions and runbook | Four design decisions, four workstreams and three runbook entries |
| Live service health | Request counts and the check that balances plus stakes add up |

## Why it is built this way

- **A retried accepted wager is not charged again.** The server looks up the account and key before the rate limiter and before the debit. Limit: accepted keys live in memory, so a restart forgets them, and a refused wager is judged again when resent.
- **An old price is not charged.** A new wager whose price differs from the current one is not debited. It gets 409 with the current price if the token, key, stake and rate checks pass first. Limit: the price is compared once, and the feed may move it right after.
- **Money is kept in whole numbers.** Balances and stakes are integer cents and odds are integer thousandths. Limit: the lab debits stakes only, so there is no settlement or payout arithmetic to check.
- **Locks are split by account.** Each account maps to one of 64 locks. Limit: accounts that share a lock still wait for each other, and the load table on your machine may show the single global lock running faster.

The release bar judges the split-lock design only: expected counts, money kept, and a
99th percentile call time of 5 ms or less, counted in whole microseconds. The global-lock row is printed for comparison.

![The load run with both lock designs side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-wager-api-load-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] -->|HTTP| Server[Server]
  Feed[Price feed thread] --> Engine[Ledger engine]
  Server --> Engine
  Server --> Load[Load, storm and limiter runs]
  Load --> Scratch[Separate ledger copies]
```

## Stack

| Part | Used |
|---|---|
| Language | Java 21 |
| Web server | The HTTP server built into the JDK, on virtual threads |
| Page | One static HTML file with plain script |
| Storage | Memory only |
| Tests | A plain Java test class, no test library |

## Run it

You need JDK 21. From this folder:

```sh
mkdir -p out out-test
javac -d out $(find src/main/java -name '*.java')
cp src/main/resources/index.html out/
javac -cp out -d out-test src/test/java/lab/Tests.java
java -cp out:out-test lab.Tests
java -cp out lab.Server
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Access:** there is no sign-in. Anyone can ask `/api/token` for the token of any of the 2000 accounts. A token is the first 12 bytes of an HMAC-SHA256 of the text `acct:` and the account number, with a secret from `TOKEN_SECRET`, with a fixed demo secret when that is unset.
- **Limits:** a stake is at most 50000 cents, each account starts with 500000 cents, and the limiter holds 20 requests and refills 10 per second.
- **Load run:** the measured time is the in-process ledger call, not an HTTP round trip. One load run at a time is allowed; a second gets 429. The page offers 10000, 30000 or 100000 generated requests, plus retries.
- **Data:** visitors of the live demo share one ledger, and it resets when the service restarts.
- **Tests:** they cover input parsing, refusals, stale prices, the limiter, the retry storm, money under concurrent load and agreement between the two lock designs.
- **Not included:** a database, a message log for the price feed, settlement, payouts and more than one server.
