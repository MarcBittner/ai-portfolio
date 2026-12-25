# Claims

- "The stored table keeps one row per event id." | src/lake_desk/pipeline.py:40 | local run: crash then drain, 1829 rows as without a crash
- "An offset is committed after the batch is written, and the event id is the primary key." | src/lake_desk/pipeline.py:116 | read _process(); test_crash_before_commit_replays_without_double_counting passed
- "The limit: a rejected event that is read again is written to the reject table again." | src/lake_desk/pipeline.py:103 | local run: 178 rows for 171 distinct partition and offset pairs
- "Rejected events are recorded." | src/lake_desk/pipeline.py:103 | live: reason query returned rows
- "For each one the id, partition, offset and reason are stored. The reasons are a missing field, bad units, or a time more than 2 days behind the newest event seen." | src/lake_desk/pipeline.py:13 | read check()
- "There is no button to replay them." | src/lake_desk/static/index.html:40 | read the page: no such button
- "The SQL box is for reading." | src/lake_desk/lakesql.py:18 | local: DELETE, WITH ... DELETE, two statements and PRAGMA all got 400
- "It refuses anything that does not begin with SELECT or WITH, and a second statement. SQLite is set to read-only while the query runs." | src/lake_desk/lakesql.py:24 | same probes
- "It returns up to 200 rows." | src/lake_desk/lakesql.py:27 | local: select * gave 200 rows
- "A semicolon inside quoted text is refused too." | src/lake_desk/lakesql.py:19 | local: select ';' got 400
- "Lag is shown for each partition and as a total." | src/lake_desk/pipeline.py:137 | live walk
- "The total is compared with a target of 300 events." | src/lake_desk/pipeline.py:138 | live: 2085 shown over 300
- "\"Re-read after crash\" shows 100, and the stored row count matches step 2." | src/lake_desk/pipeline.py:92 | live walk: 100 re-read, 1829 rows both times

## Not run

- `uvicorn` on port 8080: run on another port.

## Pictures

Pending; a script adds them.

## Unsure

None.
