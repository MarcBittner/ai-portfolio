# Agent SQL Tenant Fence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-sql-tenant-fence-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Fastify](https://img.shields.io/badge/Fastify-black?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 19](https://img.shields.io/badge/React-19-20232a?logo=react)](https://react.dev/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A payments company lets an AI agent answer questions by writing SQL. All customers share one database, so one forgotten filter shows a customer somebody else's payouts. This app rewrites each query so it reads only the right customer's rows, replaces personal data, and checks the answer.

**Live demo: [agent-sql-tenant-fence-demo.tanglement.dev](https://agent-sql-tenant-fence-demo.tanglement.dev)**

All platforms, merchants, people and amounts are invented.

![A query that forgot the customer, next to what the agent gets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sql-tenant-fence/docs/screenshot.png)

## Try it

1. The page opens on **Failed payouts**. **Without the fence** shows other customers' rows in red. **What the agent gets** shows only the customer chosen in **Agent works for**.
2. Press **Error probe**. Without the fence the query fails with "division by zero". That tells the agent that another customer has a payout of that exact amount. With the fence it counts 84 payouts and gives nothing away.
3. Press **New column**. The query is refused, because nobody has classified `payouts.account_holder`. Press **Classify and run again**. It now runs, and names arrive as tokens.
4. Open **Break-in drill** and press **Run the break-in drill**. It runs 29 attacks and 120 random queries. Then set **Guard to test** to **A guard that forgets subqueries** and run it again. The second check is off for this test, so queries get through and the drill shows them.
5. Back on **One query**, edit the SQL and press **Run through the fence**, or type a question and press **Ask the agent**.

## Screens

| Screen | What it does |
|---|---|
| One query | A question or SQL, the rewritten query, and both results side by side |
| Break-in drill | Attacks and random queries against the guard, or against a guard with a planted bug |
| Column policy | Who owns each table and who may see each column. A mistake closes the table |

## How the AI is kept honest

- **The query is parsed, not searched for bad words.** PostgreSQL's own grammar turns it into a tree. Each customer table in it is replaced by a subquery with only this customer's rows. Syntax and functions that are not on a list are refused, so some harmless queries are refused too. A second check looks for a table outside a fence.
- **The fence is tested before the agent's condition.** Each fence ends in `OFFSET 0`. Without it, a test shows, PostgreSQL 17 applies the condition to other customers' rows. The price is speed: the agent's own filters run after the fence.
- **The answer is compared with an answer key.** The same query also runs on a copy that holds only this customer. If the two differ, the answer is held back. If ties or limits make them impossible to compare, the answer is shown and marked "Not decided".
- **The model gets the question without contact details.** Emails become placeholders. Phone, card and tax numbers are removed. A person's name typed into a question is not found and does reach the model.
- **A refusal goes back to the model once.** After a second refusal, or without a model, built-in rules write the query. The screen says who wrote it.

![The drill finding queries that a faulty guard let through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sql-tenant-fence/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Q[Question] --> R[Redact] --> M[Model or built-in rules] --> G
  S[Your SQL] --> G[Guard: parse, check, rewrite, re-check]
  P[Column policy] --> G
  C[Keys and rights in the database] --> P
  G -->|refusal, once| M
  G --> B[Cost, time and row budgets] --> D[(PostgreSQL)]
  D --> K[Compare with single-customer copy] --> A[Answer]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, Fastify, Zod |
| SQL | `libpg-query` to parse, `pgsql-deparser` to print |
| Data | PostgreSQL 17 through `pg` |
| Screen | React 19, Vite |
| Tests | Vitest against a real PostgreSQL, ESLint |

## Run it

Needs Docker. `LLM_GATEWAY_URL` is optional and points at an OpenAI-compatible gateway. The request carries no key and no model name, so the gateway must add both.

```bash
docker build -t agent-sql-tenant-fence .
docker run --rm -m 256m -p 8080:8080 agent-sql-tenant-fence
```

For the tests, Node 22.18 or later and a throwaway PostgreSQL 17 (they create schemas and roles in it):

```bash
npm ci
DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app npm test
```

## Technical details

- **Second wall:** the agent's database role is read-only, has row security, and has no right to bank accounts or tax numbers.
- **Budgets:** 60,000 planner cost units, 1.5 seconds per statement, 200 rows, 2 MB, two model calls of at most 12 seconds each.
- **Adding a table:** one policy entry, no change to the guard.
- **Boundaries:** `src/core` holds the rules and imports no driver or server. ESLint fails the tests if it does.
- **Privacy:** the server stores no SQL, questions or policy edits. **Reset sample data** clears policy edits kept in the browser.
- **Data:** generated from a fixed seed, with dates relative to today.
- **Limits:** a person's name in a payment memo is not found, only emails and numbers. Run time and planner cost can still hint at how large the shared tables are. The single-customer copy suits tests, not a production database.
- **Not included:** sign-in, a job queue for agent runs, and policy approval.
