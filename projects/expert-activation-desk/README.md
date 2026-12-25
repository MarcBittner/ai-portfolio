# Get accepted experts from interview to paid work

[![Live demo](https://img.shields.io/badge/live_demo-on-brightgreen)](https://expert-activation-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node](https://img.shields.io/badge/Node-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A company that puts experts to work on AI data projects loses days when someone passes the interview
and then gets stuck: an identity check fails or a contract sits unsigned. This console shows an
operations team who is stuck, why, which project is short of people, and what to do next.

**Live demo: [expert-activation-desk-demo.tanglement.dev](https://expert-activation-desk-demo.tanglement.dev)**

All people and data are invented, and visitors share one copy.

![Experts stuck between interview and project work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/expert-activation-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then wait about fifteen seconds. The **Stuck** list shows the people who need action, and each project card shows how many experts are working.
2. Press **Open** beside the expert from Germany. Under **Vendor records** the contract DOC-106 was requested 2 times: the first reply was lost, and the retry got the same contract back.
3. The payments service is down. Press **Restore service**, then **Retry all failed payouts**, which shows a count of 4. Those experts leave the stuck list and the project cards show more experts working.
4. Press **Open** beside the expert from Mexico. Add ` Ruiz` to the end of **Legal name** and press **Save name and retry**. When **Simulate signature** appears, press it.
5. Press **Open** beside the expert from Senegal. Write a reason in **Reason for your decision** and press **Approve**. The expert moves on and stops at the contract signature.

## What it does

| Part | What it does |
|---|---|
| Project cards | Seats filled, days to start and people still in the pipeline |
| Payments service | Simulates an outage, restores the service and retries the failed payouts together |
| Expert table | Stuck experts or the full list, with step, state, problem and hours in step |
| Expert panel | The actions that fit the state, the records held by vendors and the recent history |

A background worker moves each expert through identity check, contract, payout account and project access.
The vendors behind those steps are simulated inside the app. No model is called.

## Why it is built this way

- **A repeated vendor request returns the first record.** Each request carries a key made from the step and the expert. This rests on the vendor honouring the key, which the simulated one does.
- **A running step is locked in the database.** Workers claim due steps with `for no key update skip locked`, so a second worker skips a claimed row. The lock ends if the database connection drops.
- **A timed out payment is tried three times, then waits for a person.** The delay grows from 2 seconds to 4. A name that does not match the ID fails at the first try, because only a person can fix it.
- **An action carrying an old version number is refused.** Each expert has a version number that changes with the state. A reset starts the numbers again, so an old screen can match after one. A reminder leaves the number unchanged, and the bulk retry, the payments switch and the reset do not check it.

![A payout retried after the service returns](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/expert-activation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] -->|JSON over HTTP| S[Node server]
  S --> D[(PostgreSQL)]
  W[Worker loop in the server] --> D
  W --> V[Simulated vendors]
  V --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, the built-in HTTP server |
| Page | React, bundled with esbuild |
| Data | PostgreSQL through `pg`, with query parameters |
| Tests | The Node test runner |

## Run it

Tested with Node 22.24; `package.json` asks for 22.18 or newer. Needs a PostgreSQL database you can throw away: the app and the tests
drop and recreate the tables `projects`, `experts`, `vendor_records`, `events` and `services`.

```bash
npm ci
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
npm test
npm run build
npm start   # http://localhost:8080
```

The `Dockerfile` builds an image that starts its own PostgreSQL when `DATABASE_URL` is not set.

## Technical details

- **Privacy:** the app's code calls no outside service and has no sign-in. Anyone who reaches it can act on the data or reset it.
- **Limits:** the routes that read a request body refuse one over 4 KB. A second reminder within 24 hours is refused until the data is reset.
- **Identity check:** the two names are compared after trimming the ends and ignoring case. It is a stand-in, not a real check.
- **Data:** the server reloads the sample data each time it starts. The interview scores are sample numbers.
- **Tests:** they cover the lost reply, the outage and bulk retry, the name fix, review rules, the reminder limit, stale versions and several workers at once.
- **Not included:** real vendor calls and schema migrations.
