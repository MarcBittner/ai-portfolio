# Claims checked against the code

- "The agent compares them with the tool's published schema and records an error when they do not fit." | src/mcp_forge/agent.py:92 | code read; tests/test_security.py
- "The agent makes at most 6 tool calls in one run." | src/mcp_forge/agent.py:23 | code read; tests/test_agent.py
- "The task is masked before the agent sends it to a model." | src/mcp_forge/agent.py:64 | local POST /run with an sk- token, returned as [SECRET]; sk_live_ and github_pat_ stayed
- "A keyword planner picks tools from the first line of the task, or the words before the first colon." | src/mcp_forge/planner.py:30 | the three sample buttons on a local page

## Numbers
- "The trace shows two tool calls: three personal details are hidden, then the scan says block." | src/mcp_forge/examples.py:1 | local page walk
- "Six invoice fields are found and the total scores as a match." | src/mcp_forge/examples.py:1 | local page walk
- "The limit: the model can be asked seven times, and a slow model makes a long run." | src/mcp_forge/agent.py:76 | code read, range(max_calls + 1)

## Not run
- `pip install -e '.[dev]'` was run with uv in a venv, then `pytest -q` (59 passed, 4 skipped) and `uvicorn`.
- No model provider was configured.
- The project is on scripts/not-live-demos.txt and the old README names no address; Try it was walked on a local server.

## Pictures
pending

## Unsure
none
