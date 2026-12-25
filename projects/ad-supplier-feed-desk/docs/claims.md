# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "A held file adds no rows to the warehouse." | src/feeddesk/warehouse.py:138 | Browser after a reset: the three held files show 0 under In warehouse. test_morning_states passes.
- "Limit: rows from an earlier good version of the same day's file stay where they are." | src/feeddesk/warehouse.py:148 | Loaded Paid search, then processed a broken file for it: held, with 18 rows still in the warehouse.
- "A rerun does not count twice." | src/feeddesk/sql/merge.sql:8 | Browser: "merged 18 rows; warehouse rows for today 18 then 18". test_rerun_does_not_double_count passes.
- "Limit: if a corrected file has fewer rows than the first one, the extra old rows are not removed." | src/feeddesk/sql/merge.sql:9 | Loaded 18 rows, then a 16-row version with matching totals: loaded, 18 rows in the warehouse.
- "A fix is chosen by a person, then checked again." | src/feeddesk/warehouse.py:164 | Browser: applied the three fixes, each file then showed its checks as passed.
- "Limit: a missing column with an unknown name is held without a proposed fix." | src/feeddesk/warehouse.py:114 | Renamed the clicks column to taps: held, no fix proposed.
- "A file is compared with the supplier's own totals and with its history." | src/feeddesk/warehouse.py:131 | Browser: Paid social fails both checks, 236,535.00 against 2,365.35 and 89.6 times the usual day.
- "A file with doubled spend and matching totals was loaded." | src/feeddesk/sql/check_spend_vs_history.sql:16 | Doubled each spend value in Paid search and the total with it: status loaded.
- "Paid social is open: its spend is 89.6 times a usual day." | src/feeddesk/sql/check_spend_vs_history.sql:14 | Browser: 236,535.00 against a usual 2,639.91.
- "Press Rerun the load: the warehouse had 18 rows for the day and still has 18." | src/feeddesk/warehouse.py:151 | Browser: "merged 18 rows; warehouse rows for today 18 then 18".
- "a file with a header and no rows, or with a row that is cut off, makes the load fail with an error instead of being held." | src/feeddesk/warehouse.py:72 | Processed a header-only file: IndexError. Processed a file with a row cut off after the client: AttributeError (warehouse.py:123).
- "A client name that does not exist and a file dated the day before are not noticed." | src/feeddesk/warehouse.py:31 | Processed a file with an unknown client: loaded, 18 rows. Processed a file dated the day before: loaded, no rows for today.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: Deliveries after Reset the morning.
- `docs/after.webp`: pending. Screen to take: Paid social with the two failed checks and their rows in view.

## Unsure

- None.
