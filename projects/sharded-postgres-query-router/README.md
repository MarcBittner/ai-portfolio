# sharded-postgres-query-router

![a revenue query split across four shards and checked against one database](docs/screenshot.png)

A router that sits in front of a sharded database and makes ordinary SQL keep working. Customers and orders are spread over 2, 4 or 8 shards by customer id. Paste or pick a statement and the router decides whether one shard can answer it, whether every shard must work on a piece and the pieces be combined, or whether it has to refuse. Every answer is then compared with the same query run on one unsharded copy of the data, so "it works" is something the page shows, not claims.

**Live:** https://sharded-postgres-query-router.demo.tanglement.ai · all data is generated and fictional. SQLite stands in for Postgres so the demo fits in 256 MB.

## Try this (about three minutes)

1. **One customer's orders.** The first statement is selected. Press "Route it". The customer id is in the WHERE clause, so exactly one shard is hit and the statement passes through unchanged.
2. **Revenue by region.** No customer id, so all shards work. Read the two boxes: what each shard computes (sums and counts) and what the router does with them. The average is rebuilt from sums and counts, never averaged from averages. The green bar says the rows equal the unsharded answer. Change "Shards" to 8 and route again: same rows.
3. **Distinct buyers.** A distinct count cannot simply be added across shards; watch how many rows the shards send back.
4. **Top customer per region.** This uses a window function, which the planner cannot split. Press "Ask the model for a rewrite": the model proposes one query to run on each shard and one to merge the results. The page runs both and keeps the proposal only if it equals the single-database answer. If the model fails, the page says so and shows the stored rewrite instead.
5. **A multi-shard write.** An UPDATE without the customer id is refused with the reason.
6. **Wrong proposals.** Press the four buttons under the result: an average of averages, a top-1 per shard, a DELETE hidden in the scatter query, a merge that reads the real table. All are rejected.
7. **Reshard tab.** Rehearse going from 2 to 4 shards while writes continue. Run it clean, then run it again losing one live write: verification catches the missing row and blocks the cutover.
8. **Eval tab.** Every statement at 2, 4 and 8 shards, the wrong proposals and the reshard drill, offline.

## Why it is built this way

- The planner is plain code over a real SQL parser. It never asks a model whether a query is safe to split.
- The model is used only where the planner gives up. Its answer is two SELECT statements, checked for shape, run on every shard, and compared row for row with the unsharded result. A wrong answer is rejected whatever model produced it.
- A write that cannot name one shard is refused, because making it atomic across shards needs a two-phase commit that this router does not pretend to offer.
- A reshard only cuts over after every new shard's row count and checksum match what the old rows hash to. Traffic stays on the old shards until then.
- The page says which model answered, or that none did.

Limits: this is a small Python model of the routing logic, not a Postgres wire-protocol proxy; the SQL subset is the common part of SQLite and Postgres; the dataset is synthetic.

## Run it locally

```bash
cd projects/sharded-postgres-query-router
pip install -e ".[dev]"
PYTHONPATH=src uvicorn shardrouter.api:app --port 8080
PYTHONPATH=src python -m shardrouter.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model for a rewrite". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, `sqlglot` (Postgres dialect parser), stdlib `sqlite3`, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Data** (`data.py`): 400 customers, 6,000 orders (skewed so some customers are heavy), a 4-row `regions` table copied to every shard. `shard_of(key, n) = ((key * 2654435761) mod 2^32) mod n`; shard counts are powers of two so 2 -> 4 moves half the customers.
- **Planner** (`planner.py`): finds `customer_id = const` or `IN (...)` in the WHERE clause to prune the fan-out; allows joins on the shard key and joins to the replicated table; turns COUNT, SUM, MIN, MAX and AVG (also inside HAVING and ORDER BY) into per-shard partial columns plus a merge expression; adds the column to the shard grouping for COUNT(DISTINCT); sends `LIMIT + OFFSET` to each shard for plain row queries. Window functions, subqueries, CTEs, UNION, joins off the shard key and other aggregates are classed "needs a rewrite".
- **Execution** (`execute.py`): scatter runs on each target shard, the gathered rows go into an in-memory table `partials`, the merge SQL runs over it. `prove` runs the original on the unsharded copy and compares (ordered if the query has ORDER BY, floats rounded to 6 places).
- **Model path** (`router.py`, `guard.py`): the shared llm-gateway at `LLM_GATEWAY_URL`; identical prompts for the guided statement so the gateway cache serves them. The gateway's offline tier is treated as "no model answer". The guard needs one SELECT for scatter over known tables and one SELECT for merge reading only `partials`.
- **Reshard** (`reshard.py`): plan, backfill, dual-write 40 live inserts, verify count and checksum for each of 4 shards x 2 tables, cutover only if all 8 match.
- **Tests** (`tests/`, 79): planner classes, routed result equals the unsharded result for every guided statement at 2, 4 and 8 shards, wrong proposals rejected, model path with a stub gateway (accepted, rejected, garbage, offline tier), reshard clean and lossy, API.
