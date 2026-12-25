# Claims checked for the README

- "The model only proposes a step." | src/tool_agent/agent.py:178 | eval suite approval and scope cases; live risky action held
- "The user comes from the session." | src/tool_agent/api.py:81 | live "Another user's data" rejected the user_id argument; api.py accepts user alice or bob
- "Outside text is screened by rules." | src/tool_agent/guard.py:12 | live injection blocked; guard.scan allowed a rephrased attack
- "Writes go through a ledger." | src/tool_agent/mcp_server.py:27 | live crash and resume; eval variant without the ledger fails resume
- "20 of 20 cases pass" | src/tool_agent/evals.py:23 | python -m tool_agent.evals and the live Eval gate
- "A scripted suite of 20 cases in 7 behaviours, with four weakened variants" | src/tool_agent/policy.py:15 | ran each variant: each failed the gate
- "A run stops after 8 steps." | src/tool_agent/agent.py:26 | code read

## Not run
- Dockerfile build: not run (no image builds in this batch).
- Model planner: not walked in this run.

## Pictures
- Pending: added later by script.
