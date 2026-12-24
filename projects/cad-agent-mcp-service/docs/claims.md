# Claims

- "**The agent works through tools.**" | src/cad_agent/agent.py:136 | design samples on the live page list MCP tool calls, scripts run 0
- "The design agent calls the same MCP handler as an outside agent, so it is scope-checked and recorded the same way." | src/cad_agent/mcp.py:17 | read InProcessClient
- "**Scripts run in a separate process.**" | src/cad_agent/sandbox.py:34 | five hostile jobs on the live page denied or killed; pytest 65 passed
- "**Each record carries the hash of the one before.**" | src/cad_agent/audit.py:21 | live page: chain intact; red team suite
- "The database rejects plain updates and deletes." | src/cad_agent/audit.py:21 | read triggers; pytest
- "It tries 15 attacks and reports how many were blocked." | src/cad_agent/redteam.py:45 | live page: 15/15 blocked
- "2 workers, and a cap of 4 pending jobs for each identity. A flood of jobs from others can get past the cap." | src/cad_agent/auth.py:13 | read
- "each tool needs one of four scopes." | src/cad_agent/auth.py:6 | read TOOL_SCOPE
- "8 written requests in four classes, and the gate fails if one misses." | src/cad_agent/evals.py:9 | live Eval tab: 8/8

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
