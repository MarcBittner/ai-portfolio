# Double Request Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://double-request-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![TypeORM](https://img.shields.io/badge/TypeORM-FE0803)](https://typeorm.io/)
[![Postgres 17](https://img.shields.io/badge/Postgres-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An AI agent writes an endpoint and its test passes. The test sent one request. In production two customers
press the button together, a phone sends the same request again, or a server dies half way. Then a seat is sold twice.
This app runs the endpoint in each of those orders before you approve it, and shows the one that breaks.

**Live demo: [double-request-check-demo.tanglement.dev](https://double-request-check-demo.tanglement.dev)**

The endpoints, members and payments are invented.

![A handler that sells one seat twice, step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/double-request-check/docs/screenshot.png)

## Try it

1. Open **Last seat in a class** and press **Check every order**. The page says **Do not approve**: 74 of 80 orders break a rule. The two columns show how both members get the one seat.
2. Press **Lock the class row**, then **Check every order**. Two members are now safe. One who taps twice is told "Class is full" while holding the seat.
3. Press **Compare all versions**. The page recommends **Unique index and one UPDATE**. Tick **No database change in this release** and it recommends **Lock and know the repeat** instead.
4. Open **Refund to a card**, press **Check every order**, then **Suggest a fix**. The fix arrives with its own check and what was tried before it.
5. Open **Tables and rows**, change the class to two seats, or paste your own handler. **Reset sample data** undoes it.

## What it does

| Part | What it does |
|---|---|
| Handler | A ready version, or your own code |
| Tables and rows | The SQL that builds the starting state |
| Rules | Queries that return the rows that must not exist |
| Requests | The two JSON inputs, A and B |
| Situation | Orders tried, rules broken, waits and errors, with one order step by step |
| Compare all versions | One line for each version and a recommendation |

## How the AI is kept honest

- **The model's code gets the same check as yours.** A suggested handler is shown as the model's only when no order breaks a rule. The check covers two requests and your rows.
- **Plain rules step in, and the page says so.** Without a model, or when its code fails, the app tries row locks, then serializable isolation with a retry, then a table that remembers each request. The first that holds is shown. No new rule starts after 30 seconds. If none holds, you see the best one with its failures.
- **The orders are run, not guessed.** Each step waits for its turn on a real PostgreSQL connection. Locks, deadlocks and serialization errors are PostgreSQL's own. The outside call is a stand-in, not a real provider.
- **An incomplete search is not called safe.** Each situation stops at 400 orders, and a check starts no new order after 25 seconds. A handler that hits a limit without a failure gets "No failure found, but not proven".

![Version comparison with a recommendation, next to a double tap that fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/double-request-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> N[NestJS API]
  N --> E[Order explorer]
  E --> Q[Handler in a QuickJS sandbox]
  Q -->|one step at a time| T[TypeORM connections A and B]
  T --> P[(PostgreSQL, one database per lane)]
  E -->|who is blocked, rules| P
  N -->|suggest a fix| M[Model endpoint]
  M --> E
```

## Stack

| Layer | Choice |
|---|---|
| API | TypeScript, NestJS |
| Database | PostgreSQL 17 through TypeORM |
| Sandbox | `quickjs-emscripten`, with `sucrase` to strip types |
| SQL check | `libpg-query`, PostgreSQL's own parser |
| Page | React 19, Vite |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Docker, and Node 22 for the tests.

```bash
docker build -t double-request-check .
docker run --rm -d -p 8080:8080 --name double-request-check double-request-check
curl --retry 10 --retry-all-errors http://localhost:8080/health
docker run --rm -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:17
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/postgres
npm ci
npm test
```

## Technical details

- **Privacy:** the server keeps no text you send, and the database log leaves it out. If a model is connected, **Suggest a fix** sends your text to it. The browser tab keeps your draft.
- **Limits on visitor code:** the handler has no network, files or modules, 8 MB of memory and 40 steps. A query that returns more than 200 rows is cut off, and one that needs too much memory gets an error. SQL is parsed first, and only listed statements and functions pass. Each of the three lanes has its own database and role.
- **What counts as a step:** each query, each outside call, COMMIT and ROLLBACK. BEGIN runs with the step after it, because it takes no snapshot or lock.
- **Equal requests:** for a double tap only the orders that A starts are run. The rest mirror them.
- **Outside calls:** `outside.call` stands in for a payment provider. A rollback does not undo it. A repeated key runs once.
- **Model:** `LLM_GATEWAY_URL` points at an OpenAI-compatible address. `LLM_API_KEY` and `LLM_MODEL` are optional.
- **Tests:** the order counts for the small handlers are worked out by hand in the comments.
- **Not included:** more than two requests, a different request after the server dies, calls between services, MongoDB, sign-in.
