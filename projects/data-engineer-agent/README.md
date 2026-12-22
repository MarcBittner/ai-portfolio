# data-engineer-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://data-engineer-agent-demo.tanglement.dev

![an incident with blank customer emails and three actions waiting for approval](docs/screenshot.png)

A data team finds out too late that last night's load was wrong and the bad rows have already reached the sales system. This agent finds the broken table, lists everything downstream of it, proposes the fixes, and waits for a person before it changes anything. It also drafts new pipelines from a plain request. The warehouse and all records are invented; the source systems, scheduler and CRM are simulated.

## Try it
1. Press **Customer emails went blank**. The agent reports 33% empty values in `raw_customers`, lists the affected tables and dashboards, and shows three actions under **Waiting for a person**.
2. Set **Your role** to **operator** and press **Approve** on **Pause the reverse ETL sync to the CRM**.
3. Set **Your role** to **admin** and press **Approve** on **Resume the reverse ETL sync and write to the CRM**. It is refused: the data still fails its checks.
4. Press **Approve** on **Re-read last night's batch from the source and replace it**, then on **Resume** again. Now it is accepted.
5. Press **Draft pipeline** to get SQL for revenue and order count by plan, then **Run the eval suite** to see every test case and its result.

## Why it is built this way
- Detection and impact are plain code over the warehouse and its lineage. The same broken load is always reported the same way.
- A model may plan the steps, explain the incident and draft SQL. If it is down or wrong, a rule plan or a reviewed template is used and the screen says so.
- A draft query passes a guard and a dry run first: one read-only statement, known tables only, no personal-data columns.
- Every action that changes something needs a role high enough for its risk, and the sync cannot resume while checks fail.

## Technical details
- TypeScript on Node 22 with its built-in SQLite, a React page, no runtime packages in the server image.
- `agent.ts` plans and runs the steps, `guard.ts` checks SQL, `actions.ts` holds the approvals, `trace.ts` records each step with time, tokens and cost.
- Each browser session gets its own copy of the warehouse, held in memory.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. The cost shown uses a reference price.
- Tests cover the release gate, the SQL read scope, model failure and the HTTP approval flow. CI also runs the eval suite (`npm run eval`).
- Not included: sign-in (the role is picked on the page), real connectors, saved state.

```sh
docker build -t data-engineer-agent . && docker run -p 8080:8080 data-engineer-agent
```
