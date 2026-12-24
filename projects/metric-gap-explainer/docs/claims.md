# What each claim in the README rests on

- "The scorecard says 41.95% and the engagement dashboard 59.00%." | tests/test_desk.py:42 | pytest: the scorecard file is run as written, past the parser; seen on the built container
- "The largest, +13.87, comes from leaving out members who bought nothing." | tests/test_desk.py:59 | pytest for the sum; 41.95 + 13.87 + 4.67 - 1.49 = 59.00 by hand
- "The desk stops you: 236 rows are counted twice." | tests/test_desk.py:52 | pytest: compared with a plain count of members with two coverage rows
- "One health plan falls below the use its contract guarantees, and three plans need a notice." | tests/test_desk.py:66 | pytest; seen in Chromium: 48.5 to 45.2, guarantee 47
- "The sample query redefines the metric in two places." | tests/test_desk.py:105 | pytest; seen in Chromium: +4.02 and +1.96
- "**The shares add up.**" | tests/test_desk.py:59 | pytest: every pair of reports and the definition; hand-worked shares in tests/test_bridge.py
- "Names, order and layout are made equal first, so `BETWEEN` and two comparisons count as the same filter." | tests/test_bridge.py:85 | pytest
- "A definition that repeats summed rows cannot be built." | tests/test_desk.py:85 | pytest: 409 until all four checks pass
- "A test in this folder builds the generated project with dbt and compares every plan's number." | tests/test_dbt.py:45 | pytest runs `dbt build` on a DuckDB file
- "A second test shows that dbt stops the version that counts members twice." | tests/test_dbt.py:55 | pytest: dbt's own unique test fails
- "The same comparison works on two files, and ends with exit code 1 if they differ" | tests/test_desk.py:133 | pytest
- "The server keeps no answers and no pasted query." | src/metricgap/main.py:64 | read: no request writes to disk. Numbers from recent queries stay in memory, keyed by their SQL, until 2,000 others replace them or the service stops
- "They reach no files and no network." | tests/test_desk.py:125 | pytest: four ways to read outside the tables, all 422
- "One query may run for 4 seconds and one comparison for 12." | tests/test_desk.py:144 | pytest for the comparison limit
- "It has not been run, because this demo has no Databricks." | src/metricgap/dbt_project.py:1 | the generated file says the same in its first line
- "The metric is now 40.1%." | tests/test_desk.py:133 | pytest: definition 40.08%
