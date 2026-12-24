# Claims in the README and what backs them

- "Fixed rules, no model." | src/workshop/core.py:16 | read all of the code: no request leaves the server; tests/test_core.py
- "Personal data goes to the back of the line." | src/workshop/core.py:22 | tests/test_core.py; added a personal-data task for 900 people: it still ranked below the others; the same task marked internal came first, which the README says
- "A risky prompt is stopped, with a safer copy." | src/workshop/core.py:80 | tests/test_core.py; tried names, a password, an IBAN and foreign phone numbers (missed) and a 13-digit order number (flagged as a card)
- "The handout matches the session on screen." | src/workshop/core.py:71 | downloaded handout.md in Chromium; a script checked that the handout holds each agenda title, job aid line, safeguard and the prompt of the session

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the Discovery table as it opens, with the last row on "Hold for review".
- `docs/after.webp`: the Practice section after "Check prompt" on the sample text, with the findings and the safer version.
