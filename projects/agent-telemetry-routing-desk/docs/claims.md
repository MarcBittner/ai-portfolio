# Claims checked for the README

- "A broken trace names the service." | src/agent_telemetry/core.py:32 | Opened run-05 in the local app: mcp-repo named. Linked a step to another parent in the same run: still read as complete, so the README says so
- "Identity is checked apart from the trace." | src/agent_telemetry/core.py:49 | Changed one step's identity only: complete true, identity followed false
- "Audit events have their own check." | src/agent_telemetry/core.py:80 | Pressed audit-kept-local: MISSING 79
- "The boundary check reads the host name." | src/agent_telemetry/core.py:104 | Tried x.azure.us.evil.com and an address with .azure.us in the query: both refused
- "Sending everything to the SIEM, the security team's log store, costs $3,234 a month." | src/agent_telemetry/core.py:86 | Read in the local app
- "Press **tuned**, and it falls to $526 with the audit events still kept." | src/agent_telemetry/core.py:7 | Read in the local app
- "The check fails and shows 79 audit events missing from the SIEM." | src/agent_telemetry/core.py:15 | Read in the local app

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally.
- The Prometheus expressions: the app shows them and does not run them, and neither did this check.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
