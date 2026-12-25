# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "A page is loaded as one unit." | src/hl7etl/store.py:50 | Browser: button 3 gives Rolled back 1 and 36 events. Its rows equal those of a run without a crash (compared all 36).
- "After the simulated crash it is read again." | src/hl7etl/store.py:60 | Read: the error is raised after two inserts. The database is `:memory:`.
- "Limit: a real database error ends the run." | src/hl7etl/pipeline.py:59 | Only the simulated crash is caught. An OperationalError on the third insert: page rolled back, run stopped.
- "A repeated message is counted once." | src/hl7etl/store.py:10 | Browser: 3 duplicates skipped, 36 events.
- "A correction sent under the same ID is dropped, and so is a message from another hospital that happens to use the same ID." | src/hl7etl/store.py:54 | Loaded two hospitals with the same ID and different patients: one row, the first.
- "A busy or absent hospital is tried again." | src/hl7etl/resilience.py:41 | Browser: one rate-limit retry and two unavailable retries in the log. test_retries_back_off_then_give_up passes.
- "Limit: if the fifth attempt fails, the run stops with an error." | src/hl7etl/resilience.py:53 | Made one page fail nine times: the run raised Unavailable, and the 10 events loaded before that were still there.
- "A broken message is kept with its reason." | src/hl7etl/pipeline.py:55 | Browser: six rows, one unsupported type and one bad timestamp per hospital.
- "A date in month 13 is accepted, and of a lab message with several results the first one is loaded and the others are left out without a warning." | src/hl7etl/hl7.py:33 | Parsed a lab message dated 20261399 with two OBX lines: accepted as 2026-13-99 with the first value only.
- "A message added later to a page that was already read is missed." | src/hl7etl/pipeline.py:34 | Loaded 7 messages, then 12 from the same feed: 9 rows, the three added to the second page were not read.
- "The counters show 36 events in the table, 6 quarantined, 3 duplicates skipped and 3 retries." | src/hl7etl/static/index.html:29 | Browser.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: after button 1, with counters, log and loaded events.
- `docs/after.webp`: pending. Screen to take: after button 3, with Rolled back at 1 and the log line about the crash.

## Unsure

- None.
