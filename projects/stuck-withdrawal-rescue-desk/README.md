# Stuck withdrawal rescue desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stuck-withdrawal-rescue-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-b07219)](https://openjdk.org/)
[![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A customer's crypto withdrawal does not arrive, and support asks for it to be sent again. That can
pay the customer twice, because the first payment may only be asleep. For the engineer on call, this desk shows what holds
up the queue, refuses the retry that could pay twice, and signs the safe one.

**Live demo: [stuck-withdrawal-rescue-desk-demo.tanglement.dev](https://stuck-withdrawal-rescue-desk-demo.tanglement.dev)**

All customers, amounts and the DUSD token are invented. The chain is a private Ethereum node inside the app.

![One withdrawal is stuck on nonce 3 and four wait behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-withdrawal-rescue-desk/docs/screenshot.png)

## Try it

Visitors share the desk, and the sample comes back after 20 minutes without one. Press **Reset sample data** first. A nonce is a transaction's serial number in its wallet.

1. W-2004 is stuck on nonce 3. Press **Send again**. It is refused. Press **Show what would happen**: the node plays the second payment and counts 2 payments, 36,000 DUSD instead of 18,000.
2. Press **Speed up**. A second signature appears on the same nonce with a higher fee.
3. Our node has also lost W-2007. Press **Next safe step**, then **Mine 1 block**. All 5 waiting payments are in a block, but the ledger still reads 3.
4. Press **Replace last block**. The chain drops that block and the 5 payments with it. Press **Next safe step** to send the same bytes again.
5. Press **Mine until final**. **Payments on chain** and **Booked in the ledger** both read 8, and **Paid twice** reads 0.

![The rehearsal: a second payment pays the customer twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-withdrawal-rescue-desk/docs/detail.png)

## What it does

| Part | What it does |
|---|---|
| The hot wallet's queue | Payments in nonce order, with the ones that need a move marked |
| What you can do | Judges four moves for one withdrawal, with the reason |
| Is everyone paid once? | The token contract's log against the ledger |
| The chain | Mines or replaces a block, and sets base fee, fee ceiling and blocks until final |
| New withdrawal | Your payee and amount, with a lost answer or a stopped worker if you like |
| Check your own queue | Judges a pasted list by the same rules, and marks the moves that would pay twice |

## Why it is built this way

- **"Not found" does not mean dead.** A node drops a cheap transaction, but its signed bytes stay valid until the nonce is used. **Send again** opens only when another transaction has used the nonce and is final, which means as many blocks deep as you set.
- **The database holds the same rule.** A partial unique index refuses a second nonce while the first can still pay or has paid. It does not see payments signed elsewhere.
- **Written down before it is sent.** A signature is committed first, then sent. After a stopped worker or a lost answer the desk asks the node for the hash it already knows. A restart here reloads the sample.
- **The signer does not trust its caller.** It gets a nonce, a kind and a fee, and reads payee and amount from the record. The browser then reads the signed bytes with a second library, ethers. Here the signer is a class in the same process.
- **The ledger waits for final blocks.** It books on the `paid` event, once per withdrawal, even if the event is delivered twice. A deeper replaced block would leave a wrong entry.

## Architecture

```mermaid
flowchart LR
  B[Browser, ethers] --> A[Spring Boot API]
  A --> R[Rules]
  A --> S[Signer]
  A --> D[(PostgreSQL)]
  A -->|web3j| N[anvil, private Ethereum node]
  D -->|outbox| E[Event log or Apache Kafka]
  E --> L[Ledger] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Service | Java 21, Spring Boot 3.5, web3j, OpenTelemetry SDK |
| Data | PostgreSQL through Spring JDBC |
| Chain | anvil, and a small Solidity token in `contracts/DemoDollar.sol` |
| Events | Outbox table, Apache Kafka client when `KAFKA_BOOTSTRAP` is set |
| Screen | TypeScript, Vite, ethers |
| Tests | JUnit, Vitest |

## Run it

Needs Docker. The tests need Java 21, Node 22 and PostgreSQL.

```bash
docker build -t stuck-withdrawal-rescue-desk .
docker run --rm -p 8080:8080 stuck-withdrawal-rescue-desk
```

```bash
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
cd web && npm ci && npm test && cd ..
gradle test
```

## Technical details

- **Fees:** a replacement raises both fees by at least 10%, up to your ceiling.
- **API:** described in `/openapi.yaml`. An outdated press gets 409, also after a reset. A repeated `Idempotency-Key` returns the first withdrawal. On-call steps: `docs/runbook.md`.
- **Tracing:** one trace per withdrawal, shown on the page. `OTEL_EXPORTER_OTLP_ENDPOINT` sends it to a collector.
- **Kafka:** the live demo uses a built-in event log. A test runs the Kafka path against an embedded broker.
- **Tests:** the API against a real node and database, with a replaced block, a dead node and 20 presses at once.
- **Privacy:** a pasted queue is not stored. Other visitors see a new withdrawal until the next reset.
- **Limits:** the key is random, held in memory and replaced at each reset. One wallet, token and service instance.
- **Not included:** sign-in, an HSM or MPC signer, a real network.
