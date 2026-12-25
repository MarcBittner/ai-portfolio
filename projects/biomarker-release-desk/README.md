# Biomarker release desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A home blood test service changes how lab values become results that members read. A wrong
unit conversion can show a high result as normal. This desk takes a change from its spec
to live: tests, a replay on stored readings, a second engineer and sometimes a clinician.

There is no hosted demo at the moment; run it locally as below. The members, engineers and
readings are invented.

![A draft that fails the tests from its spec](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-release-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The page shows 6 HbA1c readings rejected. **Accept HbA1c in mmol/mol from the new lab partner** reads **Fix needed**: the draft forgot the offset, so 48 mmol/mol comes out as 4.4 % instead of 6.5 %.
2. Set **Offset** to `2.152` and press **Save new draft**. Both tests pass, and **Replay on stored readings** shows rejected readings going from 6 to 0.
3. Press **Run automated review**. Under **Reviewer**, pick the first name and press **Approve**: it is refused, because that engineer wrote the change. Pick the second name, press **Approve**, then **Deploy**.
4. Open **Flag hs-CRP above 2.0 mg/L instead of 3.0**, run the review, pick the third name and press **Approve**. **Deploy** stays off, since 7 reported results would change flag. Press **Record clinical sign-off**, then **Deploy**.
5. Press **Roll back last release**. The readings are processed again with the earlier rules.

## What it does

| Part of the page | What it shows |
|---|---|
| Readings received | Counts of received, reported, rejected and out of range readings, and lab billing |
| Changes | Four changes to the rules and the stage each is at |
| Tests from the spec | The selected change: gates and tests, plus replay, review and buttons when they apply |
| Team | Open changes, reviews to take, tests passed at first review and a note |
| Release log | Recent events and the roll back button |

## How the AI is kept honest

- **A draft is tested on examples from its spec.** The first drafts, including those marked as an agent's, are written in the code. Limit: the tests check the listed values and no others.
- **A replay shows what would change.** The draft runs over the stored readings before release. Limit: a clinical sign-off is asked only when an already reported result changes flag, so newly reported high results do not count.
- **Editing a draft clears the review and both approvals.** Saving new numbers starts them again. Limit: releasing or rolling back another change leaves them in place.
- **The server enforces the gates on deploy.** A deploy request with an unpassed gate is refused. Limit: there is no sign-in, so a visitor can act as any engineer and record the clinical sign-off.
- **The automated review does not approve.** It lists findings, from code checks or from a model. Limit: the review gate checks that a review is recorded, whatever it found.

![A change waiting for a clinical sign-off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[Fastify server]
  A --> S[Store and gates]
  S --> D[(PostgreSQL)]
  S --> R[Rules and replay]
  S -->|review| M[Code checks or optional model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React with TypeScript, built by Vite |
| Server | TypeScript on Fastify |
| Database | PostgreSQL through `pg` |
| Model | Over HTTP to the address in `LLM_GATEWAY_URL`, when set |
| Tests | Vitest |

## Run it

Needs Node.js 22 and an empty PostgreSQL database. Set `DATABASE_URL` to it. The tests
and the reset button clear its tables.

```bash
cd projects/biomarker-release-desk
npm ci
export DATABASE_URL=postgresql://postgres@localhost:5432/postgres
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Readings:** `POST /api/readings` adds a reading to a queue table. It is claimed with `for update skip locked`, processed and stored. A release or rollback queues the stored readings again.
- **Model:** the server sends the spec, the change, the test results, the replay totals and the number of flag changes. If the call fails or returns no text, the code checks write the findings.
- **State:** visitors to one server share the database, including the engineer notes.
- **Tests:** `tests/app.test.ts` covers the unit rules, the failing and fixed conversion, self-approval, the clinical sign-off, duplicate billing and the queue. Without `DATABASE_URL` the database tests are skipped.
- **Not included:** sign-in, user roles, a real lab feed or a deploy to real infrastructure. "Deploy" switches the rules this app runs.
