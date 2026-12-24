# Claims

Run on a local copy with `uvicorn scanops.api:app`, a stand-in model gateway and a headless browser.

- "tests six possible causes." | src/scanops/agent.py:12 | read HYPOTHESES; the page showed six scores
- "The load needs 119 workers, the database connection budget allows 80, so the source is also throttled." | src/scanops/tools.py:85 | investigated the first alert, variant 0
- "A simulated effect appears, and the audit trail records the decision." | src/scanops/api.py:123 | pressed Approve on a local copy
- "Seven generated incident types, with a choice of variants" | src/scanops/sim.py:26 | listed the alerts in the page
- "The model does not pick the cause or the fix." | src/scanops/agent.py:105 | read agent.py; model call is only in narrate.py
- "Region names in a note are partly checked." | src/scanops/narrate.py:36 | called valid() with eu-west1 (dropped), us-east-1 and a made-up source (passed)
- "A large worker change is turned down in code." | src/scanops/tools.py:128 | tests/test_agent.py rejects 120 workers
- "Infrastructure changes wait for a person." | src/scanops/agent.py:279 | ran each incident type and read the action statuses
- "anyone who can call the app can approve" | src/scanops/api.py:123 | read decide(); no sign-in code
- "Log lines that look like orders are set aside." | src/scanops/guard.py:7 | scanned matching and non-matching sentences
- "The cap is 80." | src/scanops/sim.py:211 | read safe_max_workers
- "the best cause needs a score of at least 0.60 and a clear lead over the next one" | src/scanops/agent.py:105 | read the escalate rule
- "Some replies in an unexpected shape leave the note stuck on \"Writing…\"." | src/scanops/llm.py:52 | stand-in gateway replied {} and null content; both gave HTTP 500; page code read
- "21 generated cases." | src/scanops/evaluate.py:12 | ran the evaluation
- "Visitors share the memory of the latest 40 runs" | src/scanops/api.py:19 | read create_run

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
