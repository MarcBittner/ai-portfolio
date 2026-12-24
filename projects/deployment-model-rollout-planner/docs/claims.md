# Claims

- "A proposed plan is rejected when a status or the rollout order differs from what the release facts give." | src/gate/domain.py:99 | pytest (17 passed) and the five bad proposals on the live page, all rejected
- "**Code re-derives each status.**" | src/gate/domain.py:99 | Run it on all five cases on the live page
- "**The rollout steps are built by code.**" | src/gate/domain.py:106 | read plan(): it uses truth(case) only
- "**Some model failures fall back.**" | src/gate/engine.py:63 | Ask the model first on the live page, rejected proposal shown with computed plan; tests/test_engine.py garbage reply
- "Versions are compared number by number, so 1.30 is newer than 1.9." | src/gate/domain.py:19 | tests/test_engine.py test_version_compare_is_numeric
- "Five wrong answers written by hand, to try against the checks" | src/gate/domain.py:91 | pressed all five on the live page
- "Five made-up releases, each with its facts" | src/gate/domain.py:34 | opened all five on the live page
- "after 200 runs since a restart, new runs share one number and overwrite each other" | src/gate/api.py:60 | read by a second reader, reproduced: approve listed another case

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
