# Claims behind the README

- "The checks and the change are PowerShell scripts you can read on screen." | src/escalation_desk/app.py:71 | view() returns both scripts; live page showed them.
- "The change runs only after the checks have run and approval is ticked." | src/escalation_desk/app.py:127 | local API: apply before check 409, apply without approval 409; live page showed the refusal.
- "A ticket closes only when the checks pass after the change." | src/escalation_desk/app.py:156 | tests/test_api.py test_cannot_close_before_verification passes.
- "Code builds the article from the recorded check results." | src/escalation_desk/app.py:140 | live page article; a root cause with invented PASS lines was accepted as text.

## Not run
- The Docker image was not built; the README does not use it.

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
