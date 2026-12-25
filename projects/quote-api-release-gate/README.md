# Release gate for an insurance quoting API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quote-api-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Postgres 17](https://img.shields.io/badge/Postgres-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![PostgREST](https://img.shields.io/badge/PostgREST-444444)](https://postgrest.org/)

A small database change can quietly alter a premium, show one agency another agency's quotes or
slow a list. This app applies a change to a test database and repeats the same client requests
before and after. It blocks the change when a request starts failing, its last reply has other
rows or values, or reads slow past a threshold.

**Live demo: [quote-api-release-gate.demo.tanglement.ai](https://quote-api-release-gate.demo.tanglement.ai)**

All agencies, quotes and premiums are invented.

![A premium refactor blocked because values changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quote-api-release-gate/docs/main.webp)

## Try it

1. **Refactor the premium calculation** is already selected. Press **Run the gate**. The verdict reads "blocked: data": the request for premiums still returns 200, but values moved.
2. Press **Explain and fix**. A rule fix written by hand appears if the model's does not pass.
3. Choose **Recreate the report view with a new column** and press **Run the gate**. It reads "blocked: access": the new view returns other agencies' rows.
4. Choose **Drop an index that looks redundant** and run it. Expect "blocked: latency", with p50 and p99 before and after. Open a **query plan**. Timing varies by host.
5. Choose **Add a nullable underwriter note column** and run it. It reads "safe to ship".

## What it does

| Part | What it does |
|---|---|
| Pick a change | Six prepared database changes, each with its reason and SQL |
| Verdict | One line per replayed request with before, after and the finding; a failed request shows its status and no timings |
| Ask the model for a fix | Shows what a model proposed, if one answers, and the replay of its fix or of a rule fix |
| Gate accuracy on labelled changes | The six verdicts against their expected ones, run at start-up |

## How the AI is kept honest

- **The replay decides, not the model.** The proposed statement is applied to a real Postgres and the eight client requests run again. It passes only when the gate finds nothing and the statement raised no error. The limit: the verdict covers only what those eight reads return, and none of them reads the `agencies` table.
- **A few statement shapes are run.** A statement must start as an index creation, a view or policy change, or a RENAME COLUMN on a table named without its schema. A short list of words and comment marks is refused. It runs as `api_owner`, which is not a superuser, with a 3 second statement timeout. The limit: an allowed shape can still be harmful.
- **Values are compared, not only status codes and fields.** A premium that differs between the last reply before and the last reply after blocks the change. The limit: only one agency's first 50 premiums are read, and in an agent's quote list, which has no `agency_id`, another agency's rows show up as "breaking", not "access".
- **The gate runs without a model.** When none answers, the page says so and shows the rule fix. The limit: a model reply with null content returns HTTP 500.

![A report view blocked for returning another agency's rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quote-api-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A -->|eight GET requests| R[PostgREST]
  R --> D[(Postgres with row level security)]
  A -->|apply and revert SQL| D
  A -.->|explain and fix| M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Database | Postgres 17 |
| API under test | PostgREST 13 |
| Page | One static HTML file |
| Model | Optional chat completions endpoint |
| Tests | pytest and a run of the six labelled changes |

## Run it

Needs Docker. The image holds Postgres, PostgREST and the app.

```bash
cd projects/quote-api-release-gate
docker build -t quote-api-gate .
docker run --rm quote-api-gate python -m quotegate.evaluate
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL quote-api-gate    # http://127.0.0.1:8080
```

Leave `LLM_GATEWAY_URL` unset to run without a model.

## Technical details

- **Data:** 90,000 quotes, 20 agencies and 50 coverage guides, generated by `schema.sql`.
- **Callers:** `anon`, and agents of two agencies with HS256 tokens carrying `agency_id`. The quote policy reads that claim.
- **Gate rules:** access, breaking, data and latency, in that order of rank. Latency means p50 at least doubled, or p99 doubled with p50 up by half, with a rise of at least 2 ms.
- **Timing:** each request is sent 15 times to warm up and then 100 times with timing, from one client, and stops at its first failure. This is not a load test.
- **Order:** gate runs take turns.
- **Privacy:** a model call sends instructions with repair patterns, a schema outline, the change SQL, the findings and the first `X-Forwarded-For` address as a visitor id.
- **Not included:** writes, RPC functions, embedded resources, concurrent load and migration locks.
