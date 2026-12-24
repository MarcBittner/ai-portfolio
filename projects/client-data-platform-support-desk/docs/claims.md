# Claims and what was run to check them

Run on this code with Python 3.13 and Chromium, on a local server. The model was a stand-in server that returned a chosen reply.

- "**Every order line is in the report** says **Fail**, with 2 missing of 16." | src/supportdesk/etl.py:102 | opened the page in Chromium and read the check
- "The four checks pass and Harbor Point appears in the test result, while the report above it stays as it was." | src/supportdesk/desk.py:75 | pressed the buttons in Chromium: test total 4,746.00, report still 3,680.50
- "Four tickets, least time left first, closed ones last" | src/supportdesk/desk.py:48 | read the queue in Chromium; pytest test_ticket_flow_enforces_order
- "**Code finds the cause, not the model.**" | src/supportdesk/diagnose.py:10 | diagnosed the four tickets with no model; only ai.py calls the model
- "It knows four kinds of fault, the ones in these tickets." | src/supportdesk/diagnose.py:50 | counted the findings; four tickets, four causes
- "For another kind it says no known cause was found and to escalate." | src/supportdesk/desk.py:66 | set the key column to store_id, a fault it does not know: refused with that text
- "**A fix is judged by the data.**" | src/supportdesk/desk.py:76 | pytest test_each_client_fails_diagnoses_and_recovers; apply before the test run gives 409
- "**The model words the update, code states the total.**" | src/supportdesk/ai.py:64 | stand-in model draft without figures: accepted, and code added the total
- "A draft is replaced by a plain template if it holds a digit outside the ticket number, one of ten technical terms, or a word such as fixed before the fix is in." | src/supportdesk/ai.py:9 | sent the three drafts from a stand-in model: each was rejected with its reason; counted ten terms
- "In a test, "works perfectly again" and an amount spelled out in words got through, so a person should read the draft." | src/supportdesk/ai.py:10 | sent both drafts before the fix: both were shown as written by a language model
- "**A ticket closes only after an honest update.**" | src/supportdesk/desk.py:108 | closed before the update in Chromium: refused; an update drafted before the fix does not count, pytest

## Not run

- The live address: this network refuses it. The Try it steps were done on a local server from the same code.
- The build of the `Dockerfile`: not tried. The commands under Run it were run.
- A real language model: none was reachable, a stand-in server was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
