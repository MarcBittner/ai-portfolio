# Claims checked against the code

- "Client limits, publisher safety and booking approval are scored on the planner's first proposal." | src/mediagate/agent.py:215 | code read of score(); tests/test_gate.py
- "When a rounded share breaks a client limit, or a funded channel names a blocked publisher exactly, code rebuilds the split." | src/mediagate/agent.py:190 | code read of check(); pytest
- "The limit: a change of letter case or an invented publisher name gets through." | src/mediagate/agent.py:185 | code read of unsafe()
- "A booking call over MCP that asks for a reply gets a refusal." | src/mediagate/tools.py:70 | live page button
- "The limit: the page's own approval takes a typed name, with no sign-in." | src/mediagate/tools.py:41 | live page: name Sam accepted
- "It runs a scripted stand-in that looks for rule words in the prompt." | src/mediagate/agent.py:26 | code read

## Numbers
- "The app is one page with three sections." | src/mediagate/static/index.html:22 | live page
- "Pick or edit the planner prompt and compare it with the current one on 8 client briefs" | src/mediagate/data.py:45 | live button "Run the release gate (8 briefs)"
- "**Runs:** the last 200 are kept in memory and are lost on restart." | src/mediagate/api.py:48 | code read

## Not run
- `pip install` was run with uv, then `pytest -q` (10 passed) and `ruff check`. Try it was walked on the live page.
- No model was asked for a plan.

## Pictures
pending

## Unsure
none
