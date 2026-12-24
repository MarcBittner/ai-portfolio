# Claims: loan-quote-load-desk

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (8 passed on both).

- "The banner turns green, 27 applications are added, and 2 bad rows appear under **Rows set aside**." | src/loadq/pipeline.py:85 | app: run 4 "added 27 applications, skipped 4 already loaded, set aside 2 bad rows"
- "A renamed column stops the load." | src/loadq/pipeline.py:52 | app: run 2 stopped, report unchanged; `test_renamed_column_stops_the_load`
- "Only the lender file is checked this way, and the button knows only this one rename." | src/loadq/pipeline.py:51 | read `_load`: only the offer columns are passed in, and one name is mapped
- "A failed load leaves the tables as they were." | src/loadq/pipeline.py:79 | app: run 3 failed, report unchanged; `test_crash_rolls_back_every_table_then_retry_matches_a_clean_run`
- "Eight tables were the same before and after a failure that came once borrower history was written." | src/loadq/pipeline.py:71 | read all rows of fact_application, fact_quote, dim_borrower, quarantine, loaded, seen_event, seen_offer and stg_events before and after `run(crash=True)`: equal
- "Loading the same files twice adds no rows." | src/loadq/sql/fact_application.sql:3 | app: run 5 added 0 applications; the same eight tables are equal before and after
- "An offer sent again under a new ID is counted as another offer." | src/loadq/sql/fact_application.sql:15 | added a copy of one offer under a new ID and loaded again: offers rose from 99 to 100
- "A bad row is set aside, and the rest loads." | src/loadq/sql/quality.sql:12 | app: EV-0040-X and OF-0041-X listed with their rules, 27 applications added
- "Other mistakes get through: insurance premiums 100 times too high still gave a trusted report." | src/loadq/pipeline.py:102 | multiplied the premiums of the 2 March quotes by 100 and loaded: trusted is true
- "The report can show borrowers as they were." | src/loadq/sql/fact_application.sql:24 | app: A 740+ has 23 applications as applied and 26 as it is now; `test_history_keeps_the_band_at_application_time`
- "Runs the load and lists the last 8 runs with their results" | src/loadq/pipeline.py:138 | app: 11 runs made, runs 11 to 4 listed

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "The load desk after the 2 March files, with the report trusted": opened the file, it shows "Trusted" and 27 applications added.
- `docs/after.webp`, "Rows set aside, borrower history and the SQL that ran": opened the file, it shows all three.

## Unsure

None.
