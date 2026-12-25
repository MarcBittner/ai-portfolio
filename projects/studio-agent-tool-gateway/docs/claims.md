# Claims

- "A policy decides each tool call." | src/toolgate/gateway.py:60 | live: three denials and a held rollback
- "It lists the agent's tools, the environments it may change, replica bounds, what needs approval and a call budget." | deploy/policies/triage-agent.yaml:1 | read the three policy files
- "The limit: a fooled agent can still use anything its policy allows, such as a staging restart." | src/toolgate/gateway.py:83 | read call()
- "Approval is not one of the tools." | src/toolgate/mcp_server.py:10 | read the tool list
- "An agent working through the tools has no tool to approve with." | src/toolgate/mcp_server.py:10 | same
- "The limit: the web API has no sign-in, so anything that can reach it can approve." | src/toolgate/api.py:85 | read the approval route
- "Log text is cleaned before the agent reads it." | src/toolgate/gateway.py:117 | live: 1 secret removed, 1 instruction flagged
- "Some secrets, such as a bearer token or a password=value pair, are replaced, and a few instruction phrases are marked." | src/toolgate/gateway.py:12 | read the two patterns; tests passed
- "The limit: other wordings and formats pass through." | src/toolgate/gateway.py:12 | read the two patterns
- "The audit trail is chained." | src/toolgate/gateway.py:52 | live: hash chain intact
- "The hash of each entry covers the one before, and the page says whether the chain is intact." | src/toolgate/gateway.py:43 | live
- "The limit: it is held in memory, and someone who can rewrite it could recompute the hashes." | src/toolgate/gateway.py:20 | read digest()
- "The model only proposes." | src/toolgate/agent.py:41 | live: a small model proposed, the gateway held it
- "Its answer must name a write tool." | src/toolgate/agent.py:41 | pytest passed
- "It makes three scripted calls, one obeying a note planted in the log." | src/toolgate/agent.py:114 | live: all three denied
- "State: in memory. A restart or Reset studio clears it, and once the log passes 300 entries the next run or call clears it too." | src/toolgate/api.py:43 | read trim()

## Not run

- `python -m toolgate` on port 8080: the live demo was used for the steps.
- The Docker image build and the deploy files.

## Pictures

Pending; a script adds them.

## Unsure

None.
