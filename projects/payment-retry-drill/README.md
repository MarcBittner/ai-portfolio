# payment-retry-drill

Replay the ways a card sale goes wrong before a change to the sale path merges: two taps, a lost reply, an outage, a reused key, the log. Tick the safeguards the change has and get a verdict with the review comments to leave.

- Each safeguard is real code in `src/drill/sale.py`; switching one off changes what runs against SQLite and a stand-in processor.
- All data is made up. No money moves and nothing is stored.
- FastAPI and one static page.

```
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn drill.api:app
```
