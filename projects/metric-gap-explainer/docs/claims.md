# What each claim in the README rests on

- "The scorecard says 41.95% and the engagement dashboard 59.00%." | tests/test_desk.py:208 | pytest; worked out again from the raw rows in plain Python, without SQL: 41.9526 and 59.0037
- "The largest, +13.87, comes from leaving out members who bought nothing." | tests/test_desk.py:208 | pytest for the sum; 41.95 + 13.87 + 4.67 - 1.49 = 59.00 by hand
- "The desk stops you: 236 rows are counted twice." | tests/test_desk.py:53 | pytest: compared with a plain count of members with two coverage rows; counted again in plain Python
- "One health plan falls below the use its contract guarantees, and three plans need a notice." | tests/test_desk.py:67 | pytest; seen in Chromium: 48.5 to 45.2, guarantee 47
- "The sample query redefines the metric in two places." | tests/test_desk.py:208 | pytest; seen in Chromium: +4.02 and +1.96
- "**The shares add up.**" | tests/test_desk.py:60 | pytest: every pair of reports and the definition; hand-worked shares in tests/test_bridge.py
- "Names, order and layout are made equal first, so `BETWEEN` and two comparisons count as the same filter." | tests/test_bridge.py:85 | pytest
- "A definition that repeats summed rows cannot be built." | tests/test_desk.py:86 | pytest: 409 until all four checks pass
- "A test in this folder builds the generated project with dbt and compares every plan's number." | tests/test_dbt.py:45 | pytest runs `dbt build` on a DuckDB file
- "A second test shows that dbt stops the version that counts members twice." | tests/test_dbt.py:55 | pytest: dbt's own unique test fails
- "The same comparison works on two files, and ends with exit code 1 if they differ" | tests/test_desk.py:134 | pytest
- "The server keeps no answers and no pasted query." | tests/test_desk.py:217 | pytest: the numbers of recent queries stay in memory under a hash; read: no request writes to disk
- "They reach no files and no network." | tests/test_desk.py:126 | pytest: four ways to read outside the tables, all 422
- "One query may run for 4 seconds and one comparison for 12." | tests/test_desk.py:189 | pytest for the comparison limit; on the built container a slow query was stopped after 4.0 seconds
- "The metric is now 40.1%." | tests/test_desk.py:134 | pytest: definition 40.08%; worked out again in plain Python: 40.0811
- "A pasted query is also run as written, and refused if the parsed version gives other numbers." | tests/test_desk.py:156 | pytest: a sample, renamed columns and a random value, all three were called readable before
- "Neither the models nor the view have been run on Databricks, because this demo has none." | src/metricgap/dbt_project.py:1 | the generated view says the same in its first line
- "If purchases count by posting day, the project leaves out the test that a member spends no more than the month's allowance." | tests/test_desk.py:175 | pytest builds all 16 definitions that pass the checks
