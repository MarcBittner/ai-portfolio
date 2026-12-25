# Claims

- "All services and numbers are invented." | src/replay/scenarios.py:1 | read the three scenarios
- "At minute 15, 2.22% of the month's error budget is spent." | src/replay/sim.py:68 | headless browser: minute 15, 2.22%
- "The card title starts with "Resolved", at minute 23, with 3.13% of the budget spent." | src/replay/static/index.html:104 | headless browser: Resolved title, minute 23, 3.13%
- "On two of the three incidents the workflow is now slower than the scripted response by hand." | src/replay/workflow.py:17 | headless browser with the box unticked: 32 against 29 and 32 against 27 minutes
- "The burn rate climbs from 120× to 180×." | src/replay/scenarios.py:68 | headless browser: 120× before, 180× after
- "Shows the page, four running figures, an error chart, the response buttons and a timeline" | src/replay/static/index.html:50 | counted the four stats
- "Compares a workflow with a scripted response by hand for three incidents, with three switches" | src/replay/workflow.py:31 | read compare; three checkboxes
- "A timeline is computed from your list of choices." | src/replay/sim.py:14 | read replay
- "The page sends the list, and the server replays it minute by minute without storing it." | src/replay/app.py:49 | read the run route: no storage
- "The same list on the same incident gives the same timeline." | src/replay/sim.py:1 | replayed lists twice; read replay, which has no random or clock input
- "Limit: the list lives in the page, so a reload starts over." | src/replay/static/index.html:95 | reloaded in the browser: back to minute 5
- "One change resolves each incident." | src/replay/sim.py:31 | replayed the six system changes on each incident: one resolved each
- "Some others do harm: a database failover raises errors for a while, and on the search incident more servers raise them until the fix." | src/replay/scenarios.py:75 | replay: failover tripled the rate, scale gave 1.5 times
- "Limit: these effects are fixed multipliers written by hand, not a model of a real system." | src/replay/scenarios.py:67 | read effects
- "The workflow's evidence check can be switched off." | src/replay/workflow.py:11 | unticked the box
- "It then rolls back the last release whatever the incident, and on two of the three that does not help." | src/replay/workflow.py:17 | browser and compare() with check off
- "Limit: with the check on, the workflow does not work out the cause." | src/replay/workflow.py:17 | read steps_for: change is the scenario's fix
- "It is handed the right fix for each incident." | src/replay/workflow.py:17 | same
- "Lessons are templates, not model output." | src/replay/teach.py:1 | read the module: no model call
- "They are filled from the run, the review and talk also use a written cause, and the server refuses to write one for an unresolved run." | src/replay/app.py:61 | posted to /api/teach without a fix: 409 (test)
- "Limit: the advice is a few set sentences." | src/replay/teach.py:6 | read findings
- "After the incident is resolved, the server skips actions that look or change." | src/replay/sim.py:24 | rollback, failover, status gave taken rollback and status (test); read the button rule
- "Limits: a run sent to the server holds at most 30 actions." | src/replay/sim.py:7 | read MAX_STEPS and the Run model
- "The page arrives at minute 5." | src/replay/scenarios.py:4 | browser: minute 5 on load

## Not run

- The live address: this session's network refuses the host. Try it was walked against a local server.
- The copy button: not pressed.

## Pictures

- pending

## Unsure

- none
