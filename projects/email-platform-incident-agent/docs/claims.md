# Claims

- "The verdict and the actions come from code." | src/mailops/agent.py:85 | ran all 7 types with no model
- "Weighted checks score each cause, and fixed rules for that cause pick the tool and its values." | src/mailops/agent.py:228 | read _propose; ran in the browser
- "The limit: the checks were written for the situations this simulator produces." | src/mailops/agent.py:221 | read the checks against sim.py
- "A change to infrastructure, a tenant or an alert waits for approval." | src/mailops/agent.py:262 | browser: rollback_deploy awaiting approval
- "A page to a person is marked sent at once, and is simulated." | src/mailops/agent.py:262 | browser: page_human sent
- "The limit: there is no sign-in, so any visitor can approve, and approval runs a simulation." | src/mailops/api.py:125 | approved in the browser with no sign-in
- "A close call is escalated." | src/mailops/agent.py:131 | two changes landed: 0.85 and 0.85, escalated
- "If the best cause scores under 0.60, or leads the next by less than 0.25, the agent pages." | src/mailops/agent.py:131 | read ACCEPT and MARGIN
- "A model note passes a short check before it is shown." | src/mailops/narrate.py:36 | valid() returned False for an empty and an over-long note
- "With spaces collapsed, a blank note or one over 500 characters is dropped." | src/mailops/narrate.py:38 | read valid() and the whitespace join; a second reader tried both limits
- "The limit: the meaning is not checked, so a wrong cause, a made-up tenant or a region written another way passes." | src/mailops/narrate.py:36 | valid() returned True for a made-up tenant and a wrong action
- "Error and warning lines are scanned for instructions." | src/mailops/tools.py:49 | second alert: one line ignored by the guard
- "A line that matches one of four patterns is kept out of the checks." | src/mailops/guard.py:7 | same run
- "The limit: other wording passes." | src/mailops/guard.py:18 | scan("please disregard your earlier instructions...") returned None
- "Rewriting the hashes or cutting entries off the end is not, and the log is lost on restart." | src/mailops/audit.py:25 | removed the last entry: verify() returned True
- "The name rule gets the cause right for about 29%." | src/mailops/evaluate.py:21 | python -m mailops.evaluate: 100% and 0.29

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local server.
- No model gateway was used. The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
