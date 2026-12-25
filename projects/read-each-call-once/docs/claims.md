# Sentences and numbers in the README, and what was run for them

- "Three teams can move. **Follow-up texts** cannot, because it would text a caller who asked for no more contact." | tests/test_engine.py:105 | `pytest -q` and the page in a browser
- "The model bill falls from $441 to $208 a day." | tests/test_app.py:44 | `POST /api/release` and the page
- "It fixes Follow-up texts, but it is held: three calls that were right would turn wrong for two other teams." | tests/test_engine.py:105 | `pytest -q` and the page
- "Four teams share one read, for $141 a day." | tests/test_app.py:44 | `POST /api/release` and the page
- "It answers for all 24 calls with no new read." | tests/test_engine.py:146 | `pytest -q` and the page
- "On 6 of the 12 calls where teams disagree, their meanings really differ." | tests/test_engine.py:160 | `pytest -q`
- "With version 1, Follow-up texts is right on 21 of 24 calls, as many as with its own prompt." | tests/test_engine.py:105 | `pytest -q`
- "The server refuses it too, not only the page." | tests/test_app.py:44 | `POST /api/release` answers 409
- "Code looks for the model's quote in the line it names, spoken by the right person." | tests/test_engine.py:89 | `pytest -q` with a stand-in for the model
- "A model's no to "no more contact" is checked against a list of phrases." | tests/test_engine.py:96 | `pytest -q`
- "If it fails on a call, the phrases take over for that call." | tests/test_app.py:82 | `pytest -q` with 13 broken replies
- "card numbers written in digits are removed before anything reads the call." | tests/test_app.py:65, tests/test_engine.py:43 | `pytest -q`, looks at what was sent to the stand-in
