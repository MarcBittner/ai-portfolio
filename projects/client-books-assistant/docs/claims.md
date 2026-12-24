# Claims

- "The answer shows the overdue total. Press **8 source rows** to see each invoice and the SQL." | src/clientbooks/metrics.py:overdue | browser walk
- "Each number in the model's note must appear in its context." | src/clientbooks/reason.py:unsupported_numbers | pytest test_invented_number_in_model_wording_is_rejected
- "a test recomputes each approved figure for each client from the source tables and compares." | tests/test_app.py:test_every_figure_retraces_to_its_rows | pytest
- "Nothing is stored on the server." | src/clientbooks/api.py:run_evals | read: no write path besides the in-memory books built at start
- "The verdict is **Better**" and "**Just different**" | src/clientbooks/evals.py:verdict | pytest test_verdicts
