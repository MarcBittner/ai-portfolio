# Learner exit settlement

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://learner-exit-settlement-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A learner leaves a program in the middle of the term, and the notice comes three weeks late. Until then the family's
learning wallet kept paying. This desk works out what the program earned, decides what happens to each open purchase,
asks a person who covers the gap, and then closes the wallet. If a worker dies on the way, the next
one finishes without paying twice.

**Live demo: [learner-exit-settlement-demo.tanglement.dev](https://learner-exit-settlement-demo.tanglement.dev)**

The learners, programs and purchases are invented. The bank and the vendor are simulated.

![One case: earned, spent, the gap, and who may cover it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/learner-exit-settlement/docs/screenshot.png)

## Try it

1. Three of five cases are settled already. Open the case **L-2041**. The program earned $315.32, but $712.50 is spent or promised, so $397.18 is missing.
2. Press **Let the family spend $25 now**, write a reason and press **Approve and settle**. The desk refuses, because the case changed meanwhile. It now suggests billing the $25 to the family.
3. Press **Approve and settle** again. The vendor has already shipped the art kit, so the gap grows past what you approved and the worker stops.
4. Tick **Pull the plug** and press **Approve and settle**. The bank takes the money, and the worker dies before it writes that down. Wait for its lease to end and press **Start a new worker**.
5. Open **Bank requests**. The payment was asked for twice and paid once. Then try **Enter my own case** on the first page.

## What it does

| Part | What it does |
|---|---|
| Cases | Settles the simple exits by itself and says why the others need a person |
| Earned | By day, by month started, or in full if the learner was enrolled on a count day |
| What was bought | Pays, declines, cancels or stops each one, with the reason beside it |
| Who covers the gap | The program, or a bill to the family, with the amounts for each choice |
| Records | History, every booking, every bank request, checks, and a text file to download |
| Your own case | Takes your dates, rule and purchases |

## Why it is built this way

- **An approval belongs to one version of the case.** If money moves between reading and pressing the button, nothing is approved. Limit: even a small change means looking again.
- **The bank gets the same key every time.** A worker that takes over does not know whether the last payment went through, so it asks again with the same key. Limit: this works only with a bank that remembers keys.
- **A stopped worker cannot come back and write.** Each worker holds a lease of 4 seconds, and each step checks under a lock who owns the case. Limit: a person starts the next worker here. A live system would do that on a timer.
- **The database guards the books.** A booking that does not add up to zero is refused at commit, and booked lines cannot be changed. Limit: the demo deletes the books of a visit when it clears that visit, and a database administrator can switch the rules off.
- **A bill to a family is a person's decision.** A gap with a purchase after the notice waits for a person, and so does a claim in review, whatever the limit. Limit: the suggested choice is a rule of this demo, not legal advice. One approval covers the whole case; claims are not decided one by one.

![After the crash: the same payment asked for twice and paid once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/learner-exit-settlement/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Next.js page] -->|approve version N| A[engine.ts: check and lease]
  A --> W[engine.ts: worker, one step at a time]
  W --> R[plan.ts: earned, items, gap]
  W -->|same key on every try| B[(Simulated bank)]
  W --> V[(Simulated vendor)]
  W -->|step and booking in one commit| L[(PostgreSQL ledger)]
```

## Stack

| Layer | Choice |
|---|---|
| Page and API | TypeScript, Next.js 16, React 19 |
| Data | PostgreSQL, plain SQL through node-postgres |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Node 22 and an empty PostgreSQL database.

```bash
npm ci
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/postgres
npm test
npm run dev
```

Or with its own database inside: `docker build -t exit . && docker run -p 8080:8080 exit`.

## Technical details

- **Money:** whole cents. A split by days or months is rounded down, so the odd cent goes back to the district.
- **State:** each visitor has a workspace behind a cookie. It can be removed after six hours without use, or once 200 newer visits exist. **Reset sample data** replaces it at once. A restart of the container begins with the sample.
- **Two at once:** if two people approve the same case, one worker starts and the other person is told so.
- **Tests:** the expected amounts were worked out by hand. They cover the crash after the bank said yes and a worker that returns too late.
- **Limits:** 20 own cases with 60 purchases each per visitor. The date of today is fixed at 12 November 2026.
- **Not included:** sign-in and roles, a real bank or store, sending the bill, taxes, and more than one wallet per learner.
