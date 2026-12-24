# Reimbursement Ledger Core

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reimbursement-ledger-core-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-orange)
![Spring Boot 3.3.5](https://img.shields.io/badge/Spring_Boot-3.3.5-6DB33F?logo=springboot&logoColor=white)
![H2](https://img.shields.io/badge/H2-database-1021FF)

An employer pays into an account, and members get money back for insurance they bought. The
people who run this must be able to say where each cent is, even after a retry or a returned
payment. This app keeps that record as balanced bookings and compares it with a bank statement.

**Live demo: [reimbursement-ledger-core-demo.tanglement.dev](https://reimbursement-ledger-core-demo.tanglement.dev)**

The employer, the members and the money are fictional.

![The sample day with three reimbursements, the balances and the ledger](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reimbursement-ledger-core/docs/main.webp)

## Try it

1. Press **Load the sample day**. Two reimbursements are SETTLED and one is RETURNED. Below the balances the page says "Trial balance 0.00" and "consistent".
2. Press **Send the same deposit again**. The first answer comes back with "Idempotent-Replay: true", and the ledger gets no new line. Press **Same key, different amount**. The answer is `KEY_REUSED`.
3. Press **Create reimbursement**, then **Settle it now (illegal)**. The answer is `ILLEGAL_TRANSITION` and names the state that is needed. Press **Take the next allowed step** three times. The reimbursement goes through APPROVED and SENT to SETTLED.
4. Press **Approve 9,000.00**. The answer is `INSUFFICIENT_FUNDS`. Press **Edit an entry**. The database blocks the change.
5. Press **One line 1.00 short** twice. The same difference is found each time, and "breaksOnFileForRun" stays at 1.

## What it does

| Part of the page | What it does |
|---|---|
| Load a day | One deposit and three reimbursements, taken through the usual steps |
| Walk a payment state | Creates a reimbursement and moves it one step at a time |
| Reconcile the day | Matches settlements with a clean bank statement or one of four faulty ones |
| Account balances | Balance per account and a consistency check |
| Ledger transactions, newest first | The last 25 bookings with their entries |

## Why it is built this way

- **A booking that does not balance is refused.** The code adds up the entries before it writes them, and the sum must be zero. This check is in `Engine.java` and not in the database, so a program that writes to the tables directly could get around it.
- **A retry does not pay twice.** A request that changes money needs an `Idempotency-Key`. The first successful answer is stored with it and sent back on a retry. A refused request is not stored, so its key can be used again.
- **Entries are not edited.** A database trigger blocks a change or a delete of an entry, and a correction is a new booking in the other direction. The trigger protects the entries only. The reset button drops the whole database, because this is a sandbox.
- **A payment cannot skip a step.** Each action lists the states it may start from. Money moves in the same database transaction as the state, so one does not change without the other. The app takes changes one at a time inside one process. A second copy of the service would need its own locking.
- **A repeated bank check does not repeat its findings.** A difference is stored once per day, statement type, reference and kind. The statement is made from the ledger itself, with a fault added on purpose. It is not a real bank file.

![An attempt to edit a ledger entry, refused, above the reimbursements and the balances](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reimbursement-ledger-core/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] -->|JSON and Idempotency-Key| A[Api]
  A --> E[Engine: keys, states, bookings, bank check]
  E --> D[(H2 in memory: accounts, transactions, entries)]
  T[NoMutate trigger] -->|blocks edits of entries| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML file |
| Service | Java 21, Spring Boot 3.3.5, plain SQL through JdbcTemplate |
| Data | H2 in memory, in its PostgreSQL mode |
| Tests | JUnit |

## Run it

Needs JDK 21 and Gradle. No database server is needed. The first `gradle` line runs the tests and builds the file that the last line starts.

```bash
cd projects/reimbursement-ledger-core
gradle test bootJar
java -jar build/libs/app.jar
```

Then open port 8080 on your machine.

## Technical details

- **Money:** amounts are whole cents in US dollars, from 1 cent to 1,000,000.00 dollars per request.
- **Data:** the database is in memory, so a restart clears it. Visitors to the live demo share one ledger, and one person's reset clears it for the others.
- **API only:** cancelling a reimbursement, a bank return and sending a returned payment again have no button. They are actions of `POST /api/reimbursements/{id}/{action}`.
- **Reverse the deposit:** after the sample day this button is refused, because part of the money is already held or paid out.
- **Tests:** they cover balance, retries, missing keys, the order of steps, funds, reversals, the blocked edit and the bank check.
- **Not included:** sign-in, a real bank connection, other currencies, and a run against a PostgreSQL server.
