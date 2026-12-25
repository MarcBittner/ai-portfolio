# Claims
- "**A serious finding blocks the merge.**" | src/pipegate/gate.py:61 | browser: all ticked gave MERGE BLOCKED; only owner tag gave RELEASE ALLOWED with WARN
- "**Each finding names its controls.**" | src/pipegate/gate.py:70 | browser: findings listed HIPAA, SOC 2, ISO ids
- "**Drift is a comparison with reviewed state.**" | src/pipegate/drift.py:13 | browser: Run drift check gave 4 findings
- "**The new version is judged against the old one.**" | src/pipegate/rollout.py:41 | POST /api/rollout for all 10 pairs; errors rolled back
- "**Too little traffic does not roll back.**" | src/pipegate/rollout.py:85 | slow-leak promoted with a warning; 5% step showed 300 of 400 requests

## Not run
- none
## Pictures
- pending
## Unsure
- none
