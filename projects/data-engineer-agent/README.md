# Data engineer agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-engineer-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Last night's data load can finish without an error and still be wrong. This app finds the
broken table, lists what depends on it, and proposes repairs that wait for a person. It also
drafts new pipelines from a plain request.

**Live demo: [data-engineer-agent-demo.tanglement.dev](https://data-engineer-agent-demo.tanglement.dev)**

The warehouse and its records are invented. The source systems, the scheduler and the CRM are simulated.

![An incident with blank customer emails and three repairs waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-engineer-agent/docs/main.webp)

## Try it

1. Press **Customer emails went blank**. The page reports 33% blank emails in `raw_customers` and names five things downstream.
2. Under **Waiting for a person**, leave **Your role** on `operator`. Press **Approve** on **Pause the reverse ETL sync to the CRM**.
3. Change **Your role** to `admin` and press **Approve** on **Resume the reverse ETL sync and write to the CRM**. It is refused, because the data still fails its checks.
4. Press **Approve** on **Re-read last night's batch from the source and replace it**, then approve the resume again. Now it goes through.
5. Press **Draft pipeline**, wait for the SQL, then press **Run the eval suite**. The page says "25 of 25 cases pass".

## What it does

| Part | What it does |
|---|---|
| Investigate an incident | Four sample nights: a load that shrank, a renamed column, blank emails, and a healthy one |
| Ask for a new pipeline | Turns a request into one SQL query, tests it, and waits for approval |
| Waiting for a person | Shows each action with its risk and the role it needs |
| Trace | Lists the steps with time, estimated tokens, and what was refused |
| Catalog and lineage | Shows which table feeds which, with the affected ones marked |

## How the AI is kept honest

- **Code finds the fault, not the model.** Fixed rules compare last night with the nights before: row count, column names and share of blanks. A lineage walk lists what is downstream. The limit: a wrong value that changes none of these three is missed.
- **A model plan has to keep the checks.** With the box for model planning ticked, the model may reorder the steps. A plan that leaves one out is replaced by the rule plan. The limit: the model's short summary is shown without a check against the findings.
- **Drafted SQL passes a guard and a dry run.** The guard wants a single SELECT on known tables, without personal-data columns. If the draft is refused, a ready-made template is shown with the reason. The limit: the guard reads text and is not a full SQL parser, so a crafted query can get a personal-data column past it. It also does not judge whether the SQL answers the request.
- **A resume is refused while a check fails.** Each action also needs a high enough role, which you pick yourself. The limit: the sync starts open, and bad data does not pause it. A person has to approve the pause.

![The trace of an incident with a refused resume, the repair, and the checks passing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-engineer-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> S[Node HTTP server]
  S --> D[Checks and lineage walk]
  D --> W[(SQLite in memory)]
  S -->|plan, summary, SQL draft| M[Model gateway]
  M -->|plan, SQL draft| G[Plan check and SQL guard]
  M -->|summary, unchecked| P
  G -->|passes| A[Proposed actions]
  G -->|refused| T[Rule plan or template]
  T --> A
  D --> A
  A -->|person approves| W
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript and React 19, bundled with esbuild |
| Server | Node's own HTTP server, with no web framework |
| Data | SQLite, built into Node, one copy in memory for each page session |
| AI | A gateway that takes chat completion requests, set with `LLM_GATEWAY_URL` |
| Tests | Node's test runner, plus an eval suite |

## Run it

Needs Node 22.13 or later.

```bash
npm ci
npm run typecheck
npm run build   # the tests need this first
npm test
npm run eval
npm start       # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use your own gateway. Without it, the app calls the demo's gateway over the internet. If no gateway answers, the rules and templates still work.

## Technical details

- **Detection:** flags a row count more than 30% away from the median, a changed column list, or a share of blanks more than 5 points above the median. It needs seven earlier nights.
- **Privacy:** what you type in the request goes to the gateway, after email addresses and sample account names are replaced. Other personal details are not removed. The findings go there too.
- **Limits:** a request can have 300 characters. The server holds 40 sessions and drops the oldest. The model gets two minutes to answer.
- **Cost:** the figure in the trace is an estimate from text length and a reference price, not a bill.
- **Data:** 15 nights of orders for 60 customers, built by code at the start of each run.
- **Tests:** six tests cover the plan check, model failure, the resume gate, the SQL scope, the templates and the approval flow over HTTP.
- **Not included:** sign-in, real connectors, a real scheduler, and saved state.
