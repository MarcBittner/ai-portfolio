# Claims checked for the README

- "Precision for all clients goes from 73% to 100%, but recall falls from 100% to 88%." | src/reviewgate/gate.py:8 | POST /api/gate/prompt-13 locally and pressed Quieter prompt on the live page: 73% to 100%, 100% to 88%
- "A model finding needs a rule of this client and a quote found in the document." | src/reviewgate/llm.py:58 | read parse(); tests/test_core.py passes a made-up quote and a rule of another client, both are discarded; a second reader fed "ran", which matched inside "guaranteed"
- "Each client is scored on its own." | src/reviewgate/gate.py:30 | POST /api/gate/prompt-13 and prompt-14-shared: only calder fails in both
- "The limit: the gate sees only what the 22 labelled pieces contain." | src/reviewgate/data.py:35 | GET /health returned cases 22
- "Code decides ship or block." | src/reviewgate/gate.py:52 | ran /api/gate with LLM_GATEWAY_URL unset: verdicts returned, so no model is needed
- "A provider swap goes through the same gate." | src/reviewgate/gate.py:40 | pressed Narrower fix on a cheaper provider on the live page: Calder Street Capital fails with the provider reason
- "A misspelled "guaranteed" passes." | src/reviewgate/review.py:47 | POST /api/review with "Gains are gauranteed." returned no findings
- "Clients: Harbor Ridge Funds, Calder Street Capital and Bluepeak ETFs." | src/reviewgate/data.py:13 | GET /api/meta

## Not run
- A live model review against a local gateway: none is available here. Step 5 was run on the live address only.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
