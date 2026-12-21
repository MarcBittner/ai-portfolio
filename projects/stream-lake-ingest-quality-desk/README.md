# stream-lake-ingest-quality-desk

A data-platform team's daily problem in one page: events from a messaging product arrive on a partitioned stream, a consumer group lands them in a data lake, and the platform has to keep the lake correct and the lag inside its target while workers fail. Press the buttons, break a worker, then query the lake.

**Live:** https://stream-lake-ingest-quality-desk-demo.tanglement.ai  (fictional accounts and numbers)

## Try this (about 3 minutes)

1. **Load and drain.** Press *Produce 2,000 events*. Six partitions fill; total lag shows over the 300-event target. Press *Run consumers until lag is 0*. The table shows each partition's committed offset catching up. Quarantine reasons (missing account, bad units, event older than the 2-day window) and dropped duplicates are counted.
2. **Break a worker.** *Reset*, produce again, press *Run 2 rounds*, then *Crash worker 0*. It had written a batch to the lake but died before committing the offset. Its partitions move to the other workers, which read that batch again. "Re-read after crash" rises, and "Duplicates dropped" rises by the same number, so the lake row count stays correct.
3. **Rebalance.** *Bring worker 0 back*, or *Scale to 6 workers*: partitions are reassigned and the log says so.
4. **Query the lake.** Press *Events per day*, *Top 5 accounts by units*, *Delivery rate per account* (sent vs delivered), *Why events were quarantined*. Try `DELETE FROM silver`: the console refuses.

## Why it is built this way

- Offsets are committed after the lake write (at-least-once). A crash can repeat work but never lose it; the primary key on `event_id` makes the repeat harmless, so the result is the same as exactly-once.
- Every event is checked before it reaches the lake. Rejected events are kept in a quarantine table with partition, offset and reason, so they can be fixed and replayed rather than silently lost.
- Lateness is judged against the stream's watermark, not the wall clock, so a replay gives the same answer as the first run.
- Lag is shown per partition and as one number against a target, since a single hot partition is the usual cause of a missed freshness target.

## Technical details

- Python 3.11, FastAPI, one static page, no build step.
- `stream.py`: seeded producer, 6 partitions keyed by account, injectable defects (duplicate, bad schema, late).
- `pipeline.py`: consumer group (partition assignment, rebalance, crash before commit, 50-event batches), checks, in-memory SQLite lake with `silver` and `quarantine` tables.
- `lakesql.py`: read-only console (one SELECT/WITH, `query_only`, 200-row cap, 3 s budget). The SQL is plain ANSI and ports to Athena or ClickHouse with minor changes.
- State lives in memory and resets on restart. Tests: `pytest` in `tests/`.
