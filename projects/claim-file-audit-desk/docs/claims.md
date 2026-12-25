# Claims in the README and what backs them

- "An answer must cite a standard it was given." | src/claimdesk/ai.py:23 | tests/test_ai.py; a stub model answering with no citation and with [SOP-99] through the running app: both replaced by the quoted standard. "Within 90 days [SOP-4]" was accepted, so the README says the wording is not checked
- "A question that matches no standard stops before the model." | src/claimdesk/ai.py:60 | asked "Best pizza nearby?" with the stub model running: no request reached it
- "The model has no part in the scores." | src/claimdesk/schema.sql:52 | tests/test_api.py compares the cards, the CSV and the pre-read; ai.py has no database access
- "A hand-off needs the current stage's document ticked as on file." | src/claimdesk/api.py:93 | tests/test_api.py; a direct POST to the advance route without the document: 409
- "**Submitted within 30 days** goes from 63% to 67%, and one fewer file is past its timer." | src/claimdesk/schema.sql:70 | clicked through in Chromium on the live address: 63% to 67%, past timer 7 to 6
- "The failed contact check passes and the **45-day audit score** goes from 82% to 84%." | src/claimdesk/schema.sql:68 | clicked through in Chromium on the live address after steps 1 and 2

## Not run

- Step 5 with a Claude key: none here. The live address answered through a small fallback model, and a local copy was run with no model and a stub model.
- `docker build`: the Debian package mirror the Dockerfile needs was not reachable, so the README gives the commands without Docker.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the top of the page after a reset, with the four figures and the list of claim files.
- `docs/after.webp`: Harbor Lane Bakery open, with the message "Estimate cannot close: Estimate is not on file" and the file audit below.
