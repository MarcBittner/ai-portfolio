# drug-price-lookup-api

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drug-price-lookup-api-demo.tanglement.dev

![A drug's list and plan net price beside a plain-language question and its sourced answer](docs/screenshot.png)

A health plan pharmacy team gets asked what a costly drug costs, and the answer depends on the date and on which price file it came from. This demo gives the price in effect on any day, names the file and effective date, keeps contract prices from staff who may not see them, and checks what an AI says before showing it. All drugs, prices and files are invented.

## Try it

1. Leave **Signed in as** on *Pharmacy analyst*. Arvelix shows a **List price** of $3,380.00 and a **Plan net price** of $2,105.40. Change **Price as of** to 01/01/2027 and the list price becomes $3,495.00, from the next file.
2. Press **Ask** on the question about March 2026. The answer gives $3,220.00, effective 2026-01-01. The line under it says who wrote it and whether it passed the checks.
3. Press **Price files**. `list-price-2026-07.csv` shows three rejected rows with the reason for each.
4. Press **AI answer checks**, then **Run known-answer checks**: 7 of 7 passed. Press **Check this answer**: the prepared sentence is **Blocked** because it states a price that is not on file.
5. Set **Signed in as** to *Member services* and press **Price files**: `403`. Press **Lookup**: the plan net price is gone.

## Why it is built this way

- The model never picks the data. Code finds the drug and date and runs the same lookup as the API, under the caller's role.
- A model reply is shown only if every amount and date is in the record and it names the file. Otherwise a fixed sentence built from the record is shown, and the screen says so.
- Permissions are enforced twice: the handler checks the role, and the database role cannot read a view it is not allowed to see.
- A missing price is reported as missing. It is never zero and never the nearest guess.

## Technical details

- Python 3.11. Six AWS Lambda handlers for API Gateway HTTP API events (`src/drugref/handlers.py`).
- PostgreSQL 15 through psycopg: parameterised SQL, read-only transactions, one database role per user role, requests read only from approved views.
- Locally and in this live demo, a small FastAPI adapter stands in for API Gateway and builds the same event. The sign-in selector sends demo tokens in place of a JWT.
- `infra/main.tf` declares the functions, routes, JWT authorizer and log groups. It has not been applied to a cloud account, and no packaging step is included.
- One JSON log line per request: request id, handler, role, status, milliseconds. A server fault returns the request id and no detail.
- Tests: pytest against a real PostgreSQL covering dates, missing data, error responses, allowed and denied access, approved fields, file rejects and the answer check. Run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the fixed sentence is used.
- Not included: Redshift, S3, real sign-in, schema migrations.

```sh
docker build -t drug-price-lookup-api . && docker run -p 127.0.0.1:8080:8080 drug-price-lookup-api
```
