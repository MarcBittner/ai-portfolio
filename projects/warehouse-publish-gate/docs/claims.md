# Claims

- "The published tables change when the tests pass." | src/pubgate/platform.py:89 | Python: added bad orders, synced, built: publish blocked and version unchanged
- "Models build to the side, and one transaction copies them over." | src/pubgate/platform.py:92 | read of build(); tests/test_platform.py passes
- "The gate covers the published tables, not the raw ones, which the finance role can read straight after a sync." | src/pubgate/platform.py:118 | read of query(): raw. datasets are not taken from published
- "A renamed column holds its own table." | src/pubgate/connector.py:51 | live walk step 4: orders held, posts loaded
- "It does not check value types, and it notices nothing until a row changes." | src/pubgate/connector.py:51 | Python: rename then sync gave "nothing new in the change log", status current
- "A batch delivered twice is skipped by log position." | src/pubgate/connector.py:62 | live walk: replay read 30 changes, 0 rows changed
- "The limit: replaying right after quarantine can put quarantined orders back." | src/pubgate/connector.py:62 | Python: bad rows, sync, quarantine, replay: raw.orders went from 60 to 62
- "It compares campaign numbers on clean data and the count of failed column tests on bad data." | tests/test_dbt_parity.py:45 | pytest, 10 passed with dbt-duckdb installed
- "Banner reads Version 2: all 15 tests passed on the last build." | src/pubgate/web/index.html:96 | live walk steps 2 and 3
- "2. Press **Sync changes**, then **Build and publish**. The banner reads "Version 2: all 15 tests passed on the last build."" | src/pubgate/web/index.html:96 | live walk step 2
- "The banner reads "Publish blocked: 3 of 15 tests failed" and two bad rows are listed." | src/pubgate/web/index.html:95 | live walk step 3
- "An hour of activity moves it 60 minutes." | src/pubgate/source.py:81 | read of hour_of_activity
- "one press moves up to 5 rows per failing order test." | src/pubgate/models.py:75 | Python: 6 presses of Add bad orders, one quarantine moved 10 rows, build still blocked

- "The app runs the dbt models and column tests with a small runner of its own." | src/pubgate/models.py:16 | read of Project; pytest comparison with dbt passed

## Not run

- None of the Try it steps; all five were done on the live demo.

## Pictures

- Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
