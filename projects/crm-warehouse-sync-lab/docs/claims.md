# Claims checked

- "All companies, deals and activity are invented." | src/crm_sync/sources.py:7 | read sources.py and warehouse.py: both are generated in code
- "It reports 1022 deals across 24 matched accounts." | src/crm_sync/sync.py:127 | local run in a browser
- "The first source returns 3 pages with 15 records rejected for having no account; the second returns 5 pages with 13 rejected for an unknown stage." | src/crm_sync/sync.py:103 | local run in a browser
- "The totals are the same, and the last column counts the calls that were retried." | src/crm_sync/sync.py:58 | local run with the box ticked: 1 and 2 retries, 1022 deals
- "The first source fetches 5 records and updates 4; the second fetches 6 and updates 5. Each rejects one." | src/crm_sync/sync.py:84 | local run in a browser after step 2
- "Five ready-made queries or your own SQL" | src/crm_sync/warehouse.py:22 | five buttons on the page
- "One row per source for each run" | src/crm_sync/sync.py:111 | read the insert into sync_log
- "Each source has its own mapping." | src/crm_sync/sync.py:37 | read norm_salesforce and norm_hubspot; test_upper_case_account_name_resolves_to_same_domain passed
- "A rate limit is retried." | src/crm_sync/sync.py:58 | every third call refused: retried; every call refused: both sources reported an error and 0 deals
- "Re-running a sync does not duplicate deals." | src/crm_sync/sync.py:68 | repeated syncs kept 1022 deals
- "The SQL box only reads." | src/crm_sync/warehouse.py:43 | tried DELETE, replace after WITH, load_extension, two statements: each refused
- "At present two of the nine tests fail: each expects a count of saved records that the sample data does not give, because some records are rejected by design." | tests/test_sync.py:19 | pytest: 7 passed, 2 failed (437 saved where 450 expected; 4 updated where 5 expected)
- "The limits: after a query reaches the database, even one with a mistake, syncing fails, and pressing **Reset warehouse** restores it; some harmless queries are refused, such as one that holds the word create; and one function call can use a lot of memory." | src/crm_sync/warehouse.py:50 | local run: sync 200, query 200, sync 500, reset 200, sync 200
- "600 deals from the first source, 450 from the second and 300,000 activity rows, all generated in code." | src/crm_sync/sources.py:52 | local run fetched 600 and 450; the tests count 300,000 activity rows

## Not run

- Docker build. The app was run on a port other than 8080.

## Pictures

- pending: added later by a script.

## Unsure

- none
