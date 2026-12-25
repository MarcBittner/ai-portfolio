# Claims

- "A model plan is checked before it is shown as the plan." | src/gate/engine.py:52 | read run: chosen = model only after check passes
- "It is checked for missing requirements, cycles, files outside the requirements and skipped needs, though not in every arrangement." | src/gate/domain.py:96 | live checks list; bad proposals rejected
- "Two tasks listing the same file must run one after the other." | src/gate/domain.py:96 | live bad proposal "Two agents edit api/router.py at once" rejected
- "A plan that gives a file under `migrations/` or `infra/` to a coding agent is rejected." | src/gate/domain.py:96 | agent-edits-migration rejected; pytest 16 passed
- "A circular spec or a requirement with an empty acceptance line stops before planning." | src/gate/domain.py:73 | live circular-spec and no-acceptance: no change proposed
- "Five written specs with files, needs and acceptance lines" | src/gate/domain.py:30 | read CASES: five
- "Six hand-made wrong plans" | src/gate/domain.py:176 | evaluate: six bad proposals rejected
- "All visitors share it." | src/gate/api.py:19 | read: one list
- "Known fault: some model replies of the wrong shape make the request fail with a server error." | src/gate/engine.py:58 | engine.check with a list as agent raised TypeError, which run does not catch

- "A spec that cannot be checked gets no plan." | src/gate/domain.py:73 | live circular-spec and no-acceptance

## Not run

- none: the run commands were run in a copy (16 passed, 11/11, health ok)

## Pictures

pending
