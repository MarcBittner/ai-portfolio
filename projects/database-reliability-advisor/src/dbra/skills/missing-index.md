---
id: missing-index
title: Slow query after a release
cause: missing_index
dimension: query
action: create_index
---
## Symptoms
p95 and CPU rise on a primary right after a release. The slow query log is dominated by one new query fingerprint, each execution examining millions of rows to return a handful. The plan is a sequential scan on a large table.

## Mitigation
Create the index the plan analysis recommends, with CREATE INDEX CONCURRENTLY so writes are not blocked. Creating an index is a mutating action: propose it, wait for a DBRE to approve, and record who approved it. Check the table's index count first: every index adds write cost.

## Verify
After the index is built, the same fingerprint plans as an index scan and p95 returns to baseline within one window. Add the query and index to the service's data-access review notes.
