# Claims

- "Rules decide what is allowed." | src/bankdesk/api.py:95 | gate walk in Chromium: blocked and allowed actions matched the rules verdict
- "A model verdict is checked for form." | src/bankdesk/investigate.py:38 | ./.venv/bin/pytest -q: 14 passed, including test_bad_model_replies_are_rejected
- "A model summary is checked for numbers." | src/bankdesk/record.py:65 | pytest test_model_summary_with_invented_number_is_discarded passed
- "The audit log is hash chained." | src/bankdesk/record.py:37 | pytest test_tampering_breaks_the_chain passed; page showed hashes verify, 5 entries

## Not run

- promtool and terraform validate: not run.
- Dockerfile: not built.
- Local run with a model gateway: none available.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script. The old docs/screenshot.png is no longer linked.

## Unsure

Nothing.
