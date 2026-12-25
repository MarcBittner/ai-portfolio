# Claims in the README and what backs them

- "An answer must cite a standard it was given." | src/claimdesk/ai.py:23 | tests/test_ai.py; a stub model answering with no citation and with [SOP-99] through the running app: both replaced by the quoted standard. "Within 90 days [SOP-4]" was accepted, so the README says the wording is not checked
- "An off-topic question stops before the model." | src/claimdesk/ai.py:60 | asked "Best pizza nearby?" with the stub model running: no request reached it
- "The model has no part in the scores." | src/claimdesk/schema.sql:22 | tests/test_api.py compares the cards, the CSV and the pre-read; ai.py has no database access
- "A stage closes only when its document is ticked as on file." | src/claimdesk/api.py:93 | tests/test_api.py; a direct POST to the advance route without the document: 409
- "**Submitted within 30 days** goes from 63% to 67%, and one fewer file is past its timer." | src/claimdesk/schema.sql:70 | clicked through in Chromium on a local copy: 63% to 67%, past timer 7 to 6
- "The failed contact check passes and the **45-day audit score** goes from 82% to 84%." | src/claimdesk/schema.sql:68 | clicked through in Chromium on a local copy after steps 1 and 2

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.
- Step 5 with a real model: no key or gateway here. It was run with no model and with a stub model.
- `docker build`: the Debian package mirror the Dockerfile needs was not reachable, so the README gives the commands without Docker.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the top of the page after a reset, with the four figures and the list of claim files.
- `docs/after.webp`: Harbor Lane Bakery open, with the message "Estimate cannot close: Estimate is not on file" and the file audit below.
