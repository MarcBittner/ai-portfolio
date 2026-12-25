# Claims

- "You see success rate, cache use and queue wait, then 5 root causes with the builds and builders each explains." | src/buildops/farm.py:3 | live page: 5 findings
- "**Code finds and sizes the problems.**" | src/buildops/analyse.py:136 | live: metrics and findings appear with no model call; eval 20 of 20
- "**The model's text is checked.**" | src/buildops/verify.py:9 | live simulate box: 99, 7 and lx-99 rejected; tests for drift and lost cause
- "The limit: this is a pattern match, and some wrong text passes." | src/buildops/verify.py:10 | tried 64 from x86_64, 304,304 and _lx-10_: all passed
- "**A large change is not approved whole.**" | src/buildops/store.py:33 | live: queue change refused at 41.7%, canary within limit
- "The limit: the canary shows the same diff as the full change." | src/buildops/plan.py:76 | live: canary diff still says desired_capacity = 14
- "**Apply needs an approval.**" | src/buildops/store.py:49 | test_apply_requires_approval_and_approval_changes_projection: 409
- "All visitors share proposal states and see the newest audit entries, until a restart." | src/buildops/store.py:8 | read store.py: module-level state
- "Some malformed replies fail the request." | src/buildops/model.py:43 | read narrate(): a null content raises AttributeError, not caught

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
