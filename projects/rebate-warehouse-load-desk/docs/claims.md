# Claims checked for the README

- "Press Start over. Batch 1 is loaded and Northwind Fixtures is owed 600.00." | web/index.html:180 | run on the live address
- "The contract rate has changed and Northwind Fixtures is now owed 1,350.00." | src/rebatedw/sources.py:50 | run on the live address
- "The February invoices keep 3.0%, the April invoice gets 5.0%, and the invoice sent twice shows one copy as ignored." | src/rebatedw/pipeline.py:150 | trace read on the live address
- "Two checks read FAIL, the load is blocked and the report returns to batch 1." | src/rebatedw/pipeline.py:111 | run on the live address at batch 2
- "At batch 3 Granite Pump Works has 1 held line and is owed 0.00." | src/rebatedw/sources.py:60 | run on the live address
- "At batch 4 its contract arrives and it is owed 775.00." | src/rebatedw/sources.py:64 | run on the live address
- "Row counts for each table, and the rows of the one you pick, up to 200" | src/rebatedw/pipeline.py:130 | read table()
- "The newest change wins." | src/rebatedw/sql/02_ods.sql:5 | pytest test_older_change_delivered_after_a_newer_one_is_ignored
- "The data vault is only inserted into." | src/rebatedw/sql/03_vault.sql:1 | read both vault files: INSERT statements only; pytest test_vault_is_insert_only
- "In the sample data, an invoice that arrives late gets the rate in force on its sale date." | src/rebatedw/sql/04_star.sql:34 | pytest test_rate_is_the_one_in_force_on_the_sale_date
- "A failed check holds the report back." | src/rebatedw/pipeline.py:111 | pytest test_append_load_is_blocked_and_keeps_the_last_good_report
- "The limit: it compares sales amounts, so a wrong rebate rate would pass it." | src/rebatedw/pipeline.py:77 | read checks(): the sum is of amount, not rebate
- "Star schema: a type 2 contract dimension, and a sales fact with one row per invoice line that is not cancelled, when merging by key." | src/rebatedw/sql/04_star.sql:21 | the fact-row check passes on batches 1 to 4; read the WHERE on is_deleted
- "Data: four batches of events from the quoting, contracts and billing apps." | src/rebatedw/sources.py:27 | read events() and BATCHES

## Not run

- The Try it steps were run with a headless browser on the live address.
- pytest was run on a copy of the folder with Python 3.13: 10 passed, the PySpark test skipped.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
