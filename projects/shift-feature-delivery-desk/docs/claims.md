# Claims checked for the README

- "Required pieces come first, with what they depend on." | src/shiftdesk/scope.py:24 | scoped each sample request and budget 8 and 3 in the app; the payout endpoint came in as "required by Cash-out button"
- "The limit: each optional piece is looked at once, so one that depends on a lower-ranked optional piece is deferred." | src/shiftdesk/scope.py:31 | ran scope() on a two-piece request where a depends on b and ranks higher; a was deferred with "needs b, which is not in v1"
- "The four sample requests have no such pair." | src/shiftdesk/data.py:3 | read every "requires" entry; each optional piece depends only on required pieces or nothing
- "A budget that is too small is flagged, not trimmed." | src/shiftdesk/scope.py:43 | budget 3 in the app: 7 of 3 days, red note, same three pieces
- "The gates are plain code." | src/shiftdesk/lifecycle.py:12 | pressed Move to next stage with each box empty and ticked in the app
- "They read what you type and tick, not a real repository, and optional pieces that a larger budget adds are not checked." | src/shiftdesk/lifecycle.py:25 | read the deliver gate: it lists only pieces with need set
- "Enter 32 in Metric and 2 in Guardrail, then press Make the call." | src/shiftdesk/static/index.html:82 | did it on the live address: widen the rollout, 56% of the gap
- "Iterate needs a recorded rollout above 0%, though a 0 typed after an earlier call keeps the earlier figure." | src/shiftdesk/static/index.html:77 | the second reader made a call at 25, typed 0 and moved to iterate; without a call, 0 was blocked
- "The guardrail is read before the metric." | src/shiftdesk/lifecycle.py:53 | metric 32 guardrail 2 gave widen; guardrail 9 gave roll back
- "The button also works before the gates are cleared." | src/shiftdesk/static/index.html:90 | pressed Make the call on a fresh page in design; a call came back
- "The server keeps no project state." | src/shiftdesk/api.py:64 | reloaded the page and the owner field was empty; POST /api/advance with stage deliver and nothing ticked moved to iterate, which shows the stage is taken as sent
- "An empty guardrail or metric box counts as 0." | src/shiftdesk/static/index.html:82 | pressed Make the call with both boxes empty: -122% of the gap

## Not run

- None of the Try it steps was skipped: they were run with a headless browser on the live address. The empty-box, reload and API checks ran on a local copy.
- The Run it commands were run on a copy of the folder with Python 3.13 and port 8081, not 3.11 and 8080.

## Pictures

pending

## Unsure

None.
