# Claims checked for the README

- "One function builds live and fresh features." | src/loanops/features.py:15 | read row(); replay() calls models.table twice, with and without lag
- "The limit: \"wrong\" means differing from the fresh-data answer of the same model, not that a loan went unpaid." | src/loanops/serving.py:49 | read replay()
- "The guard holds every application when the replayed lag is over 5 minutes." | src/loanops/serving.py:48 | live page with the box ticked: 900 of 900 held
- "It does not guess who has a missing event, so all go to manual review." | src/loanops/serving.py:47 | same
- "The limit: it reads the scenario's lag setting." | src/loanops/serving.py:48 | read the code
- "It does not measure the age of the data." | src/loanops/serving.py:48 | read the code
- "The release gate needs four passes." | src/loanops/release.py:41 | live page, share 10 and 100: one and two checks FAIL, both Do not promote
- "The limit: the thresholds are fixed in the code, and here v4 fails ranking by a small margin." | src/loanops/release.py:34 | live page: 0.803 vs 0.807
- "Incident work takes room from the plan." | src/loanops/plan.py:40 | live page after two incidents: 4 items deferred; tests/test_app.py
- "Wrong decisions drop to 0%, and all 900 applications are held for manual review." | src/loanops/serving.py:11 | live page
- "What a team of five can commit to in thirteen weeks" | src/loanops/plan.py:3 | read TEAM and WEEKS; live page plan table
- "Privacy: no sign-in and nothing is saved." | src/loanops/app.py:14 | read the routes: all GET, no store
- "**Wrong decisions** is red at 9.6%, and a table lists decisions the lag changed." | src/loanops/serving.py:51 | live page, first load

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
