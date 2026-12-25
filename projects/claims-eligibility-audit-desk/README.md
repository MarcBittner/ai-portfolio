# Claims and eligibility desk for a health plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claims-eligibility-audit-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

People who keep health-plan claims correct need to find claims that will bounce, spot wrong
amounts, and see who looked at which patient. This desk does that, and also shows a database
change made in steps, with a way back.

**Live demo: [claims-eligibility-audit-desk.demo.tanglement.ai](https://claims-eligibility-audit-desk.demo.tanglement.ai)**

The members, claims and plans are invented.

![The claims list with masked patient names](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-eligibility-audit-desk/docs/main.webp)

## Try it

1. On **Claims and PHI**, type a reason of at least 10 characters, not counting outer spaces, and press **Reveal** on three claims. The third shows "ALERT raised".
2. Open **SQL reporting** and press **Claims with no eligibility on the date of service**. Then press the proposal named **Clean up duplicate claims**. The page lists why it was blocked.
3. Open **Safe migration**. Press **expand**, then **backfill** three times, then **try cutover now**. It is refused because 4 members still have no plan. Press **resolve**, **cutover**, then **rollback**.
4. Set **Acting as** to `compliance_auditor` and open **Audit and alerts**. Read the alert and its steps, then press **Try to edit row 1**. The database answers that audit rows are append-only.

## Screens

| Screen | What it does |
|---|---|
| Claims and PHI | Lists the 25 newest matching claims, marks missing eligibility, and reveals a patient for a stated reason |
| SQL reporting | Runs four fixed reports, four sample agent queries, or your own SQL through a gate |
| Safe migration | Moves plan names from free text into a plans table in steps |
| Audit and alerts | Shows the last 40 audit entries, the chain check and alerts |

The reports cover claims with no eligibility, procedures missing a prior authorization, wrong or
duplicate amounts, and paid totals by plan.

## Why it is built this way

No model is called anywhere in this demo.

- **Your own SQL runs against a throwaway copy of three views.** The views are copied into a new in-memory database that holds no member names or birth dates. Limit: claim references contain the member's number, so a row can be matched to a claim on the first screen.
- **A gate reads the query first, and plain code decides.** It reads and runs the first 2,000 characters, and there it refuses a second statement, write keywords, comments and the `members` and `audit` tables. Limit: it matches words, so a quoted or comma-joined table name can slip past. The copy is what keeps names out.
- **A cutover is refused while a member has no plan.** It also compares row count and paid total between the old and new read paths. Limit: after **contract** the old column is gone and there is no rollback.
- **Triggers refuse UPDATE and DELETE on audit rows, and each row after the first carries the hash of the one before.** Changing the time, actor, action or detail of a row breaks the chain. Limit: removing the newest rows, or rewriting rows along with their hashes, goes unnoticed, and **Reset data** drops the trail.

![The audit trail with an alert and its steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-eligibility-audit-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|role and session headers| S[server.ts on node:http]
  S --> D[(SQLite in memory, one per page load)]
  S --> G[sqlgate.ts] --> C[(throwaway SQLite copy of the views)]
  D --> C
  S --> M[migration.ts] --> D
  S --> A[audit.ts hash chain] --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node.js, `node:http` |
| Page | React, bundled with esbuild |
| Data | SQLite through `node:sqlite` |
| Tests | `node:test`, plus type checks for server and page |

## Run it

Needs Node.js 22.13 or later.

```bash
cd projects/claims-eligibility-audit-desk
npm ci
npm test
npm run typecheck
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Roles:** `care_coordinator` can reveal and run fixed reports. `billing_analyst` can also run SQL and migrate. `compliance_auditor` can run SQL and read the audit trail, and may not reveal.
- **No sign-in:** the role is picked in the page and sent as a header, so this shows the rules, not who a person is.
- **What is logged:** reveals, an auditor's refused reveal of a claim, report runs, SQL run or blocked, migration steps done or refused, the row-edit check and alerts. A short reason from a role that may reveal, a role without SQL or migration rights, and viewing the list are not logged.
- **State:** each page load gets its own database. A later request clears it once it has been idle for 30 minutes, and at 60 open the earliest created is dropped.
- **Limits:** query results stop at 100 rows. There is no time limit on a query, so a heavy one holds up the server.
- **Data:** generated from a fixed seed, with 120 members and planted problems.
- **Tests:** reports, planted problems, the claims view without names, migration order and rollback, the hash chain, the alert, the gate and several HTTP routes.
- **Not included:** a payer connection, real authentication and stored data.
