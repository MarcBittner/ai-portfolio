# A check that blocks expensive Rails database queries

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rails-query-plan-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)
![ActiveRecord 7.2](https://img.shields.io/badge/ActiveRecord-7.2-CC0000)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)

Harmless-looking code can overwork a database. This app measures sample pull
requests and fails those over budget, showing the query plan.

**Live demo: [rails-query-plan-gate.demo.tanglement.ai](https://rails-query-plan-gate.demo.tanglement.ai)**

The fleet, its records and the pull requests are invented.

![A sample pull request blocked for running 51 queries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rails-query-plan-gate/docs/main.webp)

## Try it

1. Open the page. It runs the gate on **Show the last service date on the vehicle list** and blocks it: 51 queries against a budget of 5. Press **Apply the suggested fix and re-run**. It now passes with the same answer.
2. Press **Filter the fuel log by station**. The database reads 200,000 rows. Press **Apply the suggested fix and re-run**: the fix adds an index, and the rows read drop to 25.
3. Press **Open issue count in the header**. It is one query, but it builds 2,000 Ruby objects, so it is blocked.
4. Press **Ask the model to explain it**. A note to the author appears, with a label saying who wrote it.
5. Press **Run the check now**. A table compares the six sample pull requests with the result each is meant to get.

## What it does

| Part | What it does |
|---|---|
| Pull request list | Picks one of six samples and runs the gate on it |
| Run the gate | Shows the verdict, the measured numbers, a query and its plan |
| Apply the suggested fix and re-run | Measures the fixed code and says whether the answer changed. Healthy sample: none |
| Ask the model to explain it | Writes a note to the author about a blocked change |
| Run the check now | Compares the samples and fixes with their labels |

The budgets, as the gate measures them, are 5 queries, 500 loaded model objects, 5,000 rows read by table scan steps,
and 10,000 rows in the largest sequential scan. Going over one of them fails the change.

## Why it is built this way

- **The gate runs the pull request code the page shows.** The page does not run the older code beside it. Both come from the strings in `lib/changes.rb`, and a visitor picks one by its id. The limit: these are hand-written samples. It does not read a pull request from your repository.
- **Query time does not decide pass or fail.** It is shown, while counts of queries, objects and rows are gated. The limit: statements that do not start with `SELECT` are not counted, and rows are read from the first 100 plans.
- **The gate ends a run with a rollback.** The code and the sample index run inside a database transaction. The limit: this is not a sandbox for the Ruby code, and code that commits or returns early can keep its changes.
- **The model has no say in pass or fail.** It words a note after the gate has failed a change. Drafts with some unmeasured numbers, or a phrase such as "looks good", are dropped. The limit: a number written in words passes, and so does a wrong one that appears elsewhere in the facts, such as the 17 in "Station 17".

![The fuel log filter passing after the fix adds an index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rails-query-plan-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> W[WEBrick server.rb]
  C[bin/gate] --> G[Gate]
  W --> G
  G --> P[(PostgreSQL)]
  W --> R[Reviewer]
  R -.optional.-> M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Ruby 3.3 |
| Data access | ActiveRecord 7.2 |
| Database | PostgreSQL 17 in the Dockerfile |
| Server | WEBrick |
| Page | One HTML file with its script inline |
| Tests | Minitest |

## Run it

Needs Ruby 3.3, Bundler and a C compiler. Without `DATABASE_URL`, it also needs the
PostgreSQL server programs and a non-root user. Set `PG_BIN` if the programs are not under `/usr/lib/postgresql`.

```bash
cd projects/rails-query-plan-gate
bundle install
bundle exec ruby test/gate_test.rb
bundle exec ruby bin/gate fuel-vendor   # prints the review comment and exits 1
bundle exec ruby server.rb              # then open http://localhost:8080
```

## Technical details

- **How it counts:** queries and objects come from ActiveRecord notifications. Counted statements are run again under `EXPLAIN` with `ANALYZE`, up to the first 100. Rows read is an estimate from the plan's table scan steps.
- **Stable plans:** the database the app starts has parallel query workers, JIT and autovacuum off.
- **Your own server:** with `DATABASE_URL` set, the app uses a database named `fleet` there, creating it if needed, and may drop and reload tables in it. Use a throwaway server.
- **Data:** 2,000 vehicles and 200,000 fuel entries, among other rows, from `lib/seed.sql`.
- **Model:** set `LLM_GATEWAY_URL` to an endpoint serving `/v1/chat/completions`. No API key or model name is sent. Without it, the note on a blocked change is built-in wording and says so.
- **Privacy:** there is no sign-in. A model call includes the sample code, measurements, the suggested fix and any forwarded visitor address.
- **Labels:** a bad sample matches its label if the named rule fails; other rules may fail too.
- **Not included:** reading real pull requests or accuracy figures.
