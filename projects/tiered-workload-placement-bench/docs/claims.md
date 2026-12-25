# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (8 passed), `uvicorn tierbench.api:app`. Live: headless Chromium, 2026-12-24.

- "Code decides the placement." | src/tierbench/place.py:37 | read place(); live table and Re-place with dashboard 0.5
- "It takes the cheapest tier whose p95 meets the target." | src/tierbench/place.py:37 | read place(); live table
- "For a heavy scan, the row store or serving tier is ruled out if scans there slow light queries 1.5 times or more." | src/tierbench/place.py:24 | read place(); live rollup row listed both shared tiers as lost at 2.29x and 14.22x
- "If no tier qualifies, the fastest is shown and marked as missing the target." | src/tierbench/place.py:41 | live dashboard row at 0.5 ms turned amber with "no tier meets the target"
- "The timings are measured." | src/tierbench/bench.py:77 | read measure() and api lifespan
- "The three tiers are SQLite, DuckDB in memory and DuckDB over a Parquet file on one thread." | src/tierbench/tiers.py:17 | read Tiers.connect
- "The note's figures are checked, but not all of them." | src/tierbench/memo.py:37 | probe check() and the second reader's stub model
- "The draft must quote each workload's p95." | src/tierbench/memo.py:31 | probe check(): text with no figures rejected; live draft rejected for a missing p95
- "A figure such as 987654 rejects the draft when nothing measured, no cost, target or workload name is close to it." | src/tierbench/memo.py:39 | probe check(): 987654 rejected
- "Numbers in words or with commas, small whole numbers and digits stuck to letters can slip through." | src/tierbench/memo.py:11 | second reader: "1,000 users", words and "x500" accepted; probe: "12 times faster" accepted
- "It does not check that a figure sits beside the right workload." | src/tierbench/memo.py:31 | probe check(): swapped names accepted
- "The model picks a shape, not a tier." | src/tierbench/memo.py:81 | read classify()
- "A reply with other text is dropped and a keyword count chooses instead, parts of words included." | src/tierbench/memo.py:81 | read classify()
- "With no hit it picks the dashboard." | src/tierbench/memo.py:70 | POST /api/describe "bake a cake" with no gateway: dashboard
- "The match uses the built-in targets, not the ones you typed." | src/tierbench/api.py:91 | read describe()
- "It works without a model." | src/tierbench/memo.py:81 | no LLM_GATEWAY_URL: memo and describe both answered
- "250,000 invented decisions for 200 tenants" | src/tierbench/tiers.py:17 | live page showed 250,000 rows
- "median time multiplied by assumed hourly rates: row store 2.0, serving 3.5, batch 0.6." | src/tierbench/place.py:9 | read cost_per_1m

## Not run

- Run with `--port 8080`: run on port 8124 instead.

## Pictures

Pending.

## Unsure

The repository lists this demo as taken down on 2026-12-20; the address still served the app on 2026-12-24.
