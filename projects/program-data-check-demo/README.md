# program-data-check-demo

An analytics team serves several programs, each with its own source system. This tool runs one set of data quality
checks, written once in SQL, on every program, and reviews a change to a transformation before it merges.

Live: <https://program-data-check.demo.tanglement.ai>. All programs, offices and records are made up.

## Try it

- Read which programs can be reported from, in plain words, and open the rows that fail.
- Add one record to a program's source and see which checks catch it.
- Run the review on a proposed change: it is run beside the current query, and blocked when a check gets worse or the
  row count or fee total moves.
- Approve a safe change by name. A blocked one is refused by the server.

## Inside

Python 3.11 standard library and SQL (SQLite, in memory, built fresh for each request). Nothing a visitor sends is
stored, and no SQL from a visitor is run.

Run: `PYTHONPATH=src python3 -m checkdesk` (port 8080). Test: `pip install -e '.[dev]' && pytest -q`.
