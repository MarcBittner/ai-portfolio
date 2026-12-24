# What backs the claims in the README

- "Reads your CSV files and names the line it cannot read" | src/refill/load.py:76 | `pytest -q tests/test_pdc.py -k "bad_lines or header or line_numbers or odd_digits"`, also with blank lines above the bad one
- "Read the first line: 15 last chances end in the next 30 days." | tests/test_api.py:70 | `pytest -q tests/test_api.py -k readme`
- "Under Your team, calling in this order reaches 12 of them in time." | tests/test_api.py:70 | `pytest -q tests/test_api.py -k readme`
- "The usual list, lowest result first, reaches 7." | tests/test_api.py:70 | `pytest -q tests/test_api.py -k readme`
- "The usual list now reaches 3." | tests/test_api.py:72 | `pytest -q tests/test_api.py -k readme`
- "This order still reaches 12." | tests/test_api.py:72 | `pytest -q tests/test_api.py -k readme`
- "15 of 190 numbers do not match." | tests/test_api.py:73 | `pytest -q tests/test_api.py -k readme`
