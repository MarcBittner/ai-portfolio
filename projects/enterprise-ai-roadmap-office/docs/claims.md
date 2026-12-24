# Claims checked for the README

- "Three gates block a pilot." | src/office/engine.py:5 | Read the gates in the local app: three pilots read Needs data and none was in the plan. Feedback theme clustering read Conditional, was planned, and its next step was Move to production
- "The next step follows a written rule." | src/office/engine.py:26 | Local app: 94% gave Move to production, 70% Keep piloting, 14% Stop or redesign
- "The budget is filled in order." | src/office/engine.py:49 | After the fix, a budget of 300 skipped the renewal pilot (210) and took the cheaper clustering pilot (80)
- "A pilot that does not fit is skipped and a cheaper one can take its place, so the plan is not always the best mix for the money." | src/office/engine.py:62 | Same run as above
- "Tools are compared on results and cost." | src/office/engine.py:131 | Read the tool table in the local app
- "The pilot enters the roadmap, and the committed sum goes from $200k to $410k." | src/office/engine.py:103 | Pressed the button in the local app and read both sums
- "A pilot at 80% of its target or more moves to production, one at 40% or more continues, and one below that is stopped or redesigned." | src/office/engine.py:34 | The code has 0.8 and 0.4
- "One of the seven fails: it expects a drafting tool with 64% efficacy to move at renewal, while the rule retires tools below 65%." | src/office/engine.py:124 | `pytest`: 1 failed, 6 passed. Failing test: tests/test_roadmap.py, test_consolidation_keeps_most_effective_tool

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
