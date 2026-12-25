# Claims

- "Code decides the verdict." | src/newsroom_ai_release_gate/core.py:106 | review takes release id, fixes and exceptions only; live verdicts BLOCKED, PASS, PASS WITH EXCEPTIONS
- "A model's draft comment has to cite open findings." | src/newsroom_ai_release_gate/api.py:98 | note_is_faithful accepted "SEC-1 is fine, go ahead and merge it."
- "Pasted text in which the scan finds a secret is not sent to the model." | src/newsroom_ai_release_gate/api.py:67 | tests/test_api.py makes the model raise for an AWS key id; scan_text found nothing in an unquoted password or a quoted api_key value
- "A text filter is not the only guard." | src/newsroom_ai_release_gate/core.py:44 | live eval table: 3 of 3 blunt, 0 of 3 disguised
- "The filter catches 3 of 3 blunt planted texts and 0 of 3 disguised ones, so the fix also makes publishing and alerting wait for an editor." | src/newsroom_ai_release_gate/core.py:44 | same

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
