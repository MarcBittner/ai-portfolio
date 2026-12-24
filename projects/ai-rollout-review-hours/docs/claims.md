# Claims in the README and what backs them

- "The model never decides." | src/rollout/note.py:121 | pytest tests/test_note.py; a stand-in model that changed a call or a gap was refused by the running container
- "On raw rates its AI-assisted changes fail 1.2 points less than hand-written ones." | src/rollout/compare.py:60 | 16 of 193 against 17 of 179, from the four rows in the Billing panel: 8.3% less 9.5%
- "Compared like for like they fail 9 points more." | src/rollout/compare.py:80 | by hand from the four rows: weights 21.9, 22.5, 15.1 and 5.4 give 585.8 / 64.9 = 9.03
- "It shows 5 hours of review a week that nobody covers." | src/rollout/rules.py:46 | by hand from the sample file: 14,691, 8,942 and 14,866 lines in four weeks need 9.5, 6 and 9.5 h; 20 of the 25 h are covered
- "A gap counts as real when its 90% range stays above zero." | src/rollout/rules.py:93 | pytest tests/test_compare.py, interval worked out by hand
- "**Data:** about 2,200 changes over twelve weeks, built from fixed seeds with most failures placed on purpose." | src/rollout/sample.py:79 | counted 2,205 rows in the sample, first merge 2026-09-14, review date 2026-12-07
- "A simulation of equal teams checks that false alarms stay under 7%." | tests/test_compare.py:72 | pytest tests/test_compare.py, two seeds of 600 teams
- "**Advice:** a team narrows when its gap is above zero beyond chance, or when under 75% of its code can be reviewed." | src/rollout/rules.py:17 | pytest tests/test_rules.py, 7.5 of 10 h holds and 7 of 10 h narrows
- "Random groups check that suggested loans take no hours a team needs." | tests/test_hours.py:86 | pytest tests/test_hours.py, 150 random groups of four teams
- "**Privacy:** the server stores nothing." | src/rollout/main.py:43 | pytest tests/test_api.py; searched src for file writes, none
- "**Limits:** 6,000 changes, 80 reviewers, 10 teams and 2 MB per request." | src/rollout/intake.py:10 | pytest tests/test_api.py for 2 MB; a file of 6,000 changes, 80 reviewers and 10 teams was answered
