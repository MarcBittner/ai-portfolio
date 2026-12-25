# Claims behind the README

- "The proposal does not decide what runs." | src/clearingdrill/gate.py:108 | gate.review with an empty proposal and with delete_old_primary gave the same final plan; live run added four steps to a three-step proposal.
- "A replica more than 5 seconds behind, or a target in another geography, blocks the region move." | src/clearingdrill/gate.py:45 | lag 5 gave failover, lag 6 gave degrade; live page: EU outage with target us-east-1 gave degrade.
- "The plan runs only after someone presses approve." | src/clearingdrill/api.py:93 | tests/test_core.py test_guided_path: a second approval answers 409.
- "Each run keeps a hash-chained change record." | src/clearingdrill/change.py:10 | live page showed "hash chain verified"; tests/test_core.py detects a changed entry.
- "The error budget report shows 30.1 minutes of impact and 3 of 4 firms over budget, against 53.4 minutes with no action." | src/clearingdrill/budget.py:58 | live page and a local call of budget.compare for region-outage.
- "Error budget: a 30-day window of 43,200 minutes, times the share the service level allows to fail." | src/clearingdrill/budget.py:8 | WINDOW_MIN = 30 * 24 * 60; test_budget_arithmetic.
- "The checked plan does not win on impact in each case: on the EU outage with its default target, the unchecked one scores lower." | src/clearingdrill/budget.py:58 | budget.compare on eu-outage: gated 23.3, unchecked 15.5.

## Not run
- none

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
