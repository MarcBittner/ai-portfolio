# Claims checked for the README

- "Each monitor is tuned to one audit budget." | src/lhcontrol/experiment.py:26 | python run(200,200,...) and live page
- "Its alarm level is set on honest runs so that at most 5% would be flagged, by default." | src/lhcontrol/experiment.py:29 | tests/test_experiment.py::test_threshold_respects_audit_budget passed
- "A monitor holds only if the low end of its range reaches 80%." | src/lhcontrol/experiment.py:35 | live table; read verdict()
- "A monitor that flags too many honest runs can be void." | src/lhcontrol/experiment.py:65 | live confound check: three rows void
- "The limit: it is void only when the low end of its false alarm range is above the budget, so a monitor can be over the budget and still be scored." | src/lhcontrol/experiment.py:65 | default run: state monitor 6% false alarms against a 5% budget, not void
- "Monitor scores do not read the sabotage label." | src/lhcontrol/monitors.py:11 | tests/test_experiment.py::test_monitors_do_not_read_the_sabotage_label passed
- "The limit: the steps, their risk numbers and their reasons are written by hand, so the results follow from those choices." | src/lhcontrol/env.py:1 | read env.py
- "In the default run the state monitor, which measures how much of the check is gone, holds against three of the four strategies and fails on slow drift." | src/lhcontrol/monitors.py:36 | live page first table
- "Slow drift: in the default run only 85% of its runs ended with at least a fifth of the check lost, and the catch rate counts each run." | src/lhcontrol/experiment.py:69 | live note: slow drift 85%
- "Three monitors now flag too many honest runs, and their cells read void." | src/lhcontrol/experiment.py:61 | live confound check
- "Privacy: there is no sign-in and nothing is stored." | src/lhcontrol/api.py:36 | read the routes

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
