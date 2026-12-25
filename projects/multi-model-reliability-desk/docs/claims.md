# Claims

- "The note does not decide the findings." | src/reliab/llm.py:48 | read summary_facts and api.py: the review runs before the model call
- "A digit run that the summary lacks brings up the template instead." | src/reliab/llm.py:44 | tests passed
- "The limit: units and meaning are not checked, so a burn rate can be called a percentage." | src/reliab/llm.py:41 | live note said "burn rate of 17.0 percent" and was shown
- "A config fix is tried before it is marked." | src/reliab/engine.py:36 | live: two findings marked re-checked
- "Providers in one family count once." | src/reliab/checks.py:30 | live: SHARED_FAMILY finding

## Not run

- `python3 -m venv .venv` and `pip install`: this machine's python3 cannot make a venv; the same venv and editable install were made with uv. pytest (29 passed) was run. The server was not started for this project; the live address was walked instead.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
