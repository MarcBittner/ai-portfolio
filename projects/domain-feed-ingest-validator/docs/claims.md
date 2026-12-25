# Claims

The app was run locally (`uvicorn feedcheck.api:app`) and walked with Chromium; extra cases were run with the FastAPI test client.

- "The verdict is ACCEPT, with 0 of 240 rows bad and 239 new domains." | src/feedcheck/validate.py:83 | Chromium: Validate on the first feed showed ACCEPT, 0 of 240, 239 new, 1 already held
- "The message says 60 rows were committed and 40 were written but not committed." | tests/test_flow.py:98 | Chromium: Publish, then Consume with crash: "60 committed, 40 written but not committed"
- "The other 180 rows are read, including those 40 again." | src/feedcheck/stream.py:49 | Chromium: Consume all showed "Consumed 180 rows", 40 duplicate writes ignored, lag 0
- "The verdict is QUARANTINE: 6 of 231 rows are bad, over the 2% limit." | tests/test_flow.py:75 | Chromium: Validate on the second feed showed 6 of 231 bad (2.6%), Publish disabled
- "A bad feed is held back as a whole." | src/feedcheck/api.py:106 | publish on both quarantined feeds through the API answered 409; publish before validate answered 409
- "When more than 2% of rows are bad, the feed is quarantined and the server refuses to publish it, even through the API." | src/feedcheck/validate.py:84 | 2 bad of 100 rows was accepted with 98 clean rows; 3 of 100 was quarantined
- "A crash before a commit does not double a row in the index." | src/feedcheck/index.py:19 | crash points 0, 1, 37, 100, 150 and 239, each crashed three times then consumed: 540 documents and lag 0 every time
- "One domain stays in one partition." | src/feedcheck/stream.py:19 | after publishing and consuming, no domain sat in more than one partition
- "Added value is counted by domain name." | src/feedcheck/validate.py:83 | a new address for a held domain gave 0 new domains; validating a consumed feed again gave 0 new
- "A new one pushes out whoever last validated, published or consumed longest ago, who then starts over." | src/feedcheck/api.py:63 | 101 clients validated: 100 states kept, the first got 409 on publish, the second 200

## Not run

- Nothing was opened on the live address: this session's network refuses that host. The Try it steps were run on a local copy.
- The run commands ran with Python 3.13, not 3.11. Docker image not built.

## Pictures

Pending: a script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing kept.
