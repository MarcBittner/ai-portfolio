# Claims

- "Press **Run sync**: 34 rows are inserted and 2 are quarantined." | src/adjudication_api/service.py:80 | local start, Show legacy rows, Run sync in a browser: inserted 34, quarantined 2; Run sync again: inserted 0, unchanged 34, quarantined 2
- "Press **Apply legacy writes**, then **Reconcile** under step 3." | src/adjudication_api/legacy.py:35 | browser: changed L0002, L0004, L0008, L0010; not yet migrated L0037, L0038; orphaned L0036; Sync: inserted 2, updated 4
- "Press **Adjudicate all**: 24 approved, 9 denied, 3 referred." | src/adjudication_api/service.py:147 | browser after steps 1 to 3: approved 24, denied 9, referred 3
- "Six calls are each marked valid." | src/adjudication_api/views.py:160 | browser, Run contract check: six lines marked valid, all valid
- "A row that has not changed is left alone." | src/adjudication_api/service.py:84 | second Run sync: unchanged 34, updated 0; the two unreadable rows were tried again
- "Rows with an unreadable name or date are set aside with a reason." | src/adjudication_api/service.py:92 | changed L0003 birth date to junk: quarantined 3, listed in changed since sync; status code Z on L0002 became pending
- "The sync deletes no migrated application." | src/adjudication_api/service.py:97 | deleted legacy row L0005 then synced: the application was still there
- "Deciding the same row twice adds no second decision." | src/adjudication_api/service.py:153 | adjudicate all twice: 34 decisions both times; after editing one country and syncing: 35
- "The contract check reads real responses." | src/adjudication_api/views.py:170 | browser, Run contract check; validator read in contracts.py: type, required, enum, nullable

## Not run

- `pip install` of the `postgres` extra and a run against PostgreSQL: no database server was started.

## Pictures

Pending.

## Unsure

None.
