# Location Campaign Workspace

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://location-campaign-workspace.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A restaurant marketer wants to know whether an ad brought people into the stores. Separate
tools each count a "visit" their own way, so their answers do not match. This app puts
places, audiences, campaigns and results in one place, and says so when the result is unclear.

**Live demo: [location-campaign-workspace.demo.tanglement.ai](https://location-campaign-workspace.demo.tanglement.ai)**

All stores, devices, visits and campaign results are invented.

![Store visits counted by four different rules, with the shared rule selected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/location-campaign-workspace/docs/main.webp)

## Try it

1. Under **1. Places and foot traffic**, press **Old insights tool**. The store table changes: this tool counts 36,481 visits, against 23,019 under the shared rule. Press **This workspace** to go back.
2. Under **2. Build an audience from visits**, read the count of 4,558 devices. Set **At least this many visits** to 2 and it drops to 2,464. Set it back to 1 and press **Save audience**.
3. Press **Run campaign**. You see the visit rate with and without the ad, the 95% range of the difference and the cost of each extra visitor.
4. Set **Budget, USD** to 100 and press **Run campaign** again. It usually answers **No clear lift. Do not report one.**, with no cost. About one run in twenty still shows a small lift by chance.
5. Under **Ask a question about visits**, press **Ask** and open **Query that ran**. Then press **What will sales be next month?** and **Ask**. It answers **Not answered**.

## Screens

| Screen | What it does |
|---|---|
| Places and foot traffic | Visits, visitors and median stay for six stores, under four counting rules |
| Audience | Picks devices by stores visited and number of visits, and can leave out your own visitors |
| Campaign and visit lift | Holds back part of the audience, runs a simulated campaign and compares both groups |
| Ask a question | Turns a question about visits into a query, shows the query and the device count |

## How the AI is kept honest

- **Plain rules go first.** The model is asked only when a question uses a word such as "visit", "go" or "been" and the rules end up with no matching place. The limit: the rules are simple. "Not" is read as "leave out visitors to your own stores", whichever chain you name.
- **A model reply must name real places.** The reply must hold a query in the expected format with store ids from the list, or the app answers **Not answered**. A valid reply can still misread the question, so the page says when a model wrote the query.
- **The model writes the query, not the number.** The count comes from the database. It is only as right as the query, which you can open and read.
- **A weak result gets no cost figure.** Cost per extra visitor is withheld if either group has fewer than 100 devices, or if the 95% range includes zero. Chance can still produce a range above zero.

![A campaign with a small budget, answered with no clear lift and no cost per visitor](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/location-campaign-workspace/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen] --> A[Fastify API]
  A --> V[Shared visit rule]
  V --> D[(SQLite in memory)]
  A --> L[Holdout split and lift]
  L --> D
  A --> Q[Question rules]
  Q -->|places not understood| M[Model endpoint, optional]
  Q --> V
  M -->|checked query| V
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node, Fastify, zod for input checks |
| Screen | React 18, Vite |
| Data | SQLite through `better-sqlite3` |
| Tests | Vitest |

## Run it

Tested with Node 22.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

To add a model, set `LLM_GATEWAY_URL` to the base address of a server that answers at `/v1/chat/completions` and accepts a request with no key and the model name `auto`. Without it, questions the rules cannot read are not answered.

## Technical details

- **One visit rule:** a stay of 5 minutes or more, once per device, store and day. It is defined in `src/shared/types.ts`, `src/server/visits.ts` turns it into a query, and audiences and questions use it. The store table can also show the other tools' rules.
- **Campaign results are simulated:** they come from a formula in `src/server/measure.ts`, not from the visits table. A larger budget per device gives a larger effect, which levels off at 9 points.
- **Holdout:** a hash of the campaign id and the device picks who is held back. Each campaign that runs gets a new id, so the split and the figures can change.
- **Privacy:** the model gets the question and the store list, not device rows.
- **Data:** 20,000 device numbers over 30 days from a fixed seed, and not each one has a visit. Saved audiences are shared by visitors, capped at 200, and lost on restart.
- **Tests:** they cover differing totals across the four rules, audience filters, the split, withheld costs, bad input and what the model may answer.
- **Not included:** sign-in, separate customer accounts, maps, ad delivery and real location data.
