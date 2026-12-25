# Claims

- "One failing attack blocks the release." | src/attackbench/bench.py:88 | live app blocked with 5 failing, allowed with all on
- "The banner says allowed when each of the five is within its limit." | src/attackbench/bench.py:88 | live app
- "A feed that breaks from history can be held out." | src/attackbench/pipeline.py:41 | read of screen; pytest passed
- "With its control on, a feed is quarantined when admissions among patients with several conditions differ from history by more than half." | src/attackbench/pipeline.py:11 | RATE_TOLERANCE 0.5 read
- "Visit notes can be screened before use." | src/attackbench/notes.py:58 | live app with all on: 0% identifiers
- "With its control on, known patterns are replaced, matching injected instructions are blocked and a note is held when it uses one of a few words such as daughter or neighbor." | src/attackbench/notes.py:58 | live app: 1 of 4 sent
- "The scoring endpoint gives a band, not a score." | src/attackbench/app.py:64 | read; test_daily_limit passed
- "A key is limited to 100 calls, and the key flagged in the sample traffic can be revoked." | src/attackbench/attacks.py:12 | test_daily_limit and revoke test passed
- "Each attack is measured with its defence and the release is allowed." | src/attackbench/bench.py:70 | live app

## Not run
- Try it step 4: the live key was already revoked by an earlier visit, so Revoke key was not offered; after Reset keys the flow is covered by tests

## Pictures
pending

## Unsure
none
