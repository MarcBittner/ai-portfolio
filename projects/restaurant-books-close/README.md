# Restaurant Books Close

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://restaurant-books-close-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin 1.9](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Ktor](https://img.shields.io/badge/Ktor-087CFA?logo=ktor&logoColor=white)](https://ktor.io/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A restaurant cannot close its month while a card payout is late, a charge came twice, or a
purchase has no category. This app puts sales, payouts, payroll and bank records into one set
of books, and asks a person only about what it cannot settle.

**Live demo: [restaurant-books-close-demo.tanglement.dev](https://restaurant-books-close-demo.tanglement.dev)**

The restaurants, vendors and figures are invented.

![The month with four things to settle](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restaurant-books-close/docs/main.webp)

## Try it

1. Press **Start over**. There are four things to settle: a purchase with no category, a possible duplicate, a short payout and a late payout.
2. Press **Send every feed again**. All 36 records are received a second time, and no new ledger entry is made.
3. Press **Deliver the late bank deposit**. The late payout is matched and moves to the settled list.
4. Press **Same charge, keep one**, then **Book as chargeback**, then **Approve category**. Now press **Close the month**, and November 2026 is closed.
5. Open **For other teams**. Press **Post a gift card sale**, then **Reuse its reference with a new amount**. The second call is refused with code 409.

## Screens

| Screen | What it does |
|---|---|
| To close | What a person still has to settle, and what is done |
| Payouts | Each card payout beside the bank deposit it matched |
| Ledger | The entries, newest first, with debits and credits |
| Categories | How often the category model was right, and which categories it may post alone |
| For other teams | Sample calls from another product, with the answer |

## Why it is built this way

- **Sending a record again adds no entry.** Each record is kept under its source and number, with a hash of its contents. The same number with new figures is flagged, and the first version stays. A copy under a new number is caught only for bank charges with the same text and amount within two days.
- **The database guards the ledger.** It refuses an entry that does not balance, a change or deletion of a posted row, and a new entry in a closed month. The guard has a gap: someone with direct database access can still add balanced lines to an old entry, or empty the tables.
- **Unmatched payouts and deposits are tried again after each delivery.** Order of arrival can still change the result: a short match is taken at once and not looked at again. A deposit counts as a match up to 3 days after the payout, and up to $100 short. A payout split over two deposits is not handled.
- **The model posts alone only where it proved itself.** A category needs 95% right on test lines and at least 5 suggestions. Repairs scored 8 of 11, so a person decides. The test lines are generated and cleaner than real bank text, so the scores say little about real use.

![The categories and which ones a person decides](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restaurant-books-close/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Sales, payout, payroll and bank feeds] --> B[Books: book and match]
  T[Other teams] -->|POST /api/ledger/entries| L[Ledger]
  B --> C[Category model]
  B --> L
  L --> D[(PostgreSQL with triggers)]
  W[React page] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Kotlin 1.9 on JDK 21, Ktor |
| Data | PostgreSQL through JDBC and HikariCP |
| Page | React 18 and TypeScript, built with Vite 6 |
| Category model | A small word-count classifier written in Kotlin, not a language model |
| Tests | JUnit and Vitest |

## Run it

Needs JDK 21, Gradle 8, Node 22 and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
cd projects/restaurant-books-close/web
npm ci
npm test
npm run build
cd ..
gradle test
gradle run
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Privacy:** there is no sign-in. Visitors share the books, and anyone can press reset.
- **Money:** amounts are whole cents, so there is no rounding in the ledger.
- **Writers:** one database lock lets one writer in at a time. That is easy to reason about, and it limits speed.
- **Late records:** a record for a closed month is posted in the next open month, with a note.
- **Data:** the sample month comes from code.
- **Tests:** they run against PostgreSQL and cover repeated, shuffled and parallel deliveries, the database refusals, the close, late records and the call for other teams.
- **Not included:** links to a real bank or card processor, sign-in, more than one business, and schema migrations.
