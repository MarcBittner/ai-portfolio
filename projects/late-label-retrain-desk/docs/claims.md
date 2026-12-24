# Where the claims are backed

- "The four businesses, their models and all cases are invented." | src/latelabel/sample.py:1 | read: every row is drawn from a fixed seed
- "The desk says disputes run at 1.41 times what was due by today, and that Pay later is the cause." | src/latelabel/monitor.py:78 | 199 seen / 141 due = 1.41, by hand from the page
- "243 disputes came in." | src/latelabel/train.py:146 | `POST /api/replay` for the disputes sample, and read on the page
- "The tempting retrain predicted 98, the chosen one 241, and the chosen one costs least." | tests/test_sample_and_api.py:36 | `pytest -q`, "test_guided_path_disputes", and read on the page
- "In 1,200 simulated periods where nothing had changed, it asked for a model change in 23." | src/latelabel/selfcheck.py:12 | `python -m latelabel.selfcheck 300`: 300 periods for each of 4 models, 4 + 2 + 4 + 13 orders to retrain or recalibrate
