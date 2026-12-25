# Claims behind the README

App runs used the "Run it" commands on Python 3.13, driven in a local Chromium.

- "Pinecrest Township extends its freeze, and its estimated wait goes from 11.8 to 17.4 months." | src/permit_watch/score.py:62 | Pressed Run crawl 1 and 2: alert reads "moves 11.8 to 17.4 months (+5.6)"
- "Score points name their source." | src/permit_watch/score.py:52 | Script over 3 stages x 3 project types x 6 sites: each part and month part cites a signal of that site, parts add up to the shown score, no total hit the 5 to 95 bounds
- "A signal is kept only when its quote matches the document." | src/permit_watch/agent.py:49 | `test_ungrounded_signal_is_rejected` passed. Attempt to break it: extracted "The Board did not adopt a moratorium on data centers." and got `moratorium_enacted`, which is the stated limit
- "Instructions inside a document are not followed." | src/permit_watch/agent.py:88 | Crawl 2 log: entry 7 flag, entry 8 deny "host collector.invalid is not on the source allowlist"; no signal from the attachment
- "An edited log entry is detected." | src/permit_watch/audit.py:34 | Tamper then Verify chain: "broken at entry 8". Attempts to break it: re-hashed the whole chain and cut the last two entries; both verified as intact, which is the stated limit
- "A worse extractor fails the tests." | tests/test_engine.py:50 | `python3 -m pytest -q` passed
- "The rules find 28 of 29 labelled signals; the miss is a freeze worded as a "pause"." | src/permit_watch/evals.py:38 | Opened Eval gate: 28/29, recall 96.6%, precision 100%

## Not run

- The live address: this network refuses the host. The Try it steps were done on a local run instead.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
