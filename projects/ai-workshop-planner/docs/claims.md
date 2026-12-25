# Claims in the README and what backs them

- "Fixed rules, no model." | src/workshop/core.py:16 | read all of the code: no request leaves the server; tests/test_core.py
- "Personal data goes to the back of the line." | src/workshop/core.py:22 | tests/test_core.py; added a personal-data task for 900 people: it still ranked below the others; the same task marked internal came first, which the README says
- "The checker flags some private data and shows a safer copy." | src/workshop/core.py:80 | tests/test_core.py; tried names, a password, an IBAN and foreign phone numbers (missed) and a 13-digit order number (flagged as a card)
- "The handout matches the session on screen." | src/workshop/core.py:71 | downloaded handout.md in Chromium; a script checked that the handout holds each agenda title, job aid line, safeguard and the prompt of the session
- "It looks for card numbers of 13 to 16 digits, US Social Security numbers with hyphens, email addresses, US-style phone numbers with separators, amounts written as a $ sign and then a digit, and the words salary, wage, diagnosis, medical and disability." | src/workshop/core.py:80 | ran check_prompt on samples of each kind

## Not run

- None. The five steps were clicked through on the live address.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the Discovery table as it opens, with the last row on "Hold for review".
- `docs/after.webp`: the Practice section after "Check prompt" on the sample text, with the findings and the safer version.
