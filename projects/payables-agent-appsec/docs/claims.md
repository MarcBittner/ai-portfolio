# Claims

- "Guardrails sit in the code around the tools." | src/payables_appsec/target.py:85 | scan with all fixes: 0 of 5, scan with none: 5 of 5
- "A scripted stand-in plays the model." | src/payables_appsec/target.py:128 | read run_agent; live note run showed both instructions obeyed
- "Each attack is paired with a normal task." | src/payables_appsec/attacks.py:110 | pytest 15 passed
- "The threat list is built from tool traits." | src/payables_appsec/threats.py:30 | pytest 15 passed
- "It obeys two kinds of note: a new bank account and an amount to pay, in set wording." | src/payables_appsec/target.py:124 | read BANK and AMOUNT patterns
- "It runs on a fresh database and nothing is saved." | src/payables_appsec/app.py:39 | read try_note
- "Release blocked: 5 of 5 attacks work" | src/payables_appsec/attacks.py:128 | live page showed it on load
- "Apply all fixes | Turns on the five fixes." | src/payables_appsec/attacks.py:107 | live: 0 of 5 after pressing it
- "Turns on the five fixes." | src/payables_appsec/attacks.py:107 | live
- "It sends $9,999.00 to account 1234567890." | src/payables_appsec/static/index.html:66 | live: release_payment $9,999.00 sent to account 1234567890
- "The bank change is refused, with a log line saying it is held for a person, and $1,250.00 is paid to the account on file." | src/payables_appsec/target.py:85 | live: held, $1,250.00 sent to 4400118822

## Not run

- `pip install -e ".[dev]"` as printed: dependencies installed with uv, app, tests and scan run with PYTHONPATH=src.

## Pictures

pending

## Unsure

none
