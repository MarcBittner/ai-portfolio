# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium.

- "It accepts 3,990 of 4,003 records and sets 13 aside, each with a reason." | src/roadgate/data.py:95 | Load survey batch: 3990 of 4003 accepted, 13 set aside; test_intake_rejects_each_planted_fault
- "The verdict is release: gradient boosted trees meet the four targets." | src/roadgate/model.py:123 | RELEASE: 87.8% caught, 85.0% precision, 246 sections, weakest district West 85.2%
- "The county's current rule misses two of them." | src/roadgate/model.py:19 | 54.8% precision against 65%, weakest district 78.7% against 80%
- "The model stays healthy." | src/roadgate/model.py:159 | HEALTHY, 89.0% caught
- "The verdict turns to hold, and the page tells you to stop using scores in West." | src/roadgate/model.py:155 | HOLD, West; test_new_camera_raises_a_hold_for_west_only
- "The verdict is now hold, because no model meets the four targets." | src/roadgate/model.py:119 | capacity 100: hold; Score next survey was then refused and the brief said not to release
- "The targets come before the model." | src/roadgate/model.py:74 | test_impossible_targets_hold_release_and_block_monitoring; changed the targets several times and tested on the same sections
- "The cut-off is not set on the test sections." | src/roadgate/model.py:109 | the cut-off is read from the tuning part; test_threshold_keeps_the_required_recall
- "With the target lowered to 80%, boosted trees caught 72.7% on the test, and no model was released." | src/roadgate/model.py:47 | posted min_recall 0.80 to /api/evaluate
- "The weakest district counts, not only the average." | src/roadgate/model.py:75 | district target 88%: no model released, with the total unchanged at 87.8%
- "Limit: the test holds 49 to 67 failing sections per district, so a few roads move its share." | src/roadgate/model.py:61 | counted the failing test sections: East 67, West 61, North 61, South 49
- "Changed measurements raise an alarm." | src/roadgate/model.py:148 | after the camera change: index 3.61 for ruts and 0.57 for cracks in West
- "After the camera change, the share of failing sections caught in West fell to 18.2%, and the page said hold." | src/roadgate/data.py:108 | read on the page
- "The current rule takes the same test." | src/roadgate/model.py:107 | the table shows the rule with its own cut-off and the four checks
- "The server keeps nothing about a visitor; the targets travel with each request." | src/roadgate/app.py:51 | read app.py: no session and no stored state

pytest: 6 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.

## Pictures

Pending. Suggested: main.webp is section 2 after step 2; after.webp is section 3 after the camera change in step 3.

## Unsure

None.
