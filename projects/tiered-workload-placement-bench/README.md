# tiered-workload-placement-bench

An analytics store has to stay fast for customer-facing queries while a larger platform is built
behind it. The hard part is deciding where each workload lives. This demo times five realistic
workloads on three tiers (a row store, a columnar serving tier and a Parquet batch tier), then
places each one by measured latency, cost and isolation instead of by vendor claims.

Live: https://tiered-workload-placement-bench.demo.tanglement.ai

## Try it (about three minutes)

1. Read the **Placement** table. Each row shows the tier chosen and the reason every other tier
   lost (over the latency target, or a heavy scan that slows light queries there).
2. Change the dashboard target to `0.5` and press **Re-place**. If no tier can meet it, the row turns
   amber and says so; it does not pretend.
3. Read **Isolation**: the dashboard query's p95 alone, then while two full-table scans run on the
   same tier. This is why a heavy workload is kept off a tier that serves customers.
4. Press **Draft the architecture note**. A model writes it from the table. Code rejects the draft
   if it invents a number or leaves out a workload's measured p95, and the page says who wrote what you see.
5. Describe a new workload in a sentence and press **Match**. The model picks the closest measured
   shape from a closed list; the placement shown is that shape's measured result.

## Why it is built this way

- The three tiers are real engines on the same data: SQLite (row store, B-tree indexes), DuckDB over
  an in-memory table (columnar serving) and DuckDB over a Parquet file on one thread (batch).
  Every latency on the page was timed when the service started, or when you press **Re-run**.
- Placement is a short rule in code: cheapest tier whose p95 meets the target, and heavy scans are
  excluded from a shared tier whose measured slowdown is 1.5x or more.
- The model never decides placement or makes up figures. It writes prose and chooses a workload
  shape; code checks both.
- If no model is reachable, the page says so and the rest keeps working.

## Limits

One synthetic table (250,000 decisions) on one small container, so absolute times are small. Cost
uses assumed hourly rates, not a price list. The engines stand in for the three roles and are not
any particular vendor's product. Interference is measured with two scan threads, not production
traffic.

## Technical details

- `tiers.py` builds the data with DuckDB (seeded), writes Parquet and loads SQLite.
- `bench.py` runs each workload on a fresh connection per tier (warm-up, then p50 and p95) and the
  interference test with background threads.
- `place.py` holds the rate table and the rule; `memo.py` the model calls and the number check.
- Model calls go to the OpenAI-compatible gateway at `LLM_GATEWAY_URL`.
- `./run.sh` starts it with Docker. `pytest` covers the engines, the rule, the number check and the API.
