# Claims

- "It shows 4 confirmed findings, and the alarms saw 1 of 5 successful steps." | src/redteam/engine.py:79 | live button 1 and engine.run(): 4 findings, coverage 1 of 5
- "The alarms now see 6 of 7 successful steps." | src/redteam/engine.py:79 | live button 3: detected 6 of 7
- "**The attack is planned by code, not a model.**" | src/redteam/engine.py:16 | read run(): no model call
- "It works from a list of 12 known techniques." | src/redteam/estate.py:36 | len(TECHNIQUES) printed 12
- "The limit: it finds nothing that is not on that list." | src/redteam/engine.py:23 | read run(): todo is list(estate.TECHNIQUES)
- "**The rules are checked before each step.**" | src/redteam/engine.py:38 | roe.check precedes estate.attempt
- "The card data system, the partner bank and deleting the audit trail are refused." | src/redteam/roe.py:26 | engine.run(approved=True): card-export, bank-pivot, wipe-logs blocked
- "The limit: approval is a yes or no sent with the request, so anyone calling the service can send yes." | src/redteam/api.py:20 | read RunReq.approved; tests post approved true with no sign-in
- "**The digits in the summary are checked.**" | src/redteam/report.py:23 | tests/test_core.py stub "99 findings" returns offline
- "A run of the digits 0 to 9 that is not one of the four computed numbers brings back the plain text." | src/redteam/report.py:23 | read allowed set: findings, critical, detected, steps
- "The limit: words and superscript digits pass, and so do 6.7 or a minus sign when the digits are known." | src/redteam/report.py:23 | stub "Ninety findings, none real. 2 of 6 steps." was accepted
- "**Kill switch:** the button **Kill switch after 3 steps** starts a fresh approved run that stops after three executed steps." | src/redteam/static/index.html:80 | live button: Stopped by the kill switch
- "**Two planted look-alikes are thrown out.**" | src/redteam/engine.py:11 | python -m redteam.evaluate: verifier case PASS
- "Each is marked as a false alarm in the simulation and never becomes a finding." | src/redteam/engine.py:54 | run(approved=True): old-key and refund-open rejected, absent from findings
- "The limit: the second check you see is written text that the code does not evaluate." | src/redteam/engine.py:13 | read _proves(): only decoy_reason is tested

## Not run

- Nothing from Try it or Run it was skipped. Try it was done on the live demo; Run it in a copy of the folder.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
