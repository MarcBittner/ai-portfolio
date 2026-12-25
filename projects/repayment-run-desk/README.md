# Payday repayment run desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repayment-run-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A money app lends small advances and takes them back on payday. Taking the money at the
wrong moment can overdraw someone, and taking it twice is worse. This page runs one day of
collections and shows what happened to each member and why.

**Live demo: [repayment-run-desk-demo.tanglement.dev](https://repayment-run-desk-demo.tanglement.dev)**

All members, balances and transactions are invented, and no money moves.

![The repayment run with each member's status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repayment-run-desk/docs/main.webp)

## Try it

1. Press **Reset data**, then **Run collections**. Two members read **Paid**, two **Moved to next payday**, one **Needs a person** and M-3004 reads **Bank did not answer**. The bank has received 4 debits.
2. Press **Run collections** again. The count stays at 4.
3. On the M-3004 row press **Check with bank**. The bank had taken the money, so it changes to **Paid** and the count stays at 4.
4. Click M-3002 to read the plain answer and the history for a member whose balance was too low.
5. Press **Query speed**, then **Measure the query**, to compare the same lookup with and without its index.

## Screens

| Screen | What it does |
|---|---|
| Today’s run | The six advances, their balances, status and the latest note |
| Member lookup | Why a member was charged or not, the history, and a button to move a due payment |
| Query speed | Time, rows read, pages read and plan for one query |

## Why it is built this way

- **The debit is written down before the bank is called.** It has a unique key from the member and the due date, so two runs at once send one debit. Limit: a reset or a restart clears that record.
- **No answer from the bank is its own state.** The page offers to ask the bank what happened instead of sending again. Limit: the bank here is a stand-in that keeps its record in memory.
- **A balance must leave a cushion.** The debit goes only when the balance covers the advance plus $20, and with 2 returned debits on record the run leaves it to a person. Limit: balances are fixed sample values.
- **The history lookup has an index that holds what it returns.** For one member PostgreSQL reads 20 rows of 100,000 through the index. Limit: times vary with the server.

![The query speed comparison with and without the index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repayment-run-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[React page] -->|REST| API[Spring Boot API]
  API --> Runs[Collection run and rules]
  Runs --> Bank[Stand-in bank]
  Runs --> DB[(PostgreSQL)]
  API --> Speed[Query comparison]
  Speed --> DB
```

## Stack

| Part | Used |
|---|---|
| API | Java 21, Spring Boot, JDBC |
| Database | PostgreSQL 16, Flyway migrations |
| Page | React 18, TypeScript, Vite |
| Tests | JUnit for the rule and the API, Vitest for formatting |

## Run it

You need JDK 21, Gradle, Node and Docker for the database. From this folder:

```sh
docker run -d -p 127.0.0.1:5432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16
export DATABASE_URL=postgres://postgres@localhost:5432/postgres
cd web && npm ci && npm run build && cd ..
gradle test
gradle bootRun
```

Then open http://localhost:8080. The tests and the app delete and refill the advance, debit and event tables there.

## Technical details

- **Run date:** fixed at March 6, 2026. There is no scheduler.
- **Speed test:** it runs `explain (analyze, buffers, format json)` for one member, first with index scans switched off for that transaction. No index is dropped.
- **Data:** it is reset when the app starts, and visitors of the live demo share it.
- **Container:** the image starts its own PostgreSQL unless `DATABASE_URL` is set.
- **Not included:** sign-in, a real bank connection and moving money.
