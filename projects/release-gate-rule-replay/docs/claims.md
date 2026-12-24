# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "The rule Hold every red or rerun stops 4 of 11 escaped defects, but holds 15 of 52 good releases." | tests/test_api.py | pytest, and the buttons pressed in Chromium
- "Now 11 good releases are held, and one more defect gets through." | tests/test_api.py | pytest: ESC-117 is excused as noise
- "All 3 Sev 1 defects are stopped, but 20 good releases are held." | tests/test_api.py | pytest
- "read how the setting chosen on the early weeks did later: 1 of 4" | tests/test_api.py | pytest
- "The rule now stops 7 defects and holds 3 good releases." | tests/test_api.py | pressed in Chromium with 12 days; the hours equal the plan in pytest
- "A rerun that turned out to be a real defect stops counting as noise from the day it was found." | tests/test_replay.py | pytest with an early and a late find
- "A defect counts as stopped when the rule held the release over a test on the same flow." | tests/test_replay.py | pytest
- "Up to 12 repairs are compared in every combination that fits the days" | src/gatereplay/plan.py | pytest against plans worked out by hand
- "400 releases, 8000 results and 200 escaped defects, 2 MB per call" | src/gatereplay/tables.py | a full-size export timed in tests/test_api.py
