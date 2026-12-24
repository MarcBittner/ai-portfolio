# Article Vitals Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://article-vitals-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A news site puts out several releases in one morning, and the article pages get slow. Taking back
the latest release is a guess. This app measures what each release did to the pages it touched,
undoes one, and checks the second attempt before it ships.

**Live demo: [article-vitals-release-desk-demo.tanglement.dev](https://article-vitals-release-desk-demo.tanglement.dev)**

All readers, releases, teams and names are invented.

![Page speed by page type and four releases, with one marked as the cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/article-vitals-release-desk/docs/main.webp)

## Try it

1. Read the first table. Article pages paint their main content after 4.00 seconds, against a budget of 2.50, and their layout jumps too much. The other page types are within budget.
2. Press **Measure each release**. The 07:35 ad stack release added 1.93 seconds and is marked "Cause". The latest release is not.
3. Press **Switch off flag** on that release. Article pages drop to 2.20 seconds, and the page reports 235 minutes to restore.
4. In the review, press **Apply requested changes**. **Approve design** stays disabled until you choose a **Human reviewer**.
5. In the last table, pick someone on call for the one team that has nobody. **Reset the morning** starts again.

## What it does

| Part of the page | What it does |
|---|---|
| Core Web Vitals | Loading, tap response and layout shift for four page types |
| Releases today | The effect of each release, and a button to undo it |
| Review the fix | Eight checks on the second attempt |
| Delivery and ownership by team | Deploys a week, lead time, failure rate, time to restore and who is on call |

## Why it is built this way

- **A release is judged on the pages it touched.** The change on other pages over the same minutes is taken off, so a slowdown of the whole site is not blamed on it. Limit: another fault that hits only those pages in the same period is blamed on the release.
- **The latest release is not the default suspect.** Each release is measured between the one before and the one after. Limit: two releases close together leave few readers to measure, and the app does not warn about it.
- **Undoing the wrong release does not count as a fix.** The article pages stay over budget and the page says so. Limit: the team table is already wrong by then. It adds a failed ad stack release with 235 minutes to restore after the first undo, right or wrong.
- **AI-written code needs a named reader and a test.** Approval stays closed until the checks pass. Limit: the name comes from a list, and nothing proves that this person read the code. The page has one fixed proposal, not a real pull request.

![The review with failed checks, before the changes and a human reviewer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/article-vitals-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Generated reader samples] --> A[Attribution]
  A --> D[Desk page in React]
  D -->|undo a release| T
  R[Review checks] --> D
  S[Team scorecard] --> D
  A --> J[Report as JSON]
  S --> J
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 and React 19 |
| Measuring | `lib/attribution.ts`, with no library |
| Data | Samples generated from a fixed seed in `lib/traffic.ts` |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/article-vitals-release-desk
npm ci
npm run typecheck
npm test
npm run build
npm start   # http://localhost:3000
```

## Technical details

- **Privacy:** your changes stay in the browser tab. There is no sign-in and no database, and the app's own code sends nothing to a server.
- **Measure:** the budgets are 2,500 ms, 200 ms and 0.1, read at the 75th percentile. A release is the cause when it adds more than a quarter of a budget.
- **Limits:** the after-rollback numbers come from the same generator with that release taken out. They show the method, not a real recovery.
- **Data:** one sample a minute for each page type, from 05:00 to 11:30. The release history of the teams is made up as well.
- **API:** `/api/report` gives the measured releases and the team scores as they were before a rollback.
- **Tests:** 6 tests cover the percentile, the blamed release, the right and wrong rollback, the review and the team score.
- **Not included:** real reader data, real flags or rollbacks, alerts, and any AI model.
