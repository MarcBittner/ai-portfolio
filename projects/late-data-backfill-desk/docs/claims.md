# What the README says, and what was run

Tests run with `pytest -q`. "By hand" means a separate plain Python script over the sample rows, without the SQL of the app.

- "404 page views came 17 days late." | tests/test_api.py:37 | test_the_guided_path; the views start on 18 September and the file comes on 5 October
- "The grid marks 17 of 145 table days, up to six days after the views themselves." | tests/test_api.py:33 | test_the_guided_path; 4 tables of 35 days and 5 weeks are 145; the last marked day is 24 September
- "The plan leaves 0 wrong rows." | tests/test_api.py:34 | test_the_guided_path, and 12 random files in test_random_files_end_like_a_full_rebuild
- "The nightly job of this example rebuilds the last 3 days and leaves 419." | tests/test_api.py:34 | test_the_guided_path; by hand 200 + 18 + 120 + 55 + 26 rows differ in the five tables
- "That step is undone, and the report keeps its old numbers." | tests/test_backfill.py:116 | crashes in steps 1, 2 and 7, tables compared before and after
- "Finished steps are left alone, so no row is counted twice." | tests/test_backfill.py:127 | the same test resumes and compares with a full rebuild
- "Deleting a day, writing it again and noting it in the ledger are one transaction." | src/backfill/desk.py:206 | test_a_crash_keeps_the_report_and_the_resume_does_not_double
- "A known row changes nothing, and a changed row replaces the old one and marks both its old and its new day." | tests/test_backfill.py:105 | that test and test_the_same_file_twice_changes_nothing
- "With one wrong row the publish step refuses." | tests/test_backfill.py:140 | one row of the copy is changed by hand, publish raises an error
- "A file is held when its middle amount for a network is more than 20 times above or below the usual day." | src/backfill/contract.py:161 | test_cents_are_held_until_somebody_says_so
- "five weeks from a fixed seed, with 40,575 page views, 330 signups and three ad networks." | tests/test_contract.py:104 | test_the_sample_warehouse_has_the_size_the_readme_names
- "a column that the contract does not name, such as an email address, is not loaded." | tests/test_contract.py:31 | the test looks for the column in all tables
- "a file may have 1 MB and 20,000 rows." | src/backfill/contract.py:13 | test_a_large_file_is_refused and test_a_file_over_the_limit_says_so
- "Six files, 4 MB together, can be published before a reset." | src/backfill/main.py:25 | test_a_body_without_a_length_is_limited_too; the page stops after six files
