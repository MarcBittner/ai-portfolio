# Which made parts fail the new drawing

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drawing-revision-impact-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A shop has made parts, and then engineering releases a new drawing revision. This app
reads both revisions of a tube sheet, rechecks each part's inspection readings, and says
whether it passes, can be reworked or needs an engineer.

**Live demo: [drawing-revision-impact-check-demo.tanglement.dev](https://drawing-revision-impact-check-demo.tanglement.dev)**

All drawings, serial numbers and readings are invented.

![Changed callouts, the tube sheet and a decision for each part](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drawing-revision-impact-check/docs/main.webp)

## Try it

1. Press **Reset sample data**. The first figure reads 5 of 8 tube sheets held at revision B.
2. Under **Parts and what to do with them**, find TS-1045. It passes revision A, fails revision B and is marked rework.
3. Press **Draft change note**. It lists the changed callouts and the held serial numbers.
4. Press **Load readings** to send the sample file. Two rows are accepted, two are rejected with a reason, and TS-1045 now passes.
5. In the drawing text, change `GROOVE_DEPTH 5.20 +0.10/-0.05` to `GROOVE_DEPTH 5.00 +0.25/-0.25`. Press **Check this drawing**. The groove callout no longer shows as changed, and no part is faulted for its groove.

## What it does

The page covers one change on one part family.

- **What changed on the drawing:** old and new callouts side by side, to two decimals, and holes added, removed or moved.
- **Parts and what to do with them:** pass, rework, engineering review, or review because tubes are already rolled in.
- **Gasket stack-up at the cover joint:** the squeeze on the gasket, worst case and statistical (RSS).
- **Can the machine hold the new tolerance?** Cpk of the readings so far, under each revision's limits.

## How the AI is kept honest

A language model may write the change note. It takes no part in the decisions.

- **The decisions are arithmetic on drawing limits.** Limit: a feature with no reading is not judged.
- **A model draft is checked for held serials and new limits.** If one is missing, the plain template is shown with the reason. Limit: each is looked for as text anywhere in the draft, and a change below two decimals is not seen.
- **A made-up serial number rejects the draft.** Limit: only the form `TS-` followed by three or more digits is looked for.
- **With no model the template is the note.** It is built from the computed results. Limit: it is a list, not a written explanation.

![The parts table after the sample readings are loaded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drawing-revision-impact-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Express API]
  A --> D[(PostgreSQL)]
  A --> C[DXF reader and part checks]
  A -. change note .-> M[Model gateway] --> K[Draft check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node.js, Express |
| Page | React 18, built with Vite |
| Data | PostgreSQL, through `pg` |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, not required |
| Tests | Vitest |

## Run it

Needs Node 22 and a PostgreSQL database you can spare: each start drops and recreates the
tables `drawings`, `parts`, `measurements` and `runs`. From the repository root:

```bash
cd projects/drawing-revision-impact-check
npm ci
export DATABASE_URL=postgresql://user:password@localhost:5432/dbname
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Drawings:** ASCII DXF. Holes come from `CIRCLE` entities, and the revision and limits from `TEXT` lines. Dimension objects are not read.
- **Readings:** CSV. Sending the same file twice changes nothing. A value in inches written as a bare number is accepted as millimetres.
- **Thin walls:** a grid hash compares each hole with its neighbours. The sample revision B leaves one wall under the limit.
- **Gasket numbers:** the gasket and cover sizes are fixed in the code, not read from the drawing.
- **Access:** there is no sign-in. Visitors share the data, and anyone can change or reset it.
- **Tests:** 13 tests. The 3 API tests need `DATABASE_URL` and are skipped without it.
- **Not included:** drawing images, PDF input or an engineering standard's rules.
