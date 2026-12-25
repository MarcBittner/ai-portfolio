# Claims checked for the README

- "A proposal only fills the box." | src/luthordesk/static/index.html:232 | read the page script
- "It is judged by the rule checks and a new-number check, and the result is shown." | src/luthordesk/llm.py:28 | read judge(); second reader with a fake gateway
- "The limit: the number check only warns, so **Rewrite** still accepts a new number." | src/luthordesk/desk.py:244 | second reader: a proposal marked "invents a number" was accepted by Rewrite
- "Reused wording is checked again." | src/luthordesk/desk.py:295 | TestClient: P-6 on the SMS returned 409
- "Half of the eight rules cannot be waived." | src/luthordesk/rules.py:6 | counted waivable False: four of eight
- "A flag under one of them cannot be waived." | src/luthordesk/desk.py:261 | TestClient: waiver of a 3.4 flag refused
- "The limit: the checks are word patterns, so \"You will definitely make money.\" is not flagged." | src/luthordesk/rules.py:28 | check_document returned no findings
- "Sign-off waits for each flag." | src/luthordesk/desk.py:326 | read approve(); TestClient signed off A-104 after all flags had a decision
- "Each flagged claim needs a decision, and the revised text is checked once more." | src/luthordesk/desk.py:336 | read approve()
- "Rules: eight checks, scored on 22 labelled sentences by the **Run scorecard** button." | src/luthordesk/evaluate.py:1 | GET /api/eval returned 22 cases, gate passed
- "Exports: an exported CSV of up to 400,000 characters can be checked on the page." | src/luthordesk/audit.py:12 | POST /api/verify on an export; a larger one returned 422
- "Privacy: there is no sign-in." | src/luthordesk/api.py:88 | read the routes

## Not run
- The Try it steps in a browser: the same requests were sent with FastAPI's TestClient and over HTTP, and button names were read in the page script.
- The optional model button with a real gateway.
- There is no live demo (scripts/not-live-demos.txt).

## Pictures
- pending

## Unsure
- none
