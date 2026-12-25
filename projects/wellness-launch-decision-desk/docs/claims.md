# Claims

- "The verdict comes from written thresholds." | src/launch_desk/decide.py:34 | live walk of the four features; pytest 8 passed
- "Unless an opt-out rise holds it, iterate follows from a small group, a lift that is not significant or a negative feedback share that rounds to 30% or more." | src/launch_desk/decide.py:49 | read of decide()
- "The limit: the thresholds are fixed in code." | src/launch_desk/catalog.py:11 | read of catalog
- "An opt-out rise holds a feature." | src/launch_desk/decide.py:41 | live walk F2: hold
- "A rise of more than 0.5 points, rounded to two places, means hold, even with a good lift." | src/launch_desk/decide.py:41 | live walk F2
- "The checklist gates the rollout." | src/launch_desk/decide.py:57 | live walk F1: unticked box, rollout blocked, verdict ship
- "The limit: the what-if covers one box at a time, so changing a second box restores the first." | src/launch_desk/api.py:48 | read of tick(): the change is applied to the stored checklist
- "A ticked box is not saved." | src/launch_desk/api.py:48 | pytest test_checklist_what_if_does_not_persist
- "1. Press the F1 card, **Daily check-in streak freeze**. The verdict is ship, and the rollout runs in four stages: 1%, 10%, 50% and 100%, each with a gate." | tests/test_core.py:11 | live walk F1
- "The verdict is ship, and the rollout runs in four stages: 1%, 10%, 50% and 100%, each with a gate." | tests/test_core.py:11 | live walk F1
- "The smaller group has 1,480 users, under the 2,000 minimum, so the verdict is iterate." | src/launch_desk/catalog.py:11 | live walk F3
- "4. Press "F3 Guided thought-reframe exercise". The smaller group has 1,480 users, under the 2,000 minimum, so the verdict is iterate." | src/launch_desk/catalog.py:11 | live walk F3

## Not run

- Nothing in Try it was skipped.

## Pictures

- Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
