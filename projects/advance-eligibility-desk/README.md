# Cash advance eligibility desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://advance-eligibility-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

A money app offers small cash advances before payday. Members who are turned down write to
ask why, and the team wants to approve more of them without more late repayments. This page
shows each check behind a decision, writes the reply, and tries a new rule before it ships.

**Live demo: [advance-eligibility-desk-demo.tanglement.dev](https://advance-eligibility-desk-demo.tanglement.dev)**

All members, deposits and repayment history are invented.

![A declined member with each check and the reply to send](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advance-eligibility-desk/docs/main.webp)

## Try it

1. On the opening screen, press **Reset data**. The **Support inbox** shows member M-1002 as "Declined": only two paychecks have arrived.
2. Press **Connect payroll**. The member is now approved for $125 and the reply is rewritten. Press the button that reads "Send $125"; it changes to "$125 sent".
3. Click M-1005, whose direct deposit moved to another bank. Press **Connect payroll**: the payroll provider times out and nothing changes. Press it again and the member is approved.
4. Press **Test a rule change**, then **Run test**. The form lowers the income minimum to $1,100. The page says "Keep testing": more members are approved, but a rise in late repayment cannot be ruled out.

The demo data is shared, so another visitor can change it while you read.

## Screens

| Screen | What it does |
|---|---|
| Support inbox | Lists members who wrote in, with each case's checks and reply |
| Look up | Opens a member by ID, including the generated ones such as M-2001 |
| Test a rule change | Runs a new rule over the invented members and compares it with the live one |

## Why it is built this way

- **Bank pay has to repeat.** A source needs at least three deposits whose median gap is near 7, 14, 15 or 30 days, and among those the largest monthly amount wins. Swinging bank pay counts at its lower quarter. The limit: connected payroll replaces all this. Lines with words such as TRANSFER or REFUND in capitals are set aside, a filter that misses other spellings.
- **A decision is a list of checks.** Repeating paycheck, monthly income, overdrawn days and balance on payday each show what was seen and what is needed. The limit: the thresholds are fixed, and the balance check can also fail on the 15% cap or a missing current paycheck, which its two values do not show.
- **One member holds one advance.** A unique index on the member in the database refuses a second advance. A key sent again for the same member, after its advance is saved, returns that case. The limit: no money moves, and an advance is never closed until the data is reset.
- **A rule is replayed and split.** It is replayed on the whole set. Then a hash of the member ID makes two halves, one scored under each rule, with a 95% range on the difference. The limit: "Safe to ship" still allows lateness to rise by under 5 points, and the lateness range means little when a rule approves nobody.

![The rule test with the replay and split tables and its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advance-eligibility-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Spring Boot REST API]
  A --> R[Income, rule and split code]
  A --> D[(PostgreSQL)]
  A --> P[Simulated payroll provider]
```

## Stack

| Layer | Choice |
|---|---|
| API | Java 21, Spring Boot, JDBC |
| Database | PostgreSQL 16 with Flyway migrations |
| Page | React 18, TypeScript, built with Vite |
| Tests | JUnit for the rules and the API, Vitest for number formatting |

## Run it

Needs JDK 21, Gradle, Node 22 and an empty PostgreSQL database. Put your own values in
`DATABASE_URL`. The tests reset the data in that database. Then open port 8080.

```bash
cd projects/advance-eligibility-desk/web
npm ci
npm test
npm run build
cd ..
export DATABASE_URL=postgres://user:password@localhost:5432/dbname
gradle test
gradle bootRun
```

## Technical details

- **Privacy:** there is no sign-in, and visitors share one set of invented members.
- **Data:** 6 members written by hand and 600 generated from a fixed seed, with the date fixed at 2026-03-16. The Docker image starts its own PostgreSQL, so its data resets on restart. With your own `DATABASE_URL` the data stays until a reset or a test run.
- **Payroll:** a stand-in that answers from a fixed list. Its first call for M-1005 times out, once until a reset or restart.
- **Rule test:** it ignores connected payroll.
- **Tests:** they cover paycheck detection, the overdraft rule, payroll connection, the timeout, sending once, and the split verdict.
- **Not included:** real bank or payroll connections, moving money, and live experiment results.
