# Claims

- "Code sets the severity." | src/burnrate/incident.py:280 | pytest test_llm_summary_severity_is_overwritten_by_classifier.
- "It comes from the burn action, the budget and latency, and replaces whatever a model answers." | src/burnrate/incident.py:82 | Read classify(); same test.
- "A page needs both windows hot." | src/burnrate/slo.py:54 | pytest tests/test_slo.py.
- "Both rates, rounded to two decimals, must reach 14.4× to page, or 3× for a ticket." | src/burnrate/slo.py:54 | pytest tests/test_slo.py.
- "Code can write the summary." | src/burnrate/llm.py:266 | Local run with no keys: provider offline.
- "The limit: a slow or odd provider reply can fail the request instead." | src/burnrate/incident.py:230 | _parse with suggested_steps 5 raised TypeError.
- "The short window reads 17×, the long window 8.33×, and the action is ticket." | src/burnrate/service.py:76 | Live and local page showed these after a reset.
- "Press **Inject fast burn (8% + 450ms)** six more times." | src/burnrate/service.py:76 | Local: action turned to page on the seventh injection in all.
- "The long window passes 14.4× and the action turns to page." | src/burnrate/slo.py:54 | Local: long window 14.58 on the seventh injection.
- "The error budget is the 0.5% of requests allowed to fail." | src/burnrate/slo.py:28 | Read the constants.

## Not run

- Redis: none here, so only the inline task path ran.
- Try it step 4 on the live page: run against a local copy.
- The Kubernetes alert rules and deployment files.

## Pictures

- Pending.

## Unsure

- Nothing.
