# Claims
- "**With the box ticked, a timeout is unknown.**" | src/regpay/sim.py:95 | live page: 0 charged twice with both boxes on; 12 with the box off
- "**With the box ticked, the backup is used only when the first processor did not take the request.**" | src/regpay/sim.py:95 | tests (612 passed)
- "**The model can only add caution.**" | src/regpay/triage.py:81 | tests; live page: model said Declined and was overruled
- "**The rules read phrases, not meaning.**" | src/regpay/triage.py:46 | "payment captured, then connection refused on receipt" gave not_charged
- "They run 200 seeds at three limits and require no" | tests/test_core.py:8 | pytest: 612 passed
- "there is no sign-in and nothing is saved" | src/regpay/api.py:35 | code read

## Not run
- none
## Pictures
- pending
## Unsure
- none
