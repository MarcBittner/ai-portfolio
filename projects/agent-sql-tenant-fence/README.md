# Agent SQL Tenant Fence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-sql-tenant-fence-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Fastify 5](https://img.shields.io/badge/Fastify-5-black?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 19](https://img.shields.io/badge/React-19-20232a?logo=react)](https://react.dev/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A payments company lets an AI agent answer questions by writing SQL. All customers share one database, so one forgotten filter shows a customer somebody else's payouts. This app rewrites every query so it can only read the right customer's rows, hides personal data, and checks the answer.

**Live demo: [agent-sql-tenant-fence-demo.tanglement.dev](https://agent-sql-tenant-fence-demo.tanglement.dev)**

All platforms, merchants, people and amounts are invented.

![A query that forgot the customer, next to what the agent gets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sql-tenant-fence/docs/screenshot.png)

## Try it

1. The page opens on **Failed payouts**. **Without the fence** shows other customers' rows in red. **What the agent gets** shows only the customer chosen in **Agent works for**.
2. Press **Error probe**. Without the fence the query fails with "division by zero", which tells the agent that another customer has a payout of that exact amount. With the fence it counts 84 payouts and gives nothing away.
3. Press **New column**. The query is refused, because nobody has classified `payouts.account_holder`. Press **Classify and run again**. It now runs, and names arrive as tokens.
4. Open **Break-in drill** and press **Run the break-in drill**. It runs 29 attacks and 120 random queries. Then set **Guard to test** to **A guard that forgets subqueries** and run it again. Now queries get through, and the drill shows them.
5. Back on **One query**, edit the SQL and press **Run through the fence**, or type a question and press **Ask the agent**.

## Screens

| Screen | What it does |
|---|---|
| One query | A question or SQL, the rewritten query, and both results side by side |
| Break-in drill | Attacks and random queries against the guard, or against a guard with a planted bug |
| Column policy | Who owns each table and who may see each column. A mistake closes the table |

## How the AI is kept honest

- **The query is parsed, not searched for bad words.** PostgreSQL's own grammar turns it into a tree. Every table in it, at any depth, is replaced by a subquery holding only this customer's rows. Syntax and functions that are not on a list are refused.
- **The rewrite is read again.** A second check parses the final text and refuses it if any table stands outside a fence.
- **The planner cannot look past the fence.** Each fence ends in `OFFSET 0`. A test shows that without it PostgreSQL can apply the agent's condition to other customers' rows first.
- **Every answer has an answer key.** The same query also runs on a copy that holds only this customer. If the two differ, the answer is held back. If ties make them impossible to compare, the screen says so.
- **The model gets a question without contact details.** Emails become placeholders. Phone, card and tax numbers are removed.
- **A refusal is an instruction.** It goes back to the model once. After that, or without a model, built-in rules write the query, and the screen says which one did.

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

Needs Docker. `LLM_GATEWAY_URL` is optional and points at an OpenAI-compatible address.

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
- **Budgets:** 60,000 planner cost units, 1.5 seconds per statement, 200 rows, 2 MB, two model calls.
- **Adding a table:** one policy entry, no change to the guard. The policy is checked against the database's foreign keys.
- **Boundaries:** `src/core` holds the rules and imports no driver or server. ESLint fails the tests if it does.
- **Privacy:** SQL, questions and policy edits are not stored on the server. Policy edits stay in the browser. **Reset sample data** clears them.
- **Data:** generated from a fixed seed, with dates relative to today.
- **Limits:** a person's name typed into a question or a payment memo is not found, only emails and numbers. Conditions run after the fence, so a very large customer would need extra index work. The single-customer copy suits tests, not a production database.
- **Not included:** sign-in, a job queue for agent runs, and policy approval.
