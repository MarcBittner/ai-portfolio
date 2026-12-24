# Claims

Run on a local copy with `uvicorn slowtrace.api:app`, a stand-in model gateway and a headless browser.

- "Read the cause and the query plan, which scans the whole trades table." | src/slowtrace/db.py:22 | the page showed plan SCAN trades
- "Five injected faults" | src/slowtrace/api_under_test.py:42 | counted the buttons
- "Four fixes run against the incident" | src/slowtrace/attribute.py:16 | pressed each fix on each incident
- "Code names the cause, not the model." | src/slowtrace/attribute.py:46 | stand-in tests in tests/test_app.py; read investigate.py
- "The model is offered four causes." | src/slowtrace/investigate.py:24 | tests send a wrong and a malformed cause
- "A reply in an unexpected shape can fail the request." | src/slowtrace/llm.py:52 | stand-in replied `[]` and null content; both gave HTTP 500
- "A fix is tried before it is approved." | src/slowtrace/api.py:80 | read apply(); it runs the trial again
- "It passes if the modelled time comes down to 250 ms or less and any compared rows match." | src/slowtrace/trial.py:68 | pressed each fix
- "Apply needs a passing trial and a name." | src/slowtrace/api.py:81 | applied without a name, then with one
- "Nothing is changed on any server." | src/slowtrace/api.py:85 | read apply(); it only returns text
- "A short spike does not page." | src/slowtrace/slo.py:23 | pressed A three-minute blip; no page
- "Both burn rates must be over 14.4." | src/slowtrace/slo.py:18 | read evaluate()
- "**Data:** 96 instruments and 96,000 trades." | src/slowtrace/db.py:9 | read SYMBOLS and PER_SYMBOL
- "99% of requests within 250 ms." | src/slowtrace/slo.py:6 | read constants
- "five faults, ten runs each" | src/slowtrace/evaluate.py:10 | ran the eval

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
