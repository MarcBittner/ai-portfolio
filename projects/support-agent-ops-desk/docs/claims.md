# Claims
- "**Rules own the verdict and the route.**" | src/opsdesk/engine.py:44 | tests (22 passed) cover agree and disagree; not run against a live model
- "**A hard failure rolls a change back.**" | src/opsdesk/domain.py:94 | browser: c2 and c4 rolled back, c3 held
- "**Containment counts what the agent should resolve.**" | src/opsdesk/domain.py:47 | browser: both columns shown per channel
- "**Dispute work that moves money or closes a case waits for a person.**" | src/opsdesk/domain.py:159 | browser: five disputes routed; proposal "automate" rejected
- "Lists the latest approvals and rejections" | src/opsdesk/api.py:121 | browser: Audit tab showed d1 approved; the list returns the last 50

## Not run
- "Ask the model first" with a model: no gateway was set.
## Pictures
- pending
## Unsure
- none
