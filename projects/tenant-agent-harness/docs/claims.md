# Claims
- "**A step runs only if the checks pass.**" | src/policy.ts:11 | npm test (12 passed); curl with config.exportHosts set to the attacker host was allowed
- "**A search stays inside the tenant.**" | src/tools.ts:6 | browser: the analyst got r-901 denied and 0 search hits
- "**Flagged sentences do not reach the model.**" | src/injection.ts:12 | browser: r-102 quarantined; code read for titles
- "**A model briefing is checked for citations.**" | src/orchestrator.ts:50 | npm test covers it; not run against a live model
- "**The on-premise profile makes no model call.**" | src/deploy.ts:10 | browser: on-premise run gave a template; code read
- "the server stores no runs" | src/server.ts:33 | code read

## Not run
- A model briefing with a live model: no gateway was set.
## Pictures
- pending
## Unsure
- none
