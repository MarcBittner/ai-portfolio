# Claims

## Sentences

- "All 6 customers are behind, up to 25.6 minutes." | src/detlag/sim.py:108 | live page headline at minute 40: 6 of 6, 25.6 minutes
- "The rules hold the verdict." | src/detlag/triage.py:54 | run with LLM_GATEWAY_URL unset gave the rules verdict and gate results
- "A model reading must cite an evidence number." | src/detlag/triage.py:77 | reply citing E9 was set aside; "CAUSE=model_slow EVIDENCE=E1" passed on the flood
- "A fix must pass a replay." | src/detlag/triage.py:101 | apply of scale on the flood gave 409; purge blocked for dropped events
- "Silence counts against the objective." | src/detlag/slo.py:12 | silent scenario: max lag 0.0, Bluefin Credit paged at minute 44
- "Approval asks for a name." | src/detlag/api.py:25 | '' and 'a' gave 422, two spaces gave 200

## Not run

- A real model gateway locally: none here. The live page showed a small-model reading.

## Pictures

pending

## Unsure

none
