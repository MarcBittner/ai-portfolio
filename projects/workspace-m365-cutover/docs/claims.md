# Claims
- "17 of 28 people are ready and 13 blockers are open." | src/cutover/plan.py:findings | browser walk and state() with no fixes
- "Now 28 of 28 are ready, over 6 move nights." | src/cutover/plan.py:waves | browser walk, Mark all blockers fixed
- "The plan grows to 9 nights." | src/cutover/plan.py:waves | browser walk, People per night 4
- "An assistant moves the same night as the calendar they manage." | src/cutover/plan.py:_units | tests/test_cutover.py:test_limits_and_delegates at sizes 2, 5, 8, 30
- "The server keeps no visitor state." | src/cutover/api.py | read every route; two equal requests give equal answers in test_api
