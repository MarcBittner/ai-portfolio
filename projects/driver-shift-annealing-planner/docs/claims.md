# Claims

- "Open the page and wait for This week's result for the customer. Annealing and the exact optimum break none." | src/shiftplan/static/index.html:237 | live page: 2, 0, 0
- "Set Penalty strength to 0.25 and press Solve roster. No read is legal and the annealing card reports an unfilled shift." | src/shiftplan/quantum.py:51 | live page with Thu off ticked: 0 of 100 reads, 1 unfilled shift
- "A table shows the legal reads at seven strengths." | src/shiftplan/app.py:13 | pressed on the live page: seven rows
- "A day off is left out of the model. There is no variable for a shift on a driver's day off, so the sampler cannot choose it. Limit: a read can still break other rules." | src/shiftplan/scenario.py:44 | test_day_off_is_never_a_variable; test_weak_penalty_breaks_rules
- "Reads are judged by the rules, not by energy. Plain code counts the breaks in each read, and the roster shown has the fewest, then the fewest unwanted shifts. Limit: the shown roster can still break a rule, and the card says which." | src/shiftplan/quantum.py:78 | penalty 0.25 showed an unfilled shift
- "An exact solver runs beside the sampler. HiGHS solves the same rules as a 0/1 linear program when some driver has a workable shift. Limit: it stops after 10 seconds, so for a harder case its roster may not be the best one." | src/shiftplan/exact.py:49 | read the time limit
- "The model can be taken elsewhere. The button writes the linear program as an LP file. Limit: rules with no workable shift are left out of the file, and with every driver off all week the download fails." | src/shiftplan/exact.py:66 | downloaded driver-roster.lp; read the skip of empty rows
- "Hardware fit is checked, not assumed. The app searches for a place for the model on a Pegasus P16 graph. Limit: one search with a fixed seed, and nothing is sent to a quantum computer." | src/shiftplan/quantum.py:107 | pressed on the live page: it fitted
- "Limits: up to 12 drivers over six days, 300 reads and 2000 sweeps. One solve runs at a time." | src/shiftplan/app.py:25 | read the field limits and the lock
- "Privacy: there is no sign-in, and the app writes no roster to disk." | src/shiftplan/app.py:1 | read all handlers

## Not run
- This session could not reach a live address. A second reader did all five Try it steps in a browser on a local copy.
- `docker build`: not printed, not run.
- Try it: run on the live address.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
