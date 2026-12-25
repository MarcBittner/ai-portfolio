# Cycleledger: campaign contributions by election cycle

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby 3.1](https://img.shields.io/badge/Ruby-3.1-CC342D)
![Rails 7.2](https://img.shields.io/badge/Rails-7.2-CC0000)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)

People who follow campaign money want to know who raised what, and to ask follow-up questions
without writing SQL. This app totals contributions per committee, shows how the database ran
that query, and turns a question into SQL that you can read.

The donors, committees and amounts in the sample data are invented.

![Totals per committee for one election cycle, above the query plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cycleledger/docs/main.webp)

## Try it

Start it locally first, as shown under Run it.

1. Open http://127.0.0.1:8080. Under "Who raised what" you see totals for the 2024 cycle and one row per committee.
2. Read "How the database ran it". It names the partition read, contributions_2024. Pick `2022` in **Election cycle** and it changes.
3. Under "Ask a question", press **top occupations**. You see the SQL that ran and its rows.
4. Press **DROP TABLE contributions**. The page says it was rejected by the guard.

## What it does

| Part | What it does |
|---|---|
| Who raised what | Total, donors, itemized and unitemized money per committee |
| How the database ran it | Runs `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` on the same query and shows the partition read, time and indexes |
| Ask a question | Turns a question into SQL and checks it. When the SQL runs, shows it with its rows |

## How the AI is kept honest

- **One guard checks model SQL and typed SQL.** Typed text counts as SQL when it starts with a verb such as SELECT or DELETE. The guard wants one SELECT or WITH statement, without comment marks, and without listed words such as DELETE or SET outside single-quoted text. Unusual quoting can slip a listed word past it. It does not limit what is read: a visitor can list donor names and postcodes.
- **Then the SQL runs in a read-only transaction.** The database refuses writes such as taking the next number from a sequence. This is not a sandbox: there is no time or row limit, and a SELECT can still change settings of its database connection.
- **The SQL is shown beside the rows.** Without a model, a few fixed question types are recognised and other questions get totals for one cycle, so read the SQL before the numbers.
- **The committee table involves no model.** A donor is itemized when their total to one committee in the cycle is over $200. The donors figure at the top adds up committees, so someone who gave to three counts three times.

![A refused statement under the question box](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cycleledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Rails API]
  A --> R[Rollup and plan] --> D[(PostgreSQL, one partition per cycle)]
  A --> C[Question to SQL]
  C -->|question text| M[Model provider]
  C --> G[SQL guard] --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby, Rails API mode, Puma |
| Data | PostgreSQL, `contributions` range partitioned by cycle |
| AI | Optional: Anthropic, OpenAI, Ollama or OpenRouter, else fixed rules |
| Page | One static HTML file |
| Tests | The Rails test runner |

## Run it

Needs Ruby 3.1 or later, Bundler and PostgreSQL, with a role `app` (password `app`) that can create databases. Tests use a second database whose name has a `_test` suffix.

```bash
cd projects/cycleledger
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **Privacy:** there is no sign-in. With a key set or Ollama answering, a typed question can go to that provider. A request whose mode is offline sends none. Rows are not sent. Text that starts with SELECT, DELETE or some other SQL verbs is not sent either.
- **A trap:** a question that starts with a word such as "Do" or "Create" is read as SQL and refused.
- **The plan:** on the sample data PostgreSQL reads the one partition without using an index, although an index for the query exists.
- **Data:** by default, seeding makes 12,000 contributions for each of the cycles 2022, 2024 and 2026, from a fixed random seed.
- **Limits:** SQL longer than 4,000 characters, after outer spaces are trimmed, is refused. The named question about itemized donors groups by donor across committees, so it differs from the table.
- **JSON:** the routes include `GET /rollups`, `/plan`, `/llm`, `/health` and `POST /ask`.
- **Tests:** 80 tests run against a real database.
- **Not included:** no screen or route loads your own data. An ingest job exists, but the web app does not call it.
