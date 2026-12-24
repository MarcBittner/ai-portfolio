# Claims: creator-earnings-pipeline

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (16 passed on both).

- "One brand sent 18 prices in cents." | src/earnings/data.py:62 | app at day 3: "18 orders are more than 10 times the brand's usual price"
- "A wrong price blocks publishing." | src/earnings/pipeline.py:100 | app at day 3: verdict no; after hold or corrected file: verdict yes
- "A smaller mistake gets past this check: prices sent at five times the real amount still gave a yes, with only a warning from the brand comparison." | src/earnings/sql.py:56 | patched `data.batch` to multiply day 1 prices by 5, ran `pipeline.run(1)`: publish True, price pass, reconcile warn
- "A resent order is paid once." | src/earnings/sql.py:19 | app at day 2: 30 resent rows, check passes; `test_redelivered_rows_are_not_paid_twice`
- "The same sale under a new ID counts as a second order and sets off only the brand warning." | src/earnings/sql.py:28 | patched `data.batch` to add a copy of one order under a new ID: publish True, reconcile warn, other checks pass
- "Only the days a delivery touches are rebuilt." | src/earnings/sql.py:45 | `pipeline.run` days 1 to 5 with the corrected file: 1 of 1, 2 of 2, 1 of 3, 2 of 4, 4 of 5 days
- "With returns and clicks left out of that list on purpose, the check failed and blocked publishing." | src/earnings/pipeline.py:94 | replaced `CHANGED_DAYS` with only its first SELECT, ran day 5: rebuild fail, publish False
- "The saving shrinks when a delivery touches many days: day 5 rebuilds 4 of 5." | src/earnings/pipeline.py:120 | app at day 5: "Rebuilt 4 of 5 stored days", 335 orders read against 417
- "The SQL on the page is the SQL that runs." | src/earnings/api.py:31 | read api.py and pipeline.py: both use the constants of sql.py; page lists five queries

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "Day 1 is safe to publish, with four checks passed and the earnings of each creator below": opened the file, it shows "Day 1 of 5", "Yes. Safe to publish.", four times PASS and the top of the creator table. The old caption named day 3, which is not in the picture.
- `docs/after.webp`, "The checks and the day that changed after late orders arrived": opened the file, it shows day 4, four checks and the new commission for 2026-03-03.

## Unsure

None.
