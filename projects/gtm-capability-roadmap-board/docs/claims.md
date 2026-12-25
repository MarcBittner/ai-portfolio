# Claims checked

- "The model writes criteria, not the ranking." | src/gtmboard/rules.py:12 | app run: the ranking was shown before any model call; read rules.py and ai.py
- "A draft needs three lines of the right shape." | src/gtmboard/ai.py:53 | pytest test_model_draft_is_used_only_when_it_has_the_shape passed
- "Each must start with Given, after any bullet or number, and hold "when" and "then"; a text reply with fewer such lines gives the standard template." | src/gtmboard/ai.py:17 | pytest, same test: a reply with no such lines gave the template
- "A draft shows where it came from." | src/gtmboard/web/index.html:76 | app run: the draft showed "Written by" with a small fallback model and a note
- "Release checks what was saved." | src/gtmboard/rules.py:38 | app run: release refused with a failed result, the SOX tester and no training tick; then released
- "It is refused if criteria are not approved, a saved result is failed or not tested, no tester was saved or training was not saved as done." | src/gtmboard/rules.py:40 | pytest test_release_needs_approval_passing_uat_independent_tester_and_training passed
- "For requests tagged SOX (financial controls), release is refused when the saved tester team is the requesting team." | src/gtmboard/rules.py:53 | app run: Finance as tester on the discount request showed the SOX blocker
- "SOX work wants a second team." | src/gtmboard/rules.py:53 | same run
- "Score: yearly value in thousands of dollars times confidence, plus 40 for each point of strategic fit, divided by effort points." | src/gtmboard/rules.py:7 | read; app showed 24.8 for 180 at 90%, fit 4, 13 points

## Not run

- Terminal Run it block: run with a uv-made virtual environment, because this machine's Python has no venv module.

## Pictures

Pending: taken later by a script.
