# Claims checked against the code

- "When both give a query and the two differ, the rule reading is shown." | src/feedlab/ask.py:190 | tests/test_ask.py with stub replies
- "A question with an order word such as buy or sell is one." | src/feedlab/ask.py:80 | local page: "Buy 500 shares" refused
- "It is replaced by a template if it never names the symbol, or holds a stray number such as 9999." | src/feedlab/explain.py:35 | tests and stub replies
- "Some forms slip through, such as "v30", ".75" or numbers written as words." | src/feedlab/explain.py:20 | stub replies shown as model text
- "The server drops the oldest ticks from that client's queue and reports the sequence range." | src/feedlab/hub.py:44 | local page: range 325 to 408, 84 ticks replayed
- "The limit: the server keeps the last 5,000 ticks, and one replay sends at most 2,000." | src/feedlab/hub.py:12 | code read; src/feedlab/api.py slices to 2000
- "With one symbol selected, the page does not count missing ticks." | src/feedlab/static/index.html:1 | code read of the missing count

- "Turns a question into a query over a fixed session numbered 1 to 6,000" | src/feedlab/ticks.py:50 | code read; /api/info reports 6001 records with one duplicate

## Not run
- `pip install -e ".[dev]"` was not run as written; packages were installed with uv into a venv, then `pytest -q` (31 passed) and `uvicorn` were run.
- No model endpoint was configured.
- There is no live address; Try it was walked on a local server.

## Pictures
pending

## Unsure
none
