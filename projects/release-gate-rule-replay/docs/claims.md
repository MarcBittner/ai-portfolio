# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "The rule Hold every red or rerun stops 4 of 11 escaped defects, but holds 15 of 52 good releases." | tests/test_api.py:29 | pytest; also counted from the three CSV files by a separate script
- "Now 11 good releases are held, and one more defect gets through." | tests/test_api.py:31 | pytest: ESC-117 is excused as noise
- "Press the red cross of Scheduling: the double booking was red first, in a test that had needed a rerun in 4 of 6 earlier releases." | src/gatereplay/tables.py:191 | pressed in Chromium, the panel of SCH-07 says 4 of 6
- "All 3 Sev 1 defects are stopped, but 20 good releases are held." | tests/test_api.py:36 | pytest
- "Then press Find the best setting and read how the setting chosen on the early weeks did later: 1 of 4." | tests/test_api.py:64 | pytest
- "Three repairs use the 10 days." | tests/test_api.py:43 | pytest: 3 + 4 + 3 days
- "Change Engineer days to spend to 12 and a fourth joins." | src/gatereplay/plan.py:110 | pressed in Chromium
- "The rule now stops 7 defects and holds 3 good releases." | tests/test_api.py:40 | pressed in Chromium with 12 days; pytest checks that the replay equals the plan
- "Hold or go for releases that are not out yet, with the reason, and a warning when a go has no test behind it" | tests/test_api.py:153 | pytest: LAB-10 with its blocked test
- "One of five ways, such as red and shipped, or green on a rerun" | tests/test_replay.py:92 | pytest, one case for each way
- "The rule counts the reruns a test needed in earlier releases, and wants five earlier runs before it calls a test noisy." | tests/test_replay.py:28 | pytest
- "A rerun that turned out to be a real defect stops counting as noise from the day it was found." | tests/test_replay.py:34 | pytest with an early and a late find
- "A defect counts as stopped when the rule held the release over a test on the same flow." | tests/test_replay.py:54 | pytest
- "The page picks one on the first two thirds of the releases and shows how it does on the rest." | tests/test_plan.py:72 | pytest, also that defects found later are not known early
- "Up to 12 repairs are compared in every combination that fits the days, and each team turns the gate on only where it pays." | src/gatereplay/plan.py:12 | pytest against plans worked out by hand
- "Each call brings the exports, and the page stores them in that browser, so a restart of the server does not lose them." | web/src/App.tsx:45 | container stopped and started, then reloaded in Chromium
- "400 releases, 8000 results and 200 escaped defects, 2 MB per call." | src/gatereplay/tables.py:13 | pytest with a full-size export, and the same in the container with 192 MB and half a processor
