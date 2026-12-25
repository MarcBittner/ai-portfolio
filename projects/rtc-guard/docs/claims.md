# Claims

- "Tokens are checked by code, not by a model." | src/rtc_guard/token.py:106 | POST /v1/token then /v1/verify on a local test client, and both on the live page
- "Rules review the grant when no model answers." | src/rtc_guard/grant_audit.py:225 | grant_audit.audit with mode offline: 4 findings for the viewer with no room, a day-long lifetime and publish rights
- "The browser's own model does not write the findings." | src/rtc_guard/grant_audit.py:230 | read the client_audit branch; not run with a local model
- "Attacks run as real code." | src/rtc_guard/adversary.py:36 | ./run.sh demo: 8/8 blocked; POST /v1/verify twice on one token gave ok both times
- "When the server gets an answer from a model, the model's findings replace the rules' findings." | src/rtc_guard/grant_audit.py:239 | live page: the model listed 3 findings and left out the publish right the rules list
- "a reply that cannot be read as JSON shows as no findings" | src/rtc_guard/grant_audit.py:176 | _parse("sorry I cannot") gave an empty findings list
- "Anyone who reads it can forge a token." | src/rtc_guard/token.py:19 | read
- "Runs eight attacks against the token code and shows why each was stopped" | src/rtc_guard/adversary.py:36 | ./run.sh demo
- "Eight written threats for a live audio and video pipeline, with mitigations" | src/rtc_guard/threat_model.py:1 | live page and ./run.sh demo: 8 threats
- "ten example grants with expected findings" | src/rtc_guard/grant_audit.py:268 | evaluate("offline"): grants 10
- "Signs a token from one of four templates: viewer, publisher, agent or data_only" | src/rtc_guard/token.py:37 | live page drop-down

## Not run

- Step 3's button and step 4 were run on the live address, as were steps 1 and 2. A local model in the browser was not run. `./run.sh setup`, `demo`, `test` (78 passed, 13 skipped) and `serve` were run in a copy.

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
