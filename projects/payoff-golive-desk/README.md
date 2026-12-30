# Payoff go-live desk

Take one customer of a debt payoff API live. A budgeting app needs four things the API does not offer by default, and
its own code mishandles retries and webhooks. Switch on per-customer options, fix the client, and get through a
go-live check that replays launch week: a lost response, a repeated webhook, a late one and a returned payment. Then
write the integration guide, with a TypeScript client.

Live: https://payoff-golive-desk-demo.tanglement.dev

The customer, API, debts and money are made up. No bank or payment network is connected. The sandbox endpoint
checks and prices a request and stores nothing.

## Run

    pip install -e ".[dev]" && uvicorn golive.api:app --port 8080
    pytest && ruff check .

API reference at `/docs`, OpenAPI spec at `/openapi.json`.
