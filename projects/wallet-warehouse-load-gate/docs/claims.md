# Claims in the README and what backs them

- "The server holds the report, not just the page." | src/walletgate/app.py:70 | tests/test_app.py; asked for the CSV after each fix in all 24 orders of the fixes: 409 until the last one
- "A second load does not count money twice." | src/walletgate/warehouse.py:115 | tests/test_app.py; ran the load again after each fix in all 24 orders: each re-run added 0 rows, and each order ended with no gap
- "Unknown players are held, not deleted." | src/walletgate/sql/fix_players.sql:2 | tests/test_app.py: 4 rows held and no gap in rows or money
- "The SQL is on the screen." | src/walletgate/warehouse.py:146 | the page and the run both read the file through the same function
- "The log says it added 0 rows, with 1,996 in the warehouse." | src/walletgate/warehouse.py:116 | clicked through; tests/test_app.py has 2000 - 4 in the report

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the first tab after "Run the load", with "Partner report held", the gaps and the failed checks.
- `docs/after.webp`: the Partner report tab after step 3, released, with the line about the 4 held transactions.
