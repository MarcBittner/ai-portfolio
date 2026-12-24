# Grant Payment Mismatch Tracer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://grant-payment-mismatch-tracer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-E76F00)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![H2](https://img.shields.io/badge/H2-in_memory_SQL-1021FF)](https://www.h2database.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A foundation's grant money passes through four services: awards, payments, finance and board
reporting. Three of them check their own rows and pass, yet the four totals disagree. This app follows every
grant across all four, names the point where the amount changed, and replays the year with the
fix.

**Live demo: [grant-payment-mismatch-tracer-demo.tanglement.dev](https://grant-payment-mismatch-tracer-demo.tanglement.dev)**

The foundation, the grants and the payments are invented.

![Four totals that disagree, and one grant traced to the service that changed it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grant-payment-mismatch-tracer/docs/main.webp)

## Try it

1. Open the page. The banner says 4 of 5 grants do not reconcile, and the table shows where each one breaks.
2. Click **G-102**, the second grant. The trace shows $45,000.00 awarded and $60,000.00 scheduled, marked "changed here", because the payments service never applied the amended award.
3. Tick **Rebuild the schedule from the newest award version**. That grant now matches, and 3 of 5 are left. Tick the other three boxes and all 5 reconcile.
4. Press **Run 200 replays**. The year is replayed with messages shuffled and repeated, and all 200 replays reconcile.
5. Untick **Post each payment once** and press **Run 200 replays** again. Only 31 of the 200 reconcile, and the page names the first replay that failed and the grant it left wrong.

## What it does

| Part | What it does |
|---|---|
| Totals by service | Awarded, scheduled, posted and reported, with a mark where the sum changes |
| Grants | Each grant's four amounts, and the first boundary where they differ |
| Trace | One grant step by step, the cause in plain words, and every message about it |
| Fix it at the boundary | Four fixes to switch on, each with a decision record: what, why and cost |
| Messy delivery | The whole year replayed 200 times with out-of-order and repeated messages |
| Own checks | What three of the services check by themselves, and the SQL query that compares all four |

## Why it is built this way

- **The comparison sits outside the services.** The checks in payments, finance and reporting all pass while the totals disagree, and awards has no check. One SQL query lines up the rows of all four by grant.
- **Causes are read from the data.** The trace looks at what each service holds, such as a schedule built from an old award version or a payment posted twice. It knows four kinds of fault. A schedule that is wrong for any other reason would be put down to rounding.
- **Each fix sits where the money changed.** A test turns on one fix at a time and checks that it closes its own grant and no other.
- **A fix has to survive bad delivery.** Messages can arrive late or twice, so a single tidy run proves little. With any one fix removed, a test shows that some of the 200 replays fail.
- **Money is whole cents.** Amounts are integers, and leftover cents from a split go to the first installments.

![Three fixes on and one off: the replays show the missing one still matters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grant-payment-mismatch-tracer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Awards] -->|award events| P[Payments]
  P -->|released payments| F[Finance ledger]
  F -->|postings| R[Reporting]
  A & P & F & R --> D[(H2, one per request)]
  D -->|reconcile query| S[Spring Boot API]
  S --> B[React page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.3 |
| Data | H2, an SQL database held in memory |
| Page | TypeScript, React 18, Vite |
| Tests | JUnit and Vitest |

## Run it

Needs Java 21, Gradle 8.10 and Node 22. Run from this folder.

```bash
cd web
npm ci
npm test
npm run build -- --outDir ../src/main/resources/static --emptyOutDir
cd ..
gradle test
gradle bootRun   # http://localhost:8080
```

## Technical details

- **The four faults:** shares rounded to whole dollars, an amendment nobody handled, a payment message delivered twice, and an evening payment on June 30 dated in UTC, which puts it in the next fiscal year.
- **One process:** the four services are parts of one program that pass messages in memory. No message broker is included.
- **Privacy:** nothing is saved. Each request builds a fresh database, so visitors do not affect each other, and no personal data is asked for.
- **Data:** five grants for one foundation whose fiscal year runs July to June. The replays use fixed seeds, so the counts repeat.
- **API:** `GET /api/books`, `GET /api/grants/{id}` and `GET /api/stress`, each with a `fixes` list. An unknown fix gets a 400 and an unknown grant a 404.
- **Tests:** each fault, each fix, the services' own checks, the 200 replays, splits that keep every cent, the API, and the page's totals.
- **Not included:** separate deployments, sign-in, saved data, and real payments.
