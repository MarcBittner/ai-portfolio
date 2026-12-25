# Claims

- "A blocked plan cannot be approved." | src/propslo/api.py:90 | POST /api/check with the risky change, then approve: 409
- "**The model proposes and code does the checking.** A plan must stay within the ceiling" | src/propslo/domain.py:137 | read validate(); each rule has a case in the evaluation or the tests
- "For a wave 3 plan, the \"after\" metrics assume pages are at most 7. Nothing in the tool reduces them." | src/propslo/domain.py:104 | read apply(); live demo shows 14 before, 7 after
- "Some check rows show their failure message even when the row says pass." | src/propslo/static/index.html:45 | live demo, rule planner on the first case
- "If the ceiling shows below 99.0%, no listed target fits and every plan is blocked." | src/propslo/domain.py:73 | evaluated ceiling() with a 90% dependency
- "All teams and numbers are invented." | src/propslo/domain.py:10 | read META and SCENARIOS
- "You see a stack ceiling of 99.351%, 14 pages a week and three blocking findings." | src/propslo/domain.py:79 | live demo
- "The plan passes with a 99.0% target, a 14.4x page threshold and wave 3." | src/propslo/domain.py:160 | live demo
- "Four ready cases are provided" | src/propslo/domain.py:35 | live demo
- "The app keeps up to 200 proposals and 50 audit entries in memory, so a restart clears them." | src/propslo/api.py:37 | read _keep and approve
- "3.4x for 7 days, 13.4x for 28 and 14.4x for 30" | src/propslo/domain.py:65 | correct_burn for 7, 28, 30
- "A team with more than 7 pages a week must go in wave 3." | src/propslo/domain.py:151 | live demo, maintenance case

## Not run

- A live model call from this session. The live demo answered "Ask the model" once with its fallback model.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
