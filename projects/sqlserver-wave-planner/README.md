# Plan the move from an old SQL Server warehouse to Databricks

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sqlserver-wave-planner.demo.tanglement.ai)

It reads the SQL of a warehouse and answers three things: which items a converter rewrites, which need a person and why,
and in which groups and on which dates they move. The shop, its 40 items and the days of work are made up.
Nothing is run on Databricks.

**Live: [sqlserver-wave-planner.demo.tanglement.ai](https://sqlserver-wave-planner.demo.tanglement.ai)**

## Try it

1. Press **Make the plan**.
2. Press **− one** under Engineers. The last day moves, and another item holds it up.
3. Pick a week nobody works. Every later date moves.
4. Tap `mart.last_sale_per_store` to see T-SQL `CROSS APPLY` beside the Databricks `LATERAL` join.

## How it works

- [sqlglot](https://github.com/tobymao/sqlglot) reads each statement as T-SQL and writes Databricks SQL, which is parsed once more in the
  Databricks dialect. A grammar check only.
- A person is needed where sqlglot cannot convert (procedure wrappers, cursors, loops, error handling), and where it would write
  something wrong: `@@ROWCOUNT` comes out as broken text, and `SMALLMONEY` as `DECIMAL(6,4)`.
- Dependencies are the table names in the SQL. A reader of a table waits for the procedure that fills it. Names inside text strings are not seen.
- Within a group the longest object goes to whoever is free first. Monday to Friday, no public holidays.

Databricks' [Lakebridge](https://databrickslabs.github.io/lakebridge/docs/overview/) is the tool used for real moves (analyzer,
transpiler, reconciler). This project does the first two on a small scale with sqlglot and does not reconcile data.

```bash
pip install -e '.[dev]' && pytest && uvicorn waveplan.main:app --app-dir src --port 8080
```
