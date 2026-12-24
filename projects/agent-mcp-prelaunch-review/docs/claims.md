# Claims

- "The model only proposes." | src/devgate/llm.py:76 | in-process client: a task goes through the plan, then the policy function; live "Let the model pick the tool call" was held by rule H1
- "Its answer becomes a tool name and arguments, and a plain function decides allow, hold or deny from the agent, the arguments and the session." | src/devgate/domain.py:132 | python -m devgate.evaluate, all cases pass
- "Untrusted text lowers privilege." | src/devgate/gateway.py:97 | read the comment, then tried pull request, role and staging deploy: each denied; sandbox and warehouse allowed; a new session id deployed to staging
- "A changed server is quarantined." | src/devgate/domain.py:57 | tampered each of the six reviewed servers, then called it: rule S2 each time
- "A held request is checked again at approval." | src/devgate/gateway.py:106 | held a role request, read the comment, approved as sam: denied with T1
- "Seven sample tool calls, with the decision, the rules that fired and the advice sent back to the agent" | src/devgate/static/index.html:45 | counted the step buttons on the live page
- "The call is allowed and four investor fields come back masked." | src/devgate/domain.py:83 | live step a
- "The log keeps the last 100 entries per session and the page shows 30." | src/devgate/gateway.py:45 | tests/test_app.py log chain test; the 30 is src/devgate/api.py
- "The server keeps 100 sessions." | src/devgate/api.py:19 | read the code

## Not run
- Docker image build: not allowed on this machine. `uvicorn` was run through the test client, not as a printed server command.

## Pictures
- pending

## Unsure
- none
