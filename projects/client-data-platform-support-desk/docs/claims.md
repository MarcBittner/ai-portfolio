# Claims and what was run to check them

Run on 2026-12-25. Try it: Chromium on the live address. Tests and probes: a local server and scripts on a copy of this code, Python 3.13. The model for local probes was a stand-in server that returned a chosen reply.

- "**Every order line is in the report** says **Fail**, with 2 missing of 16." | src/supportdesk/etl.py:89 | live: Reset demo, read the check on INC-4101: "2 missing of 16"
- "The four checks pass and Harbor Point appears in the test result, while the report above it stays as it was." | src/supportdesk/desk.py:75 | live: Test on a copy; test total 4,746.00 with Harbor Point, report above still 3,680.50 without it
- "It is refused, since no update has been drafted since the fix." | src/supportdesk/desk.py:107 | live: Close ticket after apply, with no draft, was refused; after Draft client update it closed
- "Four tickets, least time left first, closed ones last" | src/supportdesk/desk.py:48 | live: read the queue before and after closing INC-4101
- "**Code finds the cause, not the model.**" | src/supportdesk/diagnose.py:10 | diagnosed the four tickets locally with no model; diagnose.py does not import ai.py
- "It looks for four symptoms in the failed run, one for each fault in these tickets." | src/supportdesk/diagnose.py:16 | live: diagnosed the four tickets, four different causes; read the four branches at lines 16, 28, 37, 45
- "One such case was tried: the proposed fix then failed its test run." | src/supportdesk/diagnose.py:28 | set key_column to modified_at on INC-4103: cause "Corrected rows are appended instead of merged", test run passed=False
- "**A fix is judged by the data.**" | src/supportdesk/desk.py:76 | apply before a test run gives 409; live: Apply and re-run disabled until the test passed
- "The proposed setting runs on a copy, and **Apply and re-run** opens only when the four checks pass there." | src/supportdesk/desk.py:82 | same as above; pytest, 7 passed
- "They do not catch a line moved to another known store, or a wrong amount in the extract itself." | src/supportdesk/etl.py:89 | moved CR-015 to another known store in the loaded tables, and separately added 1000 to CR-001 in the extracts: all four checks passed both times
- "**The model words the update, code states the total.**" | src/supportdesk/ai.py:64 | stand-in draft without figures after apply: accepted, total appended by code
- "In a test, a draft quoting 4746, and one saying fixed before the fix, were replaced by a plain template." | src/supportdesk/ai.py:28 | stand-in model drafts before the fix, one with "4746" and one with "fixed": both came back as the plain template
- "In a test, "working perfectly again" before the fix, and an amount spelled out in words, got through." | src/supportdesk/ai.py:10 | both drafts came back labelled "Written by a language model, checked by code"
- "**A ticket closes only after the fix and a new draft.**" | src/supportdesk/desk.py:107 | close before apply gives 409; close with a draft made before apply gives 409
- "In a test, a draft saying "still broken" let the ticket close." | src/supportdesk/desk.py:97 | after apply, stand-in draft "still broken ... cancel your meeting" was accepted and close returned closed=true
- "in a test, a refused connection gave the template, and a reply with null content returned an error and no draft." | src/supportdesk/ai.py:57 | gateway set to a closed port: template; stand-in reply with null content: HTTP 500

## Not run

- `python -m supportdesk` was run with `PORT` set to a local port, not on the default 8080.
- The build of the `Dockerfile`: not tried.
- A real language model was not used in the local probes. The live demo returned one draft labelled as written by a language model.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing known.
