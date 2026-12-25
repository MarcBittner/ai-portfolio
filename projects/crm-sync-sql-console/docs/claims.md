# Claims checked

- "All contacts and usage events are invented." | src/syncdesk/sources.py:1 | read sources.py and data.py: both generate records from counters
- "Open the page on a new database and press the first **Full sync** button." | web/App.tsx:54 | local run: clicked the first button
- "The report shows 12 pages, 2,411 records fetched, 2,397 saved, 11 duplicates dropped, 3 rejected for having no email and 1 retry after a rate limit." | src/syncdesk/sync.py:104 | local run: report showed pages 12, fetched 2411, upserted 2397, duplicates 11, rejected 3, retries 1
- "Stored contacts rises to 4,797." | src/syncdesk/api.py:80 | local run: second full sync showed 4,797
- "It fetches 0 records, because the invented data does not change." | src/syncdesk/sync.py:88 | local run: incremental showed fetched 0
- "The answer is 1199." | src/syncdesk/api.py:25 | local run after both full syncs returned 1199
- "Pick one of four sample queries or write your own over the usage events and synced contacts" | src/syncdesk/api.py:20 | each of the four returned rows
- "Duplicates are dropped within a run." | src/syncdesk/sync.py:96 | full sync dropped 11 repeated ids
- "A rate limit is retried." | src/syncdesk/sync.py:50 | log showed page 4 retried; a local source that kept refusing left 0 contacts saved
- "The limit: if the source still refuses, the request fails and nothing from that run is saved." | src/syncdesk/sync.py:60 | local run with a source that refused from its third call: 0 rows in contacts afterwards
- "The SQL box only reads." | src/syncdesk/guard.py:15 | tried DELETE, WITH then DELETE, load_extension, PRAGMA, two statements: each refused
- "It takes one statement that starts with SELECT or WITH, and the database refuses actions other than reading and calling functions." | src/syncdesk/guard.py:26 | same probes
- "Long queries have a time check." | src/syncdesk/guard.py:36 | a self join of events returned "query stopped after 4 s"
- "Every 20,000 database steps the app looks at the clock and stops a query that has run past 4 seconds, and the page shows at most 200 rows." | src/syncdesk/guard.py:36 | self join stopped; select of all events returned truncated at 200
- "The limit: a query made of a few slow steps can run far longer, and one function call can build a very large value in memory." | src/syncdesk/guard.py:36 | a reader ran a 300 step query that took 12.3 s; select length(randomblob(500000000)) returned 500000000
- "300,000 usage events are generated when the app creates its database file." | src/syncdesk/api.py:36 | page heading showed 300,000

## Not run

- The Try it steps on the live address: this session's network refuses it. The address is the one in the repository catalog.
- Docker build.
- The command `uvicorn` with port 8080; the app was run on other ports.

## Pictures

- pending: added later by a script.

## Unsure

- none
