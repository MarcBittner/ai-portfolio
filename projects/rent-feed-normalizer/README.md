# rent-feed-normalizer

Property managers send their rent rolls in whatever shape their software exports. One sends a
spreadsheet with dollar strings and free-text status, one sends JSON with rent in cents, one sends a
pipe-separated file with European decimals. Before anyone can ask a question of that data, it has to be
one table that is correct and fast. This app is that layer: a pipeline reads three fictional feeds,
writes one SQL schema, refuses bad rows with a recorded reason, and serves the result through a GraphQL
API. A last panel shows the query plan before and after an index at 200,000 rows.

Live: <https://rent-feed-normalizer-demo.tanglement.dev>. All data is fictional.

## Try it (about three minutes)

1. Press *Run feed A*. Five units go in, three rows are refused: a rent of "n/a", a date that does not
   exist, and an unreadable one. The reasons are listed under *Rows the pipeline refused*.
2. Press *Run feed B*, then *Run feed C*. The same unit arrives as `101`, `0101` and `A-4` / `A4`; it is
   matched to one row, and the newer feed wins. Unit HRB 102 changes rent from the older feed to the newer.
3. Press *Run all three again*. Every row reads "unchanged" and nothing is inserted: a re-run is safe.
4. In the GraphQL box, run the query as it is, then delete a field and run it again; the API returns only
   what you ask for. Try `units(status: "occupied")`.
5. Press *Add 200,000 units*, then *Query without index* (a full table scan) and *Query with index* (an
   index search). The page prints the plan and the time for both.

## Why it is built this way

- **Rows are never silently dropped or repaired.** A row that cannot be read goes to the reject table with
  its line, a code and the raw text, so someone can fix the source.
- **Re-runs change nothing.** Each row has a content hash and a key of property and unit; a feed that
  arrives twice, or out of order, leaves the table as it was. An older row never overwrites a newer one.
- **The schema carries the rules.** Rent must be positive and status one of three values, enforced by the
  database as well as by the code.
- **The plan is shown, not claimed.** The scale panel prints `EXPLAIN QUERY PLAN` and the measured time.

## Run it

```bash
docker build -t rentfeed .
docker run --rm -p 8080:8080 rentfeed
```

## Technical details

- Python 3.11, FastAPI, Strawberry GraphQL at `/graphql`, SQLite in memory (one container, resets on restart).
- `normalize.py` holds the per-field rules; `pipeline.py` the idempotent load; `scale.py` the index demo.
- SQLite stands in for the production SQL database; the schema uses plain SQL types, keys and CHECK constraints.
- Tests: `pytest` covers parsing per vendor, cross-vendor unit matching, idempotent re-runs, newest-wins,
  reject reasons, the GraphQL endpoint and the plan change with an index.
