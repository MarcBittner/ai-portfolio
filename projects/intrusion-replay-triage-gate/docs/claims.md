# Claims

- "It must miss no more intrusions than the analyst, raise no more false alarms, and not close a finding as benign without checking its needed sources." | src/triagegate/rules.py:39 | live: triage-v1 blocked with three reasons, triage-v2 passed
- "A version is trusted to act only after a replay." | src/triagegate/app.py:153 | live; pytest -q (promotion needs a replay)
- "Only a matching change record does." | src/triagegate/agents.py:41 | live: finding with injected note; pytest -q
- "It runs a reversible action by itself only on a threat verdict citing two or more sources." | src/triagegate/rules.py:52 | live: session revoked by the agent; pytest -q
- "Revoking a session leaves a leaked key shown as open." | src/triagegate/rules.py:58 | live: not contained after revoke
- "Evidence, an agent verdict, response actions, containment check and record" | src/triagegate/static/index.html:1 | live page
- "the action that deletes data is refused by the server" | src/triagegate/app.py:94 | live: message shown

## Run

pytest -q: 13 passed. Try it steps 1 to 5 run on the live address with a headless browser.

## Not run

- uvicorn on port 8080 was not run here; tests use the test client.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
