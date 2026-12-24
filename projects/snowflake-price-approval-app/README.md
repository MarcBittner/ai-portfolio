# Discount approvals on Snowflake

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://snowflake-price-approval-app-demo.tanglement.dev)
[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6)
![Next.js](https://img.shields.io/badge/Next.js-15-000000)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06b6d4)
![Snowflake](https://img.shields.io/badge/Snowflake-SPCS-29b5e8)

A manufacturer's sales team asks for discounts all day, and someone has to say who may approve each one. This app
works that out from the price, the cost and the policy, shows it to the right person, and records the decision.

**Live: https://snowflake-price-approval-app-demo.tanglement.dev**

The companies, people and prices are invented. The live copy runs the SQL on DuckDB inside its own container.

![Open discount requests with the price checks for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/snowflake-price-approval-app/docs/screenshot.png)

## Try it

1. Press **Reset sample data**, then **PR-1003**. A 27% discount is outside the manager limit, so the panel says
   **Needs a director** and **Approve** is greyed out.
2. In **Signed in as**, choose **Priya Shah**. She sees both regions. Open **PR-1003** and press **Approve**.
   The panel now reads **Approved by PRIYA.SHAH**.
3. Choose **Iva Kovac** again. Under **New request** pick **Nordhaven Water**, **Control valve 80 mm**, enter
   **Discount %** 15 and press **Send for approval**. The new request says **You raised it, so someone else decides**.
4. Open **Snowflake SQL** to read the views and the statements the app has run.

## Screens

| Screen | What it does |
|---|---|
| Requests | Open and decided requests, the price checks for one, approve or reject, raise a new one |
| Snowflake SQL | The views, the two writes, the tables and the latest statements run |
| Container service | The service specification, the setup SQL and which warehouse this copy uses |

## Why it is built this way

- **The approver is worked out in SQL.** `v_request` compares discount and margin with the policy for the product
  family. A change of limits is a change of rows. A new kind of rule needs a new view.
- **The approval is one `UPDATE` with its own permission check.** It changes a row when the request is open and the
  view allows this user. The disabled button is a convenience. Someone with direct table rights bypasses it.
- **Region scope lives in one view.** The list and the decision both read `v_request_access`. It is not a Snowflake
  row access policy, so it guards the app and not ad hoc queries.
- **Behind the service, the user comes from Snowflake.** With `WAREHOUSE=snowflake` the app reads
  `Sf-Context-Current-User` and ignores the demo selector. That header is trustworthy behind the service ingress,
  so do not expose the container any other way.

![The SQL behind the approval rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/snowflake-price-approval-app/docs/sql.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> I[SPCS public endpoint]
  I -->|Sf-Context-Current-User| N[Next.js container]
  N -->|OAuth token mounted by the service| S[(Snowflake: tables and views)]
  N -.->|live demo| D[(DuckDB, same SQL files)]
```

## Stack

| Part | Used |
|---|---|
| Frontend | Next.js 15 App Router, React 19, TypeScript, Tailwind CSS 4 |
| Backend | Route handlers on Node 22, `snowflake-sdk` |
| Data and rules | Snowflake SQL: two views, a guarded update, a guarded insert |
| Deployment | One Docker image, `spcs/service.yaml`, `sql/snowflake/setup.sql` |
| Tests | Vitest against DuckDB |

## Run it

Needs Node 22.

```sh
npm ci
npm test
npm run build && PORT=8080 npm start
```

For Snowpark Container Services, follow `sql/snowflake/setup.sql`: create the objects, load `sql/01_tables.sql`,
`02_views.sql` and `03_seed.sql`, replace the demo user names with real ones, push a `linux/amd64` image to the
image repository, upload `spcs/service.yaml` to the stage and create the service.

## Technical details

- Privacy: the sample data is invented. Visitors of the live copy share it, and **Reset sample data** restores it.
  Free text is not accepted: accounts, products and reasons come from lists.
- Limits: 200 requests in total, quantity 1 to 10000, discount 0 to 60 percent.
- Money is held as `DECIMAL`, in euros. There is one price list and one cost per product.
- The app opens a new Snowflake connection for each statement, which keeps token rotation simple and adds latency.
- Tests cover approver levels, region scope, a second decision on the same request, self-approval, bad input, the
  identity header and the connection options.
- Not included: sign-in of its own, policy editing, an audit history beyond the decider and time, schema migrations.
