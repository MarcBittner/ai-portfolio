# Claims

- "The checks show a stack ceiling of 99.351%, below the target the team wants, with 14 pages per on-call week." | src/slorollout/domain.py:61 | clicked the payments case on the live demo: Stack ceiling 99.351%, Pages / week 14
- "Code does the arithmetic." | src/slorollout/domain.py:61 | read ceiling, correct_burn, budget_min; ran the analysis for the four sample teams
- "The ceiling multiplies platform, database and one dependency." | src/slorollout/domain.py:61 | payments case showed 99.351% = 99.95 x 99.5 x 99.9
- "The limit: a proposed threshold under 10% away from the computed one passes, so 13x is accepted for a 30 day window." | src/slorollout/domain.py:148 | POST /api/check with page_burn 13 passed; 12.9 was blocked
- "The server refuses to approve a blocked plan." | src/slorollout/api.py:91 | approve on blocked plans answered 409; on passed plans 200
- "The limit: approval needs no sign-in, and only the listed checks count." | src/slorollout/api.py:86 | POST /api/approve with no credentials answered 200; a changed window passed
- "The target may not drop just to pass." | src/slorollout/domain.py:144 | proposal of 99.0 where 99.5 fits was blocked
- "A plan must pick the highest listed target that both the stack and the team's wish allow, or higher within the ceiling." | src/slorollout/domain.py:74 | 99.0 blocked for a 99.5 ask; best_target read
- "The limit: with a ceiling under 99.0, no listed target fits and every plan is blocked, including the rule plan." | src/slorollout/domain.py:75 | rule plan with dependency 98 came back blocked
- "A noisy team goes in wave 3." | src/slorollout/domain.py:150 | wave 2 with 20 pages was blocked
- "Over 7 pages a week, any other wave fails a check." | src/slorollout/domain.py:150 | wave 2 with 20 pages blocked; rule planner chose wave 3
- "The limit: the after figures then count 7 pages, which assumes the noise gets fixed." | src/slorollout/domain.py:106 | rule plan for 20 pages showed Pages / week 7 after
- "It works with no model." | src/slorollout/kit.py:85 | local run with no gateway: rule planner answered with its note
- "With no gateway set, or when the connection is refused, a rule planner answers and says so." | src/slorollout/kit.py:83 | no gateway: note shown; unreachable gateway covered by tests/test_app.py
- "A model gets up to two tries." | src/slorollout/kit.py:65 | pytest test_model_answer_is_validated: tries == 2

## Not run
- A local run against a real model gateway: none is available here. The live demo's Ask the model button was used once.
- `--reload` was left off in the local run. Python 3.13 was used, not 3.11.

## Pictures
- pending (a script adds them later)

## Unsure
- none
