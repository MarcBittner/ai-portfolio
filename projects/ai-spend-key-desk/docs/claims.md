# Claims

- "**Policy decides, the model reads.** Where the rules and the model both read a value from the message, the page takes the reading of the rules and shows both." | src/spendward/agent.py:45 | live: rules read and model read shown side by side
- "**Some instructions are cut out first.** Matches of a few text patterns are cut out in one pass before the model sees the message, and after a hit no key is issued at once." | src/spendward/agent.py:12 | live Injection attempt: text removed, needs approval
- "**Figures in the email are checked.** A template replaces a model draft whose digits spell a number outside an allowed list." | src/spendward/brief.py:15 | code read and `./run.sh test` equivalent `pytest -q`: 14 passed
- "**A gateway check answers test calls.** It refuses an unknown or revoked key, a model outside the scope, or a call that would take recorded spend past the monthly limit." | src/spendward/desk.py:77 | live: 200, 403 on the other model, 401 after offboarding
- "Call the allowed model, which answers 200, then the other one, which answers 403." | src/spendward/desk.py:77 | live walk
- "Then press **test call** on the key gk-tagging: it answers 401." | src/spendward/offboard.py:40 | live walk

## Not run
- `./run.sh setup` and `./run.sh serve` were not run here; the tests (14 passed) and the eval (passed) ran from a copy with the same dependencies.

## Pictures
- pending, added by the picture script

## Unsure
- none
