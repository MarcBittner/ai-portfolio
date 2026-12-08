# embedded-analytics-sdk

A software product wants to give each of its customers reports and dashboards inside the product, without building a query engine. This demo is that feature, end to end: a customer types a question in plain English, and the widget answers with a chart, a table, a one-sentence summary and the exact SQL that ran. Every answer is limited to that one customer's data by a signed token.

**Live:** https://embedded-analytics-sdk.demo.tanglement.ai (synthetic data for three fictional payment companies, no sign-in)

![A plain-English question answered with a chart, summary and SQL](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. You are the first fictional company. The question box already holds "Failure rate by rail, last 30 days". Press **Ask**. You get a bar chart, a summary, and a badge saying whether a model or plain rules planned the query. One rail stands out. Open **SQL that ran**.
2. Click step 2 in the left list (**Monthly volume**): a line chart. Press **Pin to dashboard**; the report stays under the widget and is re-run each time the page loads.
3. Click step 3 (**Top 5 customers by volume**) and press **Export CSV**.
4. Click step 4 ("Show me the volume of every tenant"): it is refused, with no SQL built. Step 5 ("Predict next month's volume") says it cannot compute that rather than guessing.
5. Switch the company in the top bar and run step 1 again: different numbers, same widget.
6. Open the **Isolation** tab and press the buttons: an edited token is rejected (401), a missing token is rejected, and the cross-tenant and SQL-injection questions return no data.
7. Open the **Eval** tab: 52 labelled questions scored per class, and a tenant-leak count that must be zero.

The **Embed, API, CLI** tab shows the same engine as a script tag, an HTTP API and a command line.

## What it shows

- **The model plans, code decides.** The model turns a question into a small JSON plan (metric, grouping, filters, number of days). It never writes SQL. Code checks the plan against a whitelist, compiles parameterised SQL, and runs it read-only. A plan with an unknown field, a made-up column or a tenant is thrown away and the rules planner answers instead; the page says which one answered.
- **Isolation is structural.** The tenant comes from the token and is bound into every query as a parameter. Nothing in the question or the model's plan can name a tenant, and questions that try are refused before any model call.
- **Honest labels.** The plan and the summary sentence each say whether a model, which tier of the shared gateway, or code produced them. A model's sentence is kept only if every number in it is in the result.
- **A report is a saved plan.** Pinned reports store the plan, not the numbers, so a dashboard stays current and is checked again on every read.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8051
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
./run.sh ask --tenant t_halcyon "failure rate by rail, last 30 days"
```

Set `LLM_GATEWAY_URL` to let a model plan; without it everything works on the rules planner.

## Technical details

- Python 3.11, FastAPI, the standard library, `sqlite3` in memory, and a framework-free JavaScript widget (`static/sdk.js`, `Analytics.mount(el, {token, apiBase, mode})`). It draws charts as SVG and builds the DOM with `textContent` only. A React wrapper would be a thin layer over `mount`; this repo does not include one. Container: 256 MB, non-root, `$PORT`, `GET /health`.
- `data.py`: seeded generator for three tenants, rails, regions, statuses, customers, fees. One planted story: the first tenant's ACH failure rate jumps in May. The SQLite connection has an authorizer that allows `SELECT` on one table and nothing else, so even a bug cannot write or read `sqlite_master`.
- `spec.py`: the plan schema, validation (unknown keys, columns, values and out-of-range numbers are errors) and the SQL compiler. Filter values and the cut-off date are bound parameters; the tenant predicate is always first. "Last N days" counts back from a fixed date, 2026-06-30, so results do not drift.
- `planner.py`: the rules planner and the refusal pattern (other tenants, tenant ids, tenant names, SQL keywords, comments, instruction-override phrases). `ai.py`: the model plan and the model summary, with the checks above. `engine.py` is the one code path used by the widget, the API, the CLI and the eval.
- `auth.py`: HMAC-SHA256 signed tokens with an expiry. `POST /api/v1/token` exists only so the demo can sign in as any fictional tenant; a host app signs on its own server. The signing key is random per process unless `TOKEN_SECRET` is set.
- `evaluate.py`: 52 labelled questions in eight classes. Scores exact plan match, identical rows when executed for all three tenants, and tenant leaks. The questions were written by the same author as the planner; 20 of them were written after the planner as a held-out set and scored 15 of 20 before I fixed the planner for the misses, after which all pass, so they now work as regression tests. This measures the rules planner against these phrasings, not against real users. `./run.sh eval --ai` scores the model planner through the gateway the same way (slow; not in CI). A test replaces the planner with a wrong one to show the gate can fail.
- The model tier on the demo host is a small CPU model (the 1.5B lane, plans are capped at 60 tokens), so plans can be wrong or malformed. Harmless formatting slips ("30", "null") are normalised, anything else outside the whitelist is rejected, and when a valid plan differs from the rules plan the page says so and shows what the rules would have run. A failure rate filtered by status is rejected as meaningless. The guided questions' gateway requests are recorded in the gateway's prewarm file so they answer from its cache.
- Not built: row-level security inside a customer's own organisation, joins across tables, arbitrary SQL, real data sources, and a React package.
