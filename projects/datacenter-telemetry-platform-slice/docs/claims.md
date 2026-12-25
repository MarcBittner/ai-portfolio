# Claims checked for the README

- "The `/v1` and `/v2` data routes take the operator from the signed token." | src/dtp/api.py:35 | asked /v2/assets with an x-tenant-id header and a tenant query value of another operator: own assets came back
- "A header or query value naming another operator does not change the result." | src/dtp/api.py:35 | same run
- "The assistant reaches data through declared tools." | src/dtp/tools.py:176 | read ask(): the sole data access is call(scope, ...)
- "A reworded answer is checked for numbers." | src/dtp/tools.py:157 | numbers_ok("3 racks at 4 C","peaked at 34.1") is True and "forty racks" passes, as the limit states; tests refuse 99
- "Rejected readings are kept with a reason." | src/dtp/ingest.py:20 | sent the bad batch: four reasons, listed by /v2/dead-letters
- "The limit: some malformed input is not set aside." | src/dtp/ingest.py:36 | posted quality "x": HTTP 500
- "Times a 6-hour raw query and a 72-hour query, on hourly summaries and on raw points" | src/dtp/api.py:150 | pressed the latency button on the live page: three rows
- "Data: 3 operators, 108 sensors and 93,312 readings over three days, built at start from a fixed seed." | src/dtp/data.py:49 | counted the rows: 93312 readings, 108 points
- "Known fault: the \"Power by hall\" button fails with a server error, because the query names a column that does not exist." | src/dtp/repo.py:27 | local call raised "no such column: r.value"; the live demo answered 500

## Not run

Nothing. The Try it steps were run on the live address in Chromium. The tests (25 passing) and the server were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
