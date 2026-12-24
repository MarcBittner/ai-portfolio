# What backs the claims in the README

- "Reads your CSV files and names the line it cannot read" | src/refill/load.py:70 | `pytest -q tests/test_pdc.py -k "bad_lines or header"`
- "15 of 190 numbers do not match" | src/refill/desk.py:124 | POST /api/outreach with the sample files: `client.rows` has 15 entries, `client.compared` is 190
