# postgres-columnar-sync-auditor

An analytics copy of an application database is only useful if it is right. This demo streams
changes from Postgres into columnar files, checks the copy against the source, and has a model
explain any difference. Code checks the model's explanation before anyone acts on it.

Live: https://postgres-columnar-sync-auditor.demo.tanglement.ai

![The page after a run and its repair](docs/screenshot.png)

## Try it (about three minutes)

1. Click **Large values lost on update**. Row counts agree, and one column's checksum does not.
2. Click **Ask the model why**. The page shows the model's answer, whether the checks accept it,
   and a proposed repair.
3. Click **Draft the incident review**. A draft with a blaming phrase or a number that is not in
   the evidence is thrown away.
4. Click **Approve and run**. The table is copied again and the report turns green.
5. Ask a sample question. The answer is compared with Postgres, and the page shows how many bytes
   of the columnar table the query needed. Then try the destructive statement.
6. Read the table at the bottom: which check catches which defect.

## Why it is built this way

- Row counts alone are the usual health check, and they miss two of the four defects here.
- The defects are the ordinary ones in change data capture: ignored deletes, a batch delivered
  twice, large values an update does not resend, and a new column nobody carried over.
- The model never decides what is true. It proposes a cause, writes prose and writes SQL; checks
  in code accept or reject each one, and a person approves the repair.
- If no model is reachable, the page says so and the rest still works. The tier that answered is
  always shown.

## Limits

All data is synthetic and the table is small. The manifest of snapshots is a minimal table format,
not Iceberg or DuckLake. The repair recopies the whole table, which a large one would not allow.
The verdict rules were written for these four defects; the table at the bottom measures the checks,
not the model.

## Technical details

- Source: a private Postgres cluster inside the container, `wal_level=logical`, read through the
  built-in `test_decoding` plugin with peek-then-advance on the replication slot.
- Warehouse: append-only Parquet delta files (pyarrow, zstd) and `manifest.json`; DuckDB merges
  them on read. A watermark on the log position makes redelivery harmless.
- Reconciliation: row counts, id sets, schema, then a checksum per column.
- SQL guard: one SELECT over `orders`, allow-listed functions and columns (sqlglot). DuckDB runs
  with external access off; Postgres runs it read-only with a timeout.
- Model calls: OpenAI-compatible gateway at `LLM_GATEWAY_URL`.
- `./run.sh` starts it locally with Docker. `python -m colsync.evaluate` runs the regression gate
  (needs Postgres server binaries). `pytest` covers the decoder, loader, checks and guard.
