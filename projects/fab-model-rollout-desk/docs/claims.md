# Claims in the README

- "The same fix brought it from hold to a silent run and uncovered 7.0% false alarms." | tests/test_replay.py:45 | replayed the plan on the running container: 16 of 230 good wafers
- "Five of five bad wafers caught proves a catch rate of at least 54.9%, and the rule wants 80%." | src/rolloutdesk/rules.py:28 | by hand: 0.05 to the power 1/5 is 0.549
