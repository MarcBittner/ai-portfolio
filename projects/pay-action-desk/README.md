# Pay action desk: approve changes to someone's pay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pay-action-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A personnel office handles changes that move someone's pay: a promotion, a new housing
allowance, a special duty. This app holds each change until the order is attached and an
approver has decided it, works out the back pay, and posts approved changes to the pay run when they fall due.

**Live demo: [pay-action-desk.demo.tanglement.ai](https://pay-action-desk.demo.tanglement.ai)**

All people and figures are invented.

![Queue of pay actions with one open for a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-action-desk/docs/main.webp)

## Try it

1. Load the page, which starts you as **Clerk**, and press **Reset sample data**. Open PA-1003: **Submit for approval** is disabled, and the screen asks for the promotion order.
2. Press **Attach document**, then **Submit for approval**. The status reads "Waiting on approval".
3. Press **Approver**. The panel shows the back pay days and the amount due. Press **Approve**.
4. Open PA-1004. **Approve** is disabled, because this approver submitted it.
5. Press **Payroll**, then **Run pay**. A message says how many actions were posted and the total. Press **Run pay** again: it says the period was already run.

## What it does

- **Queue:** each action with its member, change, effective date, an amount worked out for this period, and status. You can filter by status.
- **Action detail:** monthly change, back pay days, the amount due, what blocks the action, and its history.
- **New pay action:** a clerk picks a member, type, new monthly amount and date, sees the pay impact, then creates a draft.
- **Return to clerk:** an approver can send an action back with a reason.
- **Pay run:** payroll posts approved actions that start by the end of this month and updates each member's pay record.

## Why it is built this way

- **The API enforces the role, document and second-person rules.** A disabled button only explains why. In this demo anyone can switch roles, so it shows the rules, not real separation of people.
- **A decision must send the current version.** Each action has a version number for attaching, submitting, approving and returning. A reset starts the numbers again. The pay run raises the number but does not check it.
- **A period is paid once.** The pay run claims the period with a database key, in the same transaction that posts the money. If it fails, the claim is rolled back. **Reset sample data** clears the record. An action approved after the run waits for a later period.
- **Back pay can be checked by hand.** Money is in whole cents and each month counts as 30 days. Real payroll rules may differ.

![An approver blocked from deciding their own submission](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-action-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Angular app] -->|JSON with a signed token| S[Node server]
  S --> H[API handler]
  H -->|SQL through pg| D[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| Web | TypeScript, Angular with standalone components and signals |
| API | JavaScript on Node, a handler that takes an API Gateway style event |
| Data | PostgreSQL through `pg`, with parameterised SQL |
| Tests | The Node test runner against a real PostgreSQL |

## Run it

Needs Node 22 and a PostgreSQL database that you can throw away: the tests and each start replace its data with the samples.

```bash
export DATABASE_URL=postgresql://user@localhost:5432/scratch
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Sign-in is a demo:** picking a role returns a signed token that expires after one hour. A real system would take identity from a sign-on provider.
- **Data:** resets when the server starts and when a signed-in visitor presses **Reset sample data**. Visitors share it.
- **Limits on a new action:** the amount is from $0 to $50,000 a month and differs from the current one, the effective date is no more than 12 months before the start of this month, and a member can have one open action for each pay item.
- **Tests** cover the back pay arithmetic, token checks, the document and second-person rules, old versions, the pay run and input checks. CI also builds the web app.
- **Container:** the image starts its own PostgreSQL unless `DATABASE_URL` is set.
- **Not included:** real sign-in, schema migrations, file upload (attaching only records that the document exists) and browser tests.
