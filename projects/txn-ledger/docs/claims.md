# Claims

- "A guard reads the SQL first." | src/txn_ledger/nl2sql.py:110 | live /ask "delete all contributions": model wrote DELETE, guard answered safe false
- "It rejects comments, a second statement, text that does not start with SELECT, and write words such as DELETE." | src/txn_ledger/nl2sql.py:104 | guard_sql run with a second statement and a comment marker: both rejected
- "Limit: it matches text, so a quoted table name is not checked and the schema table can be read." | src/txn_ledger/nl2sql.py:127 | run_select on a quoted sqlite_master returned the schema names
- "The database blocks writes too." | src/txn_ledger/nl2sql.py:166 | read in code; tests/test_security.py
- "You can see what ran." | src/txn_ledger/nl2sql.py:358 | live demo answer shows SQL and provider
- "SQL from your own machine is checked the same way." | src/txn_ledger/nl2sql.py:340 | read in code; tests
- "60,000 seeded gifts to 12 committees over the cycles 2020, 2022, 2024 and 2026." | src/txn_ledger/generate.py:11 | /health: 60000 rows, 12 committees, 4 cycles
- "runs from 1 to 20,000 rollup queries in turn and reports percentiles." | src/txn_ledger/models.py:11 | live demo surge of 1000
- "At most 50 rows of an answer are returned." | src/txn_ledger/nl2sql.py:324 | read in code
- "A table lists five committees by the sum of their gifts over $200." | src/txn_ledger/nl2sql.py:208 | live demo, Top 5 committees

## Not run

Step 4 was read on the live demo. The local Ollama path was not run.

## Pictures

Pending.

## Unsure

Nothing kept.
